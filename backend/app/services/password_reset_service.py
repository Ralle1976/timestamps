"""
TimeStamps Backend - Password-Reset Mail Content (S7)

Builds the reset link and the mail bodies for the self-service
password reset. Transport (SMTP) lives in email_service; this module
only prepares content — Jinja2 template with an inline fallback so a
missing template file never blocks the reset flow.
"""
from dataclasses import dataclass

import structlog

from app.core.config import settings
from app.services.email_service import render_email_template

logger = structlog.get_logger()

RESET_EMAIL_SUBJECT = "Passwort zurücksetzen – TimeStamps"


@dataclass(frozen=True)
class ResetEmailContent:
    subject: str
    html: str
    text: str


def build_reset_url(token: str) -> str:
    """Frontend link the reset mail points to:
    {FRONTEND_URL}{RESET_PASSWORD_PATH}?token=<jwt>"""
    base = settings.FRONTEND_URL.rstrip("/")
    path = settings.RESET_PASSWORD_PATH
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}?token={token}"


def render_reset_email(
    user_name: str,
    tenant_name: str,
    reset_url: str,
    expires_minutes: int,
) -> ResetEmailContent:
    """Subject + HTML + plain-text bodies for the reset mail."""
    html = render_email_template(
        "password_reset.html",
        user_name=user_name,
        tenant_name=tenant_name,
        reset_url=reset_url,
        expires_minutes=expires_minutes,
    )
    if html is None:
        logger.warning("password_reset_template_fallback")
        html = _fallback_html(user_name, tenant_name, reset_url, expires_minutes)

    tenant_line = f" für {tenant_name}" if tenant_name else ""
    text = (
        f"Hallo {user_name},\n\n"
        f"wir haben eine Anfrage zum Zurücksetzen Ihres Passworts"
        f"{tenant_line} erhalten.\n\n"
        f"Link (gültig für {expires_minutes} Minuten):\n"
        f"{reset_url}\n\n"
        "Wenn Sie diese Anfrage nicht gestellt haben, ignorieren Sie diese "
        "E-Mail — Ihr Passwort bleibt unverändert.\n\n"
        "TimeStamps"
    )
    return ResetEmailContent(subject=RESET_EMAIL_SUBJECT, html=html, text=text)


def _fallback_html(user_name: str, tenant_name: str, reset_url: str, expires_minutes: int) -> str:
    tenant_line = f" für {tenant_name}" if tenant_name else ""
    return f"""<!DOCTYPE html>
<html lang="de">
<body style="font-family: Arial, sans-serif; color: #333;">
    <h2>Passwort zurücksetzen – TimeStamps</h2>
    <p>Hallo {user_name},</p>
    <p>wir haben eine Anfrage zum Zurücksetzen Ihres Passworts{tenant_line} erhalten.</p>
    <p>Der Link ist gültig für {expires_minutes} Minuten:</p>
    <p><a href="{reset_url}">Passwort jetzt festlegen</a></p>
    <p>Wenn Sie diese Anfrage nicht gestellt haben, ignorieren Sie diese E-Mail —
    Ihr Passwort bleibt unverändert.</p>
</body>
</html>"""
