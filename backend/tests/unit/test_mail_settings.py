"""Mail settings of a tenant: tenant before server defaults, the password
rules (set / kept only for the same account / cleared), answers and audit
entries without the password, test mail categories."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core import settings_crypto
from app.core.config import settings
from app.core.settings_crypto import SecretEncryptionUnavailable, decrypt_secret, encrypt_secret
from app.models.tenant import TenantSettings
from app.schemas.settings import (
    MailSettingsPutRequest,
    SmtpSecurity,
)
from app.services import tenant_settings_service as svc
from app.services.email_service import (
    EmailAuthenticationFailed,
    EmailNotConfigured,
    EmailPasswordMissing,
    EmailRecipientRefused,
    EmailSendFailed,
    EmailTargetNotAllowed,
    SmtpConfig,
)
from app.services.tenant_settings_service import MailSettingsService, MailSettingsInvalid, MailTestFailed, mail_response

TENANT = uuid.uuid4()
USER = uuid.uuid4()
KEY = Fernet.generate_key().decode()
WOERTER = dict(
    smtp_host="mail.example.com",
    smtp_port=587,
    smtp_user="nr@example.com",
    smtp_from="timestamps@example.com",
    smtp_security=SmtpSecurity.STARTTLS,
)
OFFENE_FELDER = {"smtp_host", "smtp_port", "smtp_user", "smtp_from", "smtp_security", "passwort_gesetzt"}


def _service(row=None):
    service = MailSettingsService(session=None)
    service.session = AsyncMock()
    service.audit = SimpleNamespace(log=AsyncMock())
    service.repo = SimpleNamespace(
        get=AsyncMock(return_value=row),
        get_or_create=AsyncMock(return_value=row or TenantSettings(id=uuid.uuid4(), tenant_id=TENANT)),
    )
    return service


def _row(**aenderungen):
    werte = {"id": uuid.uuid4(), "tenant_id": TENANT, "smtp_host": None, "smtp_port": None, "smtp_user": None,
             "smtp_password_enc": None, "smtp_from": None, "smtp_security": None,
             "updated_at": datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)}
    return TenantSettings(**{**werte, **aenderungen})


def _gespeichert():
    """A row with the account of WOERTER and a readable password."""
    return _row(smtp_host=WOERTER["smtp_host"], smtp_port=587, smtp_user=WOERTER["smtp_user"],
                smtp_from=WOERTER["smtp_from"], smtp_security="starttls", smtp_password_enc=encrypt_secret("gespeichert"))


@pytest.fixture(autouse=True)
def _umgebung(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "relay.example.invalid")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)
    monkeypatch.setattr(settings, "EMAIL_FROM", "TimeStamps <noreply@example.invalid>")
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", False)
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", KEY)


# --- which mail server applies ------------------------------------------------


async def test_tenant_before_server_defaults():
    smtp, absender = await _service(_row(smtp_port=465, smtp_security="ssl", smtp_from="team@example.com",
                                         smtp_password_enc=encrypt_secret("geheim"),
                                         **{k: WOERTER[k] for k in ("smtp_host", "smtp_user")})).smtp_for(TENANT)

    assert smtp == SmtpConfig(host="mail.example.com", port=465, security="ssl", user="nr@example.com", password="geheim")
    assert absender == "team@example.com"


async def test_server_defaults_without_settings():
    smtp, absender = await _service(None).smtp_for(TENANT)

    assert smtp == SmtpConfig(host="relay.example.invalid", port=587, trusted=True)
    assert absender is None


async def test_row_without_mail_server():
    smtp, _ = await _service(_row()).smtp_for(TENANT)
    assert smtp.host == "relay.example.invalid"


async def test_password_of_another_key(monkeypatch):
    fremd = encrypt_secret("geheim")
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())

    smtp, _ = await _service(_row(smtp_host="mail.example.com", smtp_user="nr", smtp_password_enc=fremd)).smtp_for(TENANT)

    assert smtp.password is None


# --- save ----------------------------------------------------------------------


async def test_save_same_account_keeps_password():
    row = _gespeichert()
    service = _service(row)

    await service.save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**WOERTER))

    assert decrypt_secret(row.smtp_password_enc) == "gespeichert"
    audit = service.audit.log.await_args.kwargs
    assert set(audit["neuer_wert"]) == OFFENE_FELDER
    assert "gespeichert" not in str(audit)


@pytest.mark.parametrize("feld, wert", [
    ("smtp_host", "angreifer.example.com"),
    ("smtp_port", 25),
    ("smtp_user", "anderer@example.com"),
    ("smtp_security", SmtpSecurity.SSL),
])
async def test_other_account_needs_password(feld, wert):
    """Otherwise an admin could point the server at his own machine, keep the
    password and read it there with a test mail."""
    row = _gespeichert()
    service = _service(row)

    with pytest.raises(MailSettingsInvalid):
        await service.save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**{**WOERTER, feld: wert}))

    assert decrypt_secret(row.smtp_password_enc) == "gespeichert"  # untouched, the router rolls back
    service.audit.log.assert_not_awaited()


async def test_other_account_with_a_new_password():
    row = _gespeichert()

    await _service(row).save(tenant_id=TENANT, user_id=USER,
                             data=MailSettingsPutRequest(**{**WOERTER, "smtp_host": "neu.example.com"}, smtp_password="neues"))

    assert decrypt_secret(row.smtp_password_enc) == "neues" and row.smtp_host == "neu.example.com"


async def test_save_sets_password():
    row = _row()
    service = _service(row)

    await service.save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**WOERTER, smtp_password="App-Passwort geheim"))

    assert decrypt_secret(row.smtp_password_enc) == "App-Passwort geheim"
    audit = service.audit.log.await_args.kwargs
    assert audit["neuer_wert"]["passwort_gesetzt"] is True
    assert "App-Passwort geheim" not in str(audit)


async def test_user_needs_a_password():
    row = _row()

    with pytest.raises(MailSettingsInvalid):
        await _service(row).save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**WOERTER))


async def test_clearing_the_password_needs_an_empty_user():
    row = _gespeichert()

    with pytest.raises(MailSettingsInvalid):
        await _service(row).save(tenant_id=TENANT, user_id=USER,
                                 data=MailSettingsPutRequest(**WOERTER, smtp_password=""))
    assert decrypt_secret(row.smtp_password_enc) == "gespeichert"

    await _service(row).save(tenant_id=TENANT, user_id=USER,
                             data=MailSettingsPutRequest(**{**WOERTER, "smtp_user": ""}, smtp_password=""))
    assert row.smtp_password_enc is None and row.smtp_user == ""


async def test_unreadable_password(monkeypatch):
    """After a key change the stored token cannot be read: saving is refused
    until the password is entered again."""
    row = _gespeichert()
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())

    assert mail_response(row).passwort_gesetzt is False
    with pytest.raises(MailSettingsInvalid):
        await _service(row).save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**WOERTER))


async def test_save_without_key_changes_nothing(monkeypatch):
    row = _gespeichert()
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", None)
    service = _service(row)

    with pytest.raises(SecretEncryptionUnavailable):
        await service.save(tenant_id=TENANT, user_id=USER, data=MailSettingsPutRequest(**WOERTER, smtp_password="neu"))

    assert decrypt_secret(row.smtp_password_enc) != "neu"
    service.audit.log.assert_not_awaited()


async def test_delete():
    row = _gespeichert()
    service = _service(row)

    await service.delete(tenant_id=TENANT, user_id=USER)

    assert (row.smtp_host, row.smtp_user, row.smtp_password_enc) == (None, None, None)
    audit = service.audit.log.await_args.kwargs
    assert audit["aktion"] == "mail_settings_delete" and audit["alt_wert"]["passwort_gesetzt"] is True


async def test_delete_without_settings():
    service = _service(None)

    await service.delete(tenant_id=TENANT, user_id=USER)

    service.audit.log.assert_not_awaited()


# --- answer never carries the password -----------------------------------------


def test_response_fields():
    row = _gespeichert()

    antwort = mail_response(row)

    assert set(antwort.model_dump()) == {"quelle", "smtp_host", "smtp_port", "smtp_user", "smtp_from",
                                         "smtp_security", "passwort_gesetzt", "updated_at", "unverschluesselt_erlaubt"}
    assert antwort.passwort_gesetzt is True
    assert row.smtp_password_enc not in antwort.model_dump_json()


def test_response_server_default(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", True)
    antwort = mail_response(None)
    assert antwort.quelle == "server" and antwort.unverschluesselt_erlaubt is True


# --- test mail -----------------------------------------------------------------


def _versand(monkeypatch, fehler=None):
    gesendet = []

    async def send_email(*args, **kwargs):
        gesendet.append((args, kwargs))
        if fehler:
            raise fehler

    monkeypatch.setattr(svc, "send_email", send_email)
    return gesendet


async def test_stored_password_only_for_the_same_account(monkeypatch):
    service = _service(_gespeichert())
    gesendet = _versand(monkeypatch)

    await service.send_test(tenant_id=TENANT, recipient="admin@demo.local", data=MailSettingsPutRequest(**WOERTER))
    with pytest.raises(MailTestFailed) as exc:
        await service.send_test(tenant_id=TENANT, recipient="admin@demo.local",
                                data=MailSettingsPutRequest(**{**WOERTER, "smtp_user": "anderer@example.com"}))

    (args, kwargs), = gesendet
    assert kwargs["smtp"].password == "gespeichert" and args[0] == "admin@demo.local"
    assert exc.value.grund == "passwort"


async def test_test_without_values_uses_the_active_mail_server(monkeypatch):
    gesendet = _versand(monkeypatch)

    await _service(None).send_test(tenant_id=TENANT, recipient="admin@demo.local", data=None)

    (args, kwargs), = gesendet
    assert kwargs["smtp"].host == "relay.example.invalid"


async def test_test_without_any_mail_server(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    _versand(monkeypatch)

    with pytest.raises(MailTestFailed) as exc:
        await _service(None).send_test(tenant_id=TENANT, recipient="admin@demo.local", data=None)
    assert exc.value.grund == "nicht_konfiguriert"


async def test_unreadable_stored_password(monkeypatch):
    service = _service(_gespeichert())
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())
    gesendet = _versand(monkeypatch, EmailPasswordMissing("x"))

    with pytest.raises(MailTestFailed) as exc:
        await service.send_test(tenant_id=TENANT, recipient="admin@demo.local", data=None)

    assert exc.value.grund == "passwort"
    # no password reaches the dialogue; refusing to log in with an empty one
    # is the transport's job (test_email_transport)
    (args, kwargs), = gesendet
    assert kwargs["smtp"].password is None


@pytest.mark.parametrize("fehler, grund", [
    (EmailAuthenticationFailed("x"), "anmeldung"),
    (EmailRecipientRefused("x"), "empfaenger"),
    (EmailTargetNotAllowed("x"), "ziel"),
    (EmailSendFailed("x"), "verbindung"),
])
async def test_failure_categories(monkeypatch, fehler, grund):
    _versand(monkeypatch, fehler)
    werte = {**WOERTER, "smtp_user": ""}

    with pytest.raises(MailTestFailed) as exc:
        await _service(None).send_test(tenant_id=TENANT, recipient="admin@demo.local", data=MailSettingsPutRequest(**werte))
    assert exc.value.grund == grund
    assert "x" not in exc.value.message


# --- validation ----------------------------------------------------------------


@pytest.mark.parametrize("feld, wert", [
    ("smtp_host", "hat leerzeichen"), ("smtp_host", "server;rm"), ("smtp_host", ""),
    ("smtp_port", 0), ("smtp_port", 70000),
    ("smtp_user", "nr\nBcc: x"),
    ("smtp_from", "keine-adresse"),
    ("smtp_security", "auto"), ("smtp_security", "none"),
])
def test_invalid_values(feld, wert):
    with pytest.raises(ValidationError):
        MailSettingsPutRequest(**{**WOERTER, feld: wert})


async def test_too_long_password():
    """The length is checked in the service: a schema constraint would report
    the too long input back to the caller, in plain text."""
    passwort = "Geheim" * 300

    with pytest.raises(MailSettingsInvalid) as exc:
        await _service(_row()).save(tenant_id=TENANT, user_id=USER,
                                    data=MailSettingsPutRequest(**WOERTER, smtp_password=passwort))
    with pytest.raises(MailTestFailed) as test:
        await _service(_row()).send_test(tenant_id=TENANT, recipient="admin@demo.local",
                                          data=MailSettingsPutRequest(**WOERTER, smtp_password=passwort))

    assert "Geheim" not in exc.value.message + test.value.message
    assert test.value.grund == "passwort"


def test_unencrypted_only_where_allowed(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", True)
    assert MailSettingsPutRequest(**{**WOERTER, "smtp_security": "none"}).smtp_security is SmtpSecurity.NONE


def test_container_name_is_a_valid_host():
    assert MailSettingsPutRequest(**{**WOERTER, "smtp_host": "zeiterfassung_mailhog"}).smtp_host == "zeiterfassung_mailhog"


def test_empty_user_is_valid():
    assert MailSettingsPutRequest(**{**WOERTER, "smtp_user": ""}).smtp_user == ""
