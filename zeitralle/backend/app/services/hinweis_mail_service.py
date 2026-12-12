"""
TimeStamps Backend - Hinweis-Uebersicht per Mail (MS 13)

Sends the open hints of a tenant to the admin's own address. The mail server
comes from the tenant settings and falls back to the environment; without one
the request answers 422 (nothing is sent silently).

The digest is also what the daily cron sends - but the cron only writes when
at least one hint is open.
"""
from datetime import datetime
from typing import Dict, Optional, Sequence, Tuple
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.services.email_service import EmailError, send_email
from app.services.hinweis_service import HinweisService
from app.services.tenant_settings_service import MailSettingsService
from app.utils.schichtpaarung import LOKALE_ZEITZONE

logger = structlog.get_logger()

ENTITAET = "hinweis"


class HinweisMailNichtKonfiguriert(Exception):
    pass


def _betreff(anzahl: int) -> str:
    return f"TimeStamps: {anzahl} offene Hinweise" if anzahl else "TimeStamps: keine offenen Hinweise"


def rendere_uebersicht(
    hinweise: Sequence, *, mandant: str
) -> Tuple[str, str, str]:
    """(subject, html, text) of the digest - one line per hint, critical first."""
    betreff = _betreff(len(hinweise))
    kopf = f"Offene Hinweise für {mandant}"
    if not hinweise:
        return (
            betreff,
            f"<p>{kopf}: keine.</p>",
            f"{kopf}: keine.",
        )
    zeilen = [
        f'<tr><td style="padding:4px 8px;color:#b91c1c;font-weight:600">'
        f'{"Kritisch" if hinweis.schwere == "kritisch" else "Warnung"}</td>'
        f'<td style="padding:4px 8px"><strong>{hinweis.titel}</strong><br>{hinweis.text}</td></tr>'
        for hinweis in hinweise
    ]
    html = (
        f"<p>{kopf} ({len(hinweise)}):</p><table cellspacing='0' cellpadding='0'>"
        + "".join(zeilen)
        + "</table>"
        f"<p style='color:#6b7280;font-size:12px'>Stand: "
        f"{datetime.now(LOKALE_ZEITZONE):%d.%m.%Y %H:%M} Uhr. "
        "Erledigte Hinweise lassen sich in der App für sieben Tage ausblenden.</p>"
    )
    text = "\n".join(
        f"- {hinweis.titel}: {hinweis.text}" for hinweis in hinweise
    )
    return betreff, html, f"{kopf} ({len(hinweise)}):\n{text}"


class HinweisMailService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.hinweise = HinweisService(session)
        self.audit = AuditRepo(session)

    async def sende_uebersicht(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        rolle: Optional[str],
        email: Optional[str],
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, object]:
        if not email:
            raise HinweisMailNichtKonfiguriert(
                "Für Ihr Konto ist keine E-Mail-Adresse hinterlegt."
            )
        smtp, sender = await MailSettingsService(self.session).smtp_for(tenant_id)
        if smtp is None:
            raise HinweisMailNichtKonfiguriert(
                "Es ist kein Mailserver konfiguriert. Bitte zuerst unter Einstellungen eintragen."
            )
        offene, _ = await self.hinweise.sammle(
            tenant_id=tenant_id, user_id=user_id, rolle=rolle
        )
        mandant = (
            await self.session.execute(select(Tenant.name).where(Tenant.id == tenant_id))
        ).scalar_one_or_none() or ""
        betreff, html, text = rendere_uebersicht(offene, mandant=mandant)
        try:
            await send_email(
                to=email, subject=betreff, html_body=html, text_body=text,
                smtp=smtp, sender=sender,
            )
        except EmailError as exc:
            logger.error("hinweis_uebersicht_mail_failed", tenant_id=str(tenant_id))
            raise HinweisMailNichtKonfiguriert(f"Der Versand ist fehlgeschlagen: {exc}")
        await self.audit.log(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion="hinweis_uebersicht_mail",
            entitaet_typ=ENTITAET,
            entitaet_id=tenant_id,
            neuer_wert={"anzahl": len(offene)},
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        return {"gesendet_an": email, "hinweise": len(offene)}
