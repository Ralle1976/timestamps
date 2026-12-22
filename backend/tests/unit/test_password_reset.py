"""
Unit-Tests fuer den Self-Service Password-Reset (S7):
/auth/password-reset-request + /auth/password-reset-confirm.

DB/SMTP gemockt wie in test_auth_router.py (AsyncMock/Monkeypatch, kein
Postgres, kein echter Mailversand): auth_service-Suche und send_email
werden gepatcht; Token-Erzeugung (security), set_password und das
Template-Rendering laufen echt (JWT_SECRET aus .env.test).
"""
import re
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks, HTTPException
from pydantic import ValidationError
from starlette.requests import Request

import app.routers.password_reset as reset_router
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_password_reset_token,
    hash_password,
    verify_password,
    verify_token,
)
from app.models.auth_schemas import (
    AdminResetPasswordRequest,
    ChangePasswordRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.services import auth_service
from app.services.email_service import EmailNotConfigured, send_email
from app.services.password_reset_service import build_reset_url, render_reset_email

TENANT = uuid4()
TENANT_OTHER = uuid4()

OLD_PASSWORD_HASH = hash_password("OldSecret123!")  # bcrypt teuer: einmal pro Modul

TOKEN_URL_RE = re.compile(r"token=([A-Za-z0-9._\-]+)")


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """slowapi-Zaehler zuruecksetzen (3/minute auf beiden Endpoints)."""
    reset_router.limiter.reset()
    yield
    reset_router.limiter.reset()


def make_request(method="POST", path="/api/v1/auth/password-reset-request"):
    """ECHTER starlette.Request (slowapi-Decorator prueft den Typ)."""
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def mitarbeiter_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        email="user@demo.local",
        vorname="Tina",
        nachname="Test",
        rolle="mitarbeiter",
        is_active=True,
        password_hash=OLD_PASSWORD_HASH,
        token_version=2,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


class Harness:
    """Router-Call mit gemocktem auth_service/AuditRepo/send_email."""

    def __init__(self, monkeypatch):
        self.db = AsyncMock()
        self.audit = SimpleNamespace(log=AsyncMock())
        monkeypatch.setattr(reset_router, "AuditRepo", lambda session: self.audit)
        self.sent = []
        self.send = AsyncMock(side_effect=lambda **kw: self.sent.append(kw))
        monkeypatch.setattr(reset_router, "send_email", self.send)
        # mail server per tenant (tenant settings, else server defaults) - the
        # lookup itself is tested in test_mail_settings
        self.mailserver = AsyncMock(return_value=(None, None))
        self.tasks = BackgroundTasks()
        monkeypatch.setattr(
            reset_router,
            "MailSettingsService",
            lambda session: SimpleNamespace(smtp_for=self.mailserver),
        )
        self.monkeypatch = monkeypatch

    async def abarbeiten(self):
        """Runs the queued mails - in the request they run after the response."""
        for task in self.tasks.tasks:
            await task()

    def patch(self, name, result):
        mock = AsyncMock(return_value=result)
        self.monkeypatch.setattr(auth_service, name, mock)
        return mock

    def patch_tenant_names(self, mapping):
        self.monkeypatch.setattr(
            reset_router, "_tenant_names", AsyncMock(return_value=mapping)
        )

    def token_from_mail(self, index=0):
        text = self.sent[index]["text_body"]
        return TOKEN_URL_RE.search(text).group(1)


# === REQUEST: generische Antwort ============================================


async def test_request_bekannte_email_sendet_und_auditiert(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])
    h.patch_tenant_names({TENANT: "Kolonne Nord"})

    result = await reset_router.request_password_reset(
        request=make_request(),
        data=PasswordResetRequest(email=m.email),
        db=h.db,
        background_tasks=h.tasks,
    )
    await h.abarbeiten()

    assert result.message == reset_router.GENERIC_REQUEST_MESSAGE
    h.send.assert_awaited_once()
    kwargs = h.send.await_args.kwargs
    assert kwargs["to"] == m.email
    assert "Kolonne Nord" in kwargs["html_body"]  # Template echt gerendert

    token = h.token_from_mail()
    payload = verify_token(token, expected_type="password_reset")
    assert payload["sub"] == m.email
    assert payload["mid"] == str(m.id)

    audit_kwargs = h.audit.log.await_args.kwargs
    assert audit_kwargs["aktion"] == "password_reset_requested"
    assert audit_kwargs["tenant_id"] == TENANT
    assert audit_kwargs["user_id"] is None
    assert audit_kwargs["entitaet_id"] == m.id
    # Weder Token noch Hash duerfen ins Audit gelangen
    assert "token" not in str(audit_kwargs).lower()
    assert "hash" not in str(audit_kwargs).lower()
    h.db.commit.assert_awaited_once()


async def test_request_unbekannte_email_gleiche_antwort_kein_versand(monkeypatch):
    h = Harness(monkeypatch)
    h.patch("find_by_email", [])

    result = await reset_router.request_password_reset(
        request=make_request(),
        data=PasswordResetRequest(email="niemand@demo.local"),
        db=h.db,
        background_tasks=h.tasks,
    )
    await h.abarbeiten()

    # Exakt dieselbe Antwort wie fuer bekannte Adressen (kein Enumeration)
    assert result.message == reset_router.GENERIC_REQUEST_MESSAGE
    h.send.assert_not_awaited()
    h.audit.log.assert_not_awaited()
    h.db.commit.assert_not_awaited()


async def test_request_inaktive_konten_werden_ausgespart(monkeypatch):
    m = mitarbeiter_obj(is_active=False)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    result = await reset_router.request_password_reset(
        request=make_request(),
        data=PasswordResetRequest(email=m.email),
        db=h.db,
        background_tasks=h.tasks,
    )
    await h.abarbeiten()

    assert result.message == reset_router.GENERIC_REQUEST_MESSAGE
    h.send.assert_not_awaited()
    h.audit.log.assert_not_awaited()


async def test_request_mehrfach_tenants_eigene_token_pro_konto(monkeypatch):
    m1 = mitarbeiter_obj(email="doppelt@demo.local", tenant_id=TENANT)
    m2 = mitarbeiter_obj(email="doppelt@demo.local", tenant_id=TENANT_OTHER)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m1, m2])
    h.patch_tenant_names({TENANT: "Nord", TENANT_OTHER: "Sued"})

    result = await reset_router.request_password_reset(
        request=make_request(),
        data=PasswordResetRequest(email="doppelt@demo.local"),
        db=h.db,
        background_tasks=h.tasks,
    )
    await h.abarbeiten()

    assert result.message == reset_router.GENERIC_REQUEST_MESSAGE
    assert h.send.await_count == 2
    tokens = {h.token_from_mail(0), h.token_from_mail(1)}
    mids = {
        verify_token(t, expected_type="password_reset")["mid"] for t in tokens
    }
    assert mids == {str(m1.id), str(m2.id)}  # je Konto ein eigener Token
    assert h.audit.log.await_count == 2
    # each account gets the mail server of its own tenant
    assert [call.args for call in h.mailserver.await_args_list] == [(m1.tenant_id,), (m2.tenant_id,)]
    assert all({"smtp", "sender"} <= set(mail) for mail in h.sent)


async def test_request_smtp_fehler_bleibt_generisch_202(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])
    h.patch_tenant_names({})
    h.send = AsyncMock(side_effect=EmailNotConfigured("SMTP_HOST missing"))
    h.monkeypatch.setattr(reset_router, "send_email", h.send)

    result = await reset_router.request_password_reset(
        request=make_request(),
        data=PasswordResetRequest(email=m.email),
        db=h.db,
        background_tasks=h.tasks,
    )
    await h.abarbeiten()

    # Kein Enumeration-Leak ueber den Fehlerweg: Antwort bleibt generisch
    assert result.message == reset_router.GENERIC_REQUEST_MESSAGE
    h.audit.log.assert_awaited_once()
    h.db.commit.assert_awaited_once()


async def test_request_persist_fehler_kein_mail_versand(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])
    h.patch_tenant_names({})
    h.db.commit = AsyncMock(side_effect=RuntimeError("db down"))

    with pytest.raises(RuntimeError):
        await reset_router.request_password_reset(
            request=make_request(),
            data=PasswordResetRequest(email=m.email),
            db=h.db,
            background_tasks=h.tasks,
        )
    await h.abarbeiten()
    # Mail erst NACH erfolgreichem Commit (Rollback darf nichts annoncieren)
    h.send.assert_not_awaited()
    h.db.rollback.assert_awaited_once()


# === CONFIRM: Token-Sicherheit (S7) ========================================


async def test_confirm_gueltig_setzt_hash_und_bumpt_version(monkeypatch):
    m = mitarbeiter_obj(password_hash=OLD_PASSWORD_HASH, token_version=2)
    h = Harness(monkeypatch)
    h.patch("load_by_sub", m)
    token = generate_password_reset_token(m.email, user_id=str(m.id))

    result = await reset_router.confirm_password_reset(
        request=make_request(path="/api/v1/auth/password-reset-confirm"),
        data=PasswordResetConfirm(token=token, new_password="NewSecret99!"),
        db=h.db,
    )

    assert "Password has been set" in result.message
    assert m.token_version == 3  # set_password laeuft echt
    assert m.password_hash != OLD_PASSWORD_HASH
    assert verify_password("NewSecret99!", m.password_hash)
    kwargs = h.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "password_reset_completed"
    assert kwargs["user_id"] == m.id
    assert kwargs["neuer_wert"]["password_hash"] == "[redacted]"
    h.db.commit.assert_awaited_once()


async def test_confirm_access_token_abgelehnt_s7(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", m)
    access = create_access_token(data={"sub": str(m.id), "tenant_id": str(TENANT)})

    with pytest.raises(HTTPException) as exc:
        await reset_router.confirm_password_reset(
            request=make_request(path="/api/v1/auth/password-reset-confirm"),
            data=PasswordResetConfirm(token=access, new_password="NewSecret99!"),
            db=h.db,
        )
    assert exc.value.status_code == 400
    load.assert_not_awaited()  # Ablehnung VOR jedem DB-Zugriff (Typ-Check)


async def test_confirm_refresh_token_abgelehnt_s7(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", m)
    refresh = create_refresh_token(data={"sub": str(m.id), "token_version": 0})

    with pytest.raises(HTTPException) as exc:
        await reset_router.confirm_password_reset(
            request=make_request(path="/api/v1/auth/password-reset-confirm"),
            data=PasswordResetConfirm(token=refresh, new_password="NewSecret99!"),
            db=h.db,
        )
    assert exc.value.status_code == 400
    load.assert_not_awaited()


async def test_confirm_abgelaufener_token_400(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", m)
    expired = create_access_token(
        data={"sub": m.email, "type": "password_reset", "mid": str(m.id)},
        expires_delta=timedelta(minutes=-1),
    )

    with pytest.raises(HTTPException) as exc:
        await reset_router.confirm_password_reset(
            request=make_request(path="/api/v1/auth/password-reset-confirm"),
            data=PasswordResetConfirm(token=expired, new_password="NewSecret99!"),
            db=h.db,
        )
    assert exc.value.status_code == 400
    load.assert_not_awaited()


async def test_confirm_muell_und_token_ohne_mid_400(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", m)
    no_mid = create_access_token(data={"sub": m.email, "type": "password_reset"})

    for bad_token in ("not-a-jwt", no_mid):
        with pytest.raises(HTTPException) as exc:
            await reset_router.confirm_password_reset(
                request=make_request(path="/api/v1/auth/password-reset-confirm"),
                data=PasswordResetConfirm(token=bad_token, new_password="NewSecret99!"),
                db=h.db,
            )
        assert exc.value.status_code == 400
    load.assert_not_awaited()


async def test_confirm_unbekannter_oder_inaktiver_user_400(monkeypatch):
    h = Harness(monkeypatch)
    token_known = generate_password_reset_token(
        "user@demo.local", user_id=str(uuid4())
    )

    for load_result in (None, mitarbeiter_obj(is_active=False)):
        h.patch("load_by_sub", load_result)
        with pytest.raises(HTTPException) as exc:
            await reset_router.confirm_password_reset(
                request=make_request(path="/api/v1/auth/password-reset-confirm"),
                data=PasswordResetConfirm(token=token_known, new_password="NewSecret99!"),
                db=h.db,
            )
        assert exc.value.status_code == 400
    h.audit.log.assert_not_awaited()
    h.db.commit.assert_not_awaited()


def test_neues_passwort_mindestlaenge_validiert():
    with pytest.raises(ValidationError):
        PasswordResetConfirm(token="x", new_password="short")
    # Grenze liegt bei 8 Zeichen (wie change-password)
    PasswordResetConfirm(token="x", new_password="ab12cd34")


@pytest.mark.parametrize("passwort", ["12345678", "password", "NoDigits!?", "12 34 56 78"])
def test_neues_passwort_buchstaben_und_zahlen(passwort):
    # die dokumentierte Richtlinie: Buchstaben UND Zahlen, auf jeder Route
    for modell, koerper in (
        (PasswordResetConfirm, {"token": "x", "new_password": passwort}),
        (ChangePasswordRequest, {"old_password": "alt", "new_password": passwort}),
        (AdminResetPasswordRequest, {"user_id": "00000000-0000-0000-0000-000000000001", "new_password": passwort}),
    ):
        with pytest.raises(ValidationError):
            modell(**koerper)


# === E-Mail-Service / Inhalt ===============================================


def test_build_reset_url_format():
    url = build_reset_url("abc.def")
    base = reset_router.settings.FRONTEND_URL.rstrip("/")
    assert url == f"{base}/passwort-reset?token=abc.def"


def test_render_reset_email_html_und_text_mit_template():
    url = build_reset_url("tok123")
    content = render_reset_email(
        user_name="Tina Test",
        tenant_name="Kolonne Nord",
        reset_url=url,
        expires_minutes=60,
    )
    assert url in content.html
    assert "Kolonne Nord" in content.html
    assert "Tina Test" in content.html
    assert url in content.text
    assert "60" in content.html  # Gueltigkeitsdauer sichtbar


async def test_send_email_ohne_smtp_raist_laut(monkeypatch):
    monkeypatch.setattr(reset_router.settings, "SMTP_HOST", None)
    with pytest.raises(EmailNotConfigured):
        await send_email(
            to="user@demo.local", subject="x", html_body="<p>x</p>", text_body="x"
        )
