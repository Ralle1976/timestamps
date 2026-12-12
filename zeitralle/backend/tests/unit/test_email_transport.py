"""SMTP transport of email_service: connection modes, failure classes, the
target policy (no internal addresses in multi-tenant operation, connection to
the validated address) and the no-login-without-password rule. No network -
the smtplib classes are faked."""
import smtplib
from unittest.mock import MagicMock

import pytest

from app.core.config import settings
from app.services import email_service
from app.services.email_service import (
    EmailAuthenticationFailed,
    EmailNotConfigured,
    EmailPasswordMissing,
    EmailRecipientRefused,
    EmailSendFailed,
    EmailTargetNotAllowed,
    SmtpConfig,
    _SmtpAnAdresse,
    _ziel_adresse,
    _smtp_send,
    send_email,
)

ABSENDER = "TimeStamps <noreply@example.invalid>"
# a public address: resolving an IP literal needs no DNS, and the target is
# allowed without the private-hosts flag
OEFFENTLICH = "93.184.216.34"


def _dialog(monkeypatch):
    """Fakes both transport classes; returns (plain, ssl, server)."""
    server = MagicMock()
    server.__enter__.return_value = server
    plain, ssl_factory = MagicMock(return_value=server), MagicMock(return_value=server)
    monkeypatch.setattr(email_service, "_SmtpAnAdresse", plain)
    monkeypatch.setattr(email_service, "_SmtpsAnAdresse", ssl_factory)
    return plain, ssl_factory, server


def _smtp(security="starttls", user=None, password=None):
    return SmtpConfig(host=OEFFENTLICH, port=587, security=security, user=user, password=password)


def _nachricht():
    return email_service._build_message("an@example.invalid", "B", "<b>x</b>", None, ABSENDER)


def _fange(monkeypatch):
    gesehen = []
    monkeypatch.setattr(email_service, "_smtp_send", lambda msg, smtp: gesehen.append((msg, smtp)))
    return gesehen


def test_starttls(monkeypatch):
    plain, ssl_factory, server = _dialog(monkeypatch)

    _smtp_send(_nachricht(), _smtp(user="nr", password="geheim"))

    # the transport gets the name (for TLS) and the validated address
    assert plain.call_args.args[:3] == (OEFFENTLICH, 587, OEFFENTLICH)
    ssl_factory.assert_not_called()
    server.starttls.assert_called_once()
    server.login.assert_called_once_with("nr", "geheim")
    assert server.send_message.call_count == 1


def test_implicit_tls(monkeypatch):
    plain, ssl_factory, server = _dialog(monkeypatch)

    _smtp_send(_nachricht(), SmtpConfig(host=OEFFENTLICH, port=465, security="ssl", user="nr", password="p"))

    ssl_factory.assert_called_once()
    plain.assert_not_called()
    server.starttls.assert_not_called()
    server.login.assert_called_once_with("nr", "p")


def test_plaintext(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", True)
    _, _, server = _dialog(monkeypatch)

    _smtp_send(_nachricht(), SmtpConfig(host="127.0.0.1", port=25, security="none"))

    server.starttls.assert_not_called()
    server.login.assert_not_called()
    assert server.send_message.call_count == 1


def test_plaintext_refused(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", False)
    plain, ssl_factory, _ = _dialog(monkeypatch)

    with pytest.raises(EmailSendFailed):
        _smtp_send(_nachricht(), _smtp(security="none"))
    plain.assert_not_called()
    ssl_factory.assert_not_called()


@pytest.mark.parametrize("ziel", ["localhost", "127.0.0.1", "10.0." + "0.1", "192.168." + "1.1", "169.254.169.254", "::1"])
def test_internal_targets_refused(monkeypatch, ziel):
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", False)
    plain, ssl_factory, _ = _dialog(monkeypatch)

    with pytest.raises(EmailSendFailed):
        _smtp_send(_nachricht(), SmtpConfig(host=ziel, port=587, user="nr", password="p"))
    plain.assert_not_called()
    ssl_factory.assert_not_called()


def test_private_targets_only_where_allowed():
    assert _ziel_adresse("127.0.0.1", nur_oeffentlich=False) == "127.0.0.1"
    with pytest.raises(EmailTargetNotAllowed):
        _ziel_adresse("169.254.169.254", nur_oeffentlich=False)


def test_public_targets_only():
    assert _ziel_adresse(OEFFENTLICH, nur_oeffentlich=True) == OEFFENTLICH
    with pytest.raises(EmailTargetNotAllowed):
        _ziel_adresse("127.0.0.1", nur_oeffentlich=True)


def test_env_default_is_trusted(monkeypatch):
    """The server defaults come from the operator: an internal relay there is
    not subject to the policy for hosts picked on the settings page."""
    monkeypatch.setattr(settings, "SMTP_ALLOW_PRIVATE_HOSTS", False)
    monkeypatch.setattr(settings, "SMTP_HOST", "127.0.0.1")
    plain, _, _ = _dialog(monkeypatch)
    smtp = SmtpConfig.from_env()

    assert smtp.trusted is True
    _smtp_send(_nachricht(), smtp)
    plain.assert_called_once()

    monkeypatch.setattr(settings, "SMTP_HOST", "169.254.169.254")
    with pytest.raises(EmailTargetNotAllowed):
        _smtp_send(_nachricht(), SmtpConfig.from_env())


def test_unresolvable():
    with pytest.raises(OSError):
        _ziel_adresse("gibt-es-nicht.example.invalid", nur_oeffentlich=True)


def test_connects_to_the_validated_address(monkeypatch):
    verbinden = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(email_service.socket, "create_connection", verbinden)
    server = _SmtpAnAdresse.__new__(_SmtpAnAdresse)
    server.adresse = OEFFENTLICH
    server.source_address = None

    server._get_socket("mail.example.invalid", 587, 7)

    verbinden.assert_called_once_with((OEFFENTLICH, 587), 7, None)


def test_no_login_without_password(monkeypatch):
    plain, ssl_factory, _ = _dialog(monkeypatch)

    with pytest.raises(EmailPasswordMissing):
        _smtp_send(_nachricht(), _smtp(user="nr"))
    plain.assert_not_called()
    ssl_factory.assert_not_called()


async def test_failure_classes(monkeypatch):
    faelle = [
        (smtplib.SMTPAuthenticationError(535, b"denied"), EmailAuthenticationFailed),
        (smtplib.SMTPRecipientsRefused({"an@example.invalid": (550, b"no")}), EmailRecipientRefused),
        (smtplib.SMTPSenderRefused(550, b"no", ABSENDER), EmailRecipientRefused),
        (smtplib.SMTPConnectError(421, b"busy"), EmailSendFailed),
        (OSError("unreachable"), EmailSendFailed),
        (EmailPasswordMissing("x"), EmailPasswordMissing),
    ]
    for fehler, erwartet in faelle:

        def kaputt(msg, smtp, fehler=fehler):
            raise fehler

        monkeypatch.setattr(email_service, "_smtp_send", kaputt)

        with pytest.raises(erwartet) as exc:
            await send_email("an@example.invalid", "B", "<b>x</b>", smtp=_smtp())
        if isinstance(fehler, EmailNotConfigured):
            assert exc.value is fehler  # app errors pass through unchanged
        else:
            assert exc.value.__cause__ is fehler


async def test_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", None)

    with pytest.raises(EmailNotConfigured):
        await send_email("an@example.invalid", "B", "<b>x</b>")


async def test_sender(monkeypatch):
    gesehen = _fange(monkeypatch)
    smtp = _smtp(user="nr", password="geheim")

    await send_email("an@example.invalid", "B", "<b>x</b>", smtp=smtp, sender="Team <team@example.invalid>")

    (msg, uebergeben), = gesehen
    assert msg["From"] == "Team <team@example.invalid>"
    assert uebergeben == smtp


async def test_env_fallback(monkeypatch):
    gesehen = _fange(monkeypatch)
    monkeypatch.setattr(settings, "SMTP_HOST", "relay.example.invalid")
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_USER", "nr")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "geheim")
    monkeypatch.setattr(settings, "EMAIL_FROM", ABSENDER)

    await send_email("an@example.invalid", "B", "<b>x</b>")

    (msg, smtp), = gesehen
    assert smtp == SmtpConfig(host="relay.example.invalid", port=465, security="ssl", user="nr",
                              password="geheim", trusted=True)
    assert msg["From"] == ABSENDER


def test_env_empty(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", None)

    assert SmtpConfig.from_env() is None
