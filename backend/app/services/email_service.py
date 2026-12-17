"""
TimeStamps Backend - Email Service (SMTP transport)

Generic transport for transactional emails (password reset, GDPR
notifications). aiosmtplib is not a project dependency, so smtplib
runs in a worker thread via asyncio.to_thread — no new dependency and
the event loop is never blocked by SMTP.

Fails loudly: without a mail server send_email raises EmailNotConfigured
instead of pretending success. A silent no-op would hide a broken
production setup behind seemingly sent emails.

The mail server comes from the tenant settings (settings page, see
MailSettingsService.smtp_for) or, when the tenant has none, from the
environment.
"""
import asyncio
import ipaddress
import smtplib
import socket
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

import structlog
from jinja2 import Environment, FileSystemLoader, TemplateNotFound

from app.core.config import settings
from app.core.ssrf import is_public_ip

logger = structlog.get_logger()

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates" / "email"

SMTP_TIMEOUT_SECONDS = 15
SMTP_IMPLICIT_TLS_PORT = 465


class EmailError(RuntimeError):
    """Base class for email delivery problems."""


class EmailNotConfigured(EmailError):
    """SMTP_HOST is not set — email delivery is impossible."""


class EmailSendFailed(EmailError):
    """SMTP connection or dialogue failed."""


# =============================================================================
# TEMPLATE RENDERING
# =============================================================================

_template_env: Optional[Environment] = None


def _get_template_env() -> Environment:
    # Lazy singleton; autoescape because rendered names/links end up
    # in HTML bodies (XSS must not travel through the mailbox).
    global _template_env
    if _template_env is None:
        _template_env = Environment(
            loader=FileSystemLoader(str(TEMPLATE_DIR)),
            autoescape=True,
        )
    return _template_env


def render_email_template(name: str, **context) -> Optional[str]:
    """Render templates/email/<name>. Returns None if the file does
    not exist — callers fall back to their inline layout."""
    try:
        return _get_template_env().get_template(name).render(**context)
    except TemplateNotFound:
        logger.warning("email_template_missing", template=name)
        return None


# =============================================================================
# SENDING
# =============================================================================


@dataclass(frozen=True)
class SmtpConfig:
    """One mail server: from the tenant settings or from the environment."""

    host: str
    port: int
    security: str = "starttls"  # starttls | ssl | none
    user: Optional[str] = None
    password: Optional[str] = None
    # set for the server defaults: the operator configured them, so the
    # target policy for a host that a tenant admin picked does not apply
    trusted: bool = False

    @classmethod
    def from_env(cls) -> Optional["SmtpConfig"]:
        """The server defaults; None when the environment has no SMTP_HOST."""
        if not settings.SMTP_HOST:
            return None
        security = "ssl" if settings.SMTP_PORT == SMTP_IMPLICIT_TLS_PORT else "starttls"
        return cls(
            host=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            security=security,
            user=settings.SMTP_USER or None,
            password=settings.SMTP_PASSWORD if settings.SMTP_USER else None,
            trusted=True,
        )


class EmailAuthenticationFailed(EmailSendFailed):
    """The mail server rejected user name or password."""


class EmailRecipientRefused(EmailSendFailed):
    """The mail server refused the sender or the recipient."""


class EmailTargetNotAllowed(EmailSendFailed):
    """The mail server address is not allowed (internal target, no public
    address) - distinct so the settings page can say what to change."""


class EmailPasswordMissing(EmailNotConfigured):
    """A user name is set but no readable password - no login is attempted."""


def _build_message(
    to: str, subject: str, html_body: str, text_body: Optional[str], sender: Optional[str]
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender or settings.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text_body or "Diese E-Mail benötigt einen HTML-fähigen Mailclient.")
    msg.add_alternative(html_body, subtype="html")
    return msg


class _SmtpAnAdresse(smtplib.SMTP):
    """Connects to the address that was validated instead of resolving the
    name a second time - a DNS answer can change in between. smtplib connects
    in its constructor, so the address is set before that."""

    def __init__(self, host, port, adresse, **kwargs):
        self.adresse = adresse
        super().__init__(host, port, **kwargs)

    def _get_socket(self, host, port, timeout=None):
        return socket.create_connection((self.adresse, port), timeout, self.source_address)


class _SmtpsAnAdresse(smtplib.SMTP_SSL):
    def __init__(self, host, port, adresse, **kwargs):
        self.adresse = adresse
        super().__init__(host, port, **kwargs)

    def _get_socket(self, host, port, timeout=None):
        sock = socket.create_connection((self.adresse, port), timeout, self.source_address)
        return self.context.wrap_socket(sock, server_hostname=self._host)


def _ziel_adresse(host: str, *, nur_oeffentlich: bool) -> str:
    """The validated address the mail dialogue connects to.

    An admin picks the host on the settings page. While only public
    addresses are accepted, every resolved address has to be public:
    otherwise the backend could be turned against internal services (db,
    redis, cloud metadata) and an open port could be read from timing and
    error category. Link-local is never allowed."""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise OSError(f"cannot resolve mail server '{host}'") from exc
    addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if nur_oeffentlich:
        refused = [a for a in addresses if not is_public_ip(str(a))]
    else:
        refused = [a for a in addresses if a.is_link_local or a.is_unspecified]
    if refused or not addresses:
        raise EmailTargetNotAllowed("mail server address is not allowed")
    return str(addresses[0])


def _smtp_send(msg: EmailMessage, smtp: SmtpConfig) -> None:
    """Blocking SMTP dialogue - only ever called via asyncio.to_thread."""
    # the server defaults come from the operator; a host picked on the
    # settings page is only trusted where internal mail servers are allowed
    internal_allowed = smtp.trusted or settings.SMTP_ALLOW_PRIVATE_HOSTS
    if smtp.security == "none" and not internal_allowed:
        raise EmailTargetNotAllowed("unencrypted SMTP is only allowed for internal mail servers")
    if smtp.user and not smtp.password:
        # no login with an empty password: repeated failures lock the
        # account at the provider, and the mail would be lost either way
        raise EmailPasswordMissing("SMTP password is missing")
    adresse = _ziel_adresse(smtp.host, nur_oeffentlich=not internal_allowed)
    context = ssl.create_default_context()
    if smtp.security == "ssl":
        server = _SmtpsAnAdresse(
            smtp.host, smtp.port, adresse, timeout=SMTP_TIMEOUT_SECONDS, context=context
        )
    else:
        server = _SmtpAnAdresse(smtp.host, smtp.port, adresse, timeout=SMTP_TIMEOUT_SECONDS)
    with server:
        if smtp.security == "starttls":
            server.starttls(context=context)
        if smtp.user:
            server.login(smtp.user, smtp.password)
        server.send_message(msg)


async def send_email(
    to: str,
    subject: str,
    html_body: str,
    text_body: Optional[str] = None,
    *,
    smtp: Optional[SmtpConfig] = None,
    sender: Optional[str] = None,
) -> None:
    """Send a transactional email (HTML with plain-text alternative).

    smtp/sender are the tenant's mail settings; without them the environment
    is used.

    Raises:
        EmailNotConfigured: neither tenant nor environment has a mail server.
        EmailPasswordMissing: user name set, password missing or not decryptable.
        EmailAuthenticationFailed: user name or password rejected.
        EmailRecipientRefused: sender or recipient rejected.
        EmailSendFailed: connection/TLS/dialogue error.
    """
    if settings.DEMO_MODE:
        logger.info("demo_email_blocked", to=to, subject=subject)
        return

    if smtp is None:
        smtp = SmtpConfig.from_env()
    if smtp is None:
        logger.error("email_not_configured", hint="SMTP_HOST is empty")
        raise EmailNotConfigured("Email delivery is not configured (SMTP_HOST missing)")

    msg = _build_message(to, subject, html_body, text_body, sender)
    try:
        await asyncio.to_thread(_smtp_send, msg, smtp)
    except EmailError:
        raise
    except smtplib.SMTPAuthenticationError as e:
        logger.error("email_smtp_auth_failed", host=smtp.host)
        raise EmailAuthenticationFailed("SMTP authentication failed") from e
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as e:
        logger.error("email_smtp_refused", error=str(e))
        raise EmailRecipientRefused("SMTP sender or recipient refused") from e
    except (smtplib.SMTPException, OSError) as e:
        logger.error("email_smtp_error", error=str(e))
        raise EmailSendFailed(f"SMTP delivery failed: {e}") from e
    logger.info("email_sent", to=to, subject=subject)
