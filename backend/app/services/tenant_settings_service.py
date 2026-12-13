"""
TimeStamps Backend - Settings (admin): mail delivery

Mail server of the tenant for /api/v1/settings. Delivery uses the tenant's
own settings first, then the server defaults from the environment. The SMTP
password is stored encrypted (settings_crypto) and goes only into the SMTP
dialogue of its own account - never into an API answer, never into the audit
log, never to a different mail server.
"""
import structlog
from typing import Any, Dict, Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.settings_crypto import decrypt_secret, encrypt_secret
from app.models.tenant import TenantSettings
from app.repositories.audit_repo import AuditRepo
from app.repositories.tenant_settings_repo import TenantSettingsRepo
from app.schemas.settings import MailSettingsPutRequest, MailSettingsResponse, SmtpSecurity
from app.services.email_service import (
    EmailAuthenticationFailed,
    EmailError,
    EmailPasswordMissing,
    EmailRecipientRefused,
    EmailTargetNotAllowed,
    SmtpConfig,
    send_email,
)

logger = structlog.get_logger()

ENTITAET = "tenant_settings"
PASSWORT_MAX = 1024

TEST_MAIL_SUBJECT = "TimeStamps: Test-E-Mail"
TEST_MAIL_HTML = (
    "<p>Diese E-Mail bestätigt, dass der E-Mail-Versand Ihrer TimeStamps-"
    "Instanz eingerichtet ist.</p>"
    "<p>Passwort-Reset-Mails werden über diesen Mailserver verschickt.</p>"
)
TEST_MAIL_TEXT = (
    "Diese E-Mail bestätigt, dass der E-Mail-Versand Ihrer TimeStamps-"
    "Instanz eingerichtet ist. Passwort-Reset-Mails werden über diesen "
    "Mailserver verschickt."
)


class MailSettingsInvalid(ValueError):
    """The input is contradictory (user name without password, password too long)."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class MailTestFailed(Exception):
    """The test mail could not be sent; grund is the failure category
    (nicht_konfiguriert, passwort, anmeldung, empfaenger, ziel, verbindung)."""

    def __init__(self, grund: str, message: str):
        super().__init__(message)
        self.grund = grund
        self.message = message


def _konto(row: TenantSettings) -> tuple:
    """The account a stored password belongs to."""
    return (row.smtp_host, row.smtp_port, row.smtp_user or "", row.smtp_security)


def _passwort(row: TenantSettings) -> Optional[str]:
    """The stored password in plain text - for the SMTP dialogue only."""
    return decrypt_secret(row.smtp_password_enc) if row.smtp_password_enc else None


def _public_values(row: TenantSettings) -> Dict[str, Any]:
    """For the audit log: everything but the password (only whether one exists)."""
    return {
        "smtp_host": row.smtp_host,
        "smtp_port": row.smtp_port,
        "smtp_user": row.smtp_user,
        "smtp_from": row.smtp_from,
        "smtp_security": row.smtp_security,
        "passwort_gesetzt": bool(row.smtp_password_enc),
    }


def _passwort_zulassen(passwort: Optional[str]) -> None:
    """Checked here and not as a schema constraint: pydantic reports a too
    long input back to the caller, in plain text."""
    if passwort and len(passwort) > PASSWORT_MAX:
        raise MailSettingsInvalid(f"Das Passwort ist zu lang (höchstens {PASSWORT_MAX} Zeichen).")


def mail_response(row: Optional[TenantSettings]) -> MailSettingsResponse:
    """Stored mail settings as the API shows them - without the password."""
    erlaubt = settings.SMTP_ALLOW_PRIVATE_HOSTS
    if row is None or not row.smtp_host:
        return MailSettingsResponse(quelle="server", unverschluesselt_erlaubt=erlaubt)
    return MailSettingsResponse(
        quelle="mandant",
        smtp_host=row.smtp_host,
        smtp_port=row.smtp_port,
        smtp_user=row.smtp_user,
        smtp_from=row.smtp_from,
        smtp_security=SmtpSecurity(row.smtp_security or "starttls"),
        # not readable any more (key changed) counts as not set
        passwort_gesetzt=_passwort(row) is not None,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
        unverschluesselt_erlaubt=erlaubt,
    )


class MailSettingsService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = TenantSettingsRepo(session)
        self.audit = AuditRepo(session)

    async def view(self, tenant_id: UUID) -> MailSettingsResponse:
        return mail_response(await self.repo.get(tenant_id=tenant_id))

    async def smtp_for(self, tenant_id: UUID) -> Tuple[Optional[SmtpConfig], Optional[str]]:
        """(mail server, sender) of the tenant: its own settings, else the
        server defaults."""
        row = await self.repo.get(tenant_id=tenant_id)
        if row is not None and row.smtp_host:
            return (
                SmtpConfig(
                    host=row.smtp_host,
                    port=row.smtp_port or 587,
                    security=row.smtp_security or "starttls",
                    user=row.smtp_user or None,
                    password=_passwort(row),
                ),
                row.smtp_from,
            )
        return SmtpConfig.from_env(), None

    async def save(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        data: MailSettingsPutRequest,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> TenantSettings:
        """Stores the mail server (upsert) and writes the audit entry - both
        in the session; the router commits. Nothing on the row changes before
        the input is validated.

        Raises:
            MailSettingsInvalid: user name without a (readable) password.
            SecretEncryptionUnavailable: the server cannot encrypt.
        """
        row = await self.repo.get_or_create(tenant_id=tenant_id)
        alt_wert = _public_values(row)
        passwort = data.smtp_password.get_secret_value() if data.smtp_password is not None else None
        _passwort_zulassen(passwort)
        neues_konto = (data.smtp_host, data.smtp_port, data.smtp_user, data.smtp_security.value)

        if passwort == "":
            password_enc = None
        elif passwort:
            password_enc = encrypt_secret(passwort)
        elif _konto(row) != neues_konto:
            # the password belongs to exactly one account: after another
            # server, user or encryption it would be sent there - and could
            # be read that way with a mail server of one's own
            password_enc = None
        else:
            password_enc = row.smtp_password_enc
        if data.smtp_user and (password_enc is None or decrypt_secret(password_enc) is None):
            raise MailSettingsInvalid(
                "Für den Benutzernamen ist ein Passwort nötig. Bitte geben Sie es ein "
                "- nach einem anderen Server oder Benutzer muss es neu eingegeben werden."
            )

        row.smtp_password_enc = password_enc
        row.smtp_host = data.smtp_host
        row.smtp_port = data.smtp_port
        row.smtp_user = data.smtp_user
        row.smtp_from = str(data.smtp_from)
        row.smtp_security = data.smtp_security.value
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="mail_settings_update",
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt_wert,
            neuer_wert=_public_values(row),
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return row

    async def delete(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        """Back to the server defaults."""
        row = await self.repo.get(tenant_id=tenant_id)
        if row is None or not row.smtp_host:
            return
        alt_wert = _public_values(row)
        row.smtp_host = None
        row.smtp_port = None
        row.smtp_user = None
        row.smtp_password_enc = None
        row.smtp_from = None
        row.smtp_security = None
        await self.session.flush()
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="mail_settings_delete",
            entitaet_typ=ENTITAET,
            entitaet_id=row.id,
            alt_wert=alt_wert,
            neuer_wert=None,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )

    async def send_test(
        self, *, tenant_id: UUID, recipient: str, data: Optional[MailSettingsPutRequest]
    ) -> str:
        """Test mail to the admin themself - with the given values or, without
        values, with the stored resp. the server mail server.

        Raises:
            MailTestFailed: with the category the UI can explain.
        """
        if data is None:
            smtp, sender = await self.smtp_for(tenant_id)
            if smtp is None:
                raise MailTestFailed(
                    "nicht_konfiguriert",
                    "Es ist kein Mailserver eingestellt und der Server hat keine Voreinstellung.",
                )
        else:
            passwort = data.smtp_password.get_secret_value() if data.smtp_password is not None else None
            try:
                _passwort_zulassen(passwort)
            except MailSettingsInvalid as exc:
                raise MailTestFailed("passwort", exc.message) from exc
            if passwort is None:
                # an omitted password means: the stored one, but only for the same account
                row = await self.repo.get(tenant_id=tenant_id)
                if row is not None and _konto(row) == (
                    data.smtp_host, data.smtp_port, data.smtp_user, data.smtp_security.value
                ):
                    passwort = _passwort(row)
            if data.smtp_user and not passwort:
                raise MailTestFailed("passwort", "Bitte das Passwort zum Benutzernamen eingeben.")
            smtp = SmtpConfig(
                host=data.smtp_host,
                port=data.smtp_port,
                security=data.smtp_security.value,
                user=data.smtp_user or None,
                password=passwort,
            )
            sender = str(data.smtp_from)

        try:
            await send_email(recipient, TEST_MAIL_SUBJECT, TEST_MAIL_HTML, TEST_MAIL_TEXT, smtp=smtp, sender=sender)
        except EmailPasswordMissing as exc:
            raise MailTestFailed(
                "passwort",
                "Das gespeicherte Passwort fehlt oder ist nicht mehr lesbar. Bitte geben Sie es neu ein.",
            ) from exc
        except EmailAuthenticationFailed as exc:
            raise MailTestFailed("anmeldung", "Der Mailserver hat Benutzername oder Passwort abgelehnt.") from exc
        except EmailRecipientRefused as exc:
            raise MailTestFailed("empfaenger", "Der Mailserver hat Absender oder Empfänger abgelehnt.") from exc
        except EmailTargetNotAllowed as exc:
            raise MailTestFailed(
                "ziel",
                "Diese Adresse ist als Mailserver nicht zugelassen. Bitte eine öffentliche Adresse verwenden "
                "und eine verschlüsselte Verbindung wählen.",
            ) from exc
        except EmailError as exc:
            logger.error("mail_settings_test_failed", error=str(exc))
            raise MailTestFailed(
                "verbindung",
                "Verbindung zum Mailserver fehlgeschlagen. Bitte Server, Port und Verschlüsselung prüfen.",
            ) from exc
        return f"Test-E-Mail gesendet an {recipient}."
