"""Zustellung der Betroffenenbenachrichtigung (DSGVO Art. 34) per E-Mail.

Der Ausgang des Versands entscheidet ueber den Status jedes Eintrags:
SUCCESS nur, wenn send_email ohne Fehler zurueckkam, FAILED mit Grund sonst.
Im Demo-Modus wird nichts zugestellt und der Eintrag steht als SIMULATED im
Register - send_email kaeme dort ohne Fehler zurueck, SUCCESS waere
vorgetaeuscht. Ohne Mailweg wird nichts eingetragen.

Der SMTP-Dialog bleibt im Server-Log; im Register steht ein Grund, den die
Administration lesen kann.
"""
import html
from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.data_breach import DataBreach
from app.models.mitarbeiter import Mitarbeiter
from app.services.email_service import (
    EmailAuthenticationFailed,
    EmailNotConfigured,
    EmailRecipientRefused,
    EmailSendFailed,
    EmailTargetNotAllowed,
    send_email,
)
from app.services.tenant_settings_service import MailSettingsService

BETREFF = "Information über eine Datenpanne"


class ZustellungNichtKonfiguriert(ValueError):
    """Weder der Mandant noch der Server hat einen Mailweg."""


_GRUENDE = {
    EmailRecipientRefused: "Mailserver hat den Empfänger abgelehnt",
    EmailAuthenticationFailed: "Anmeldung am Mailserver fehlgeschlagen",
    EmailTargetNotAllowed: "Die Mailserver-Adresse ist nicht zugelassen",
    EmailNotConfigured: "Mailserver ist nicht oder unvollständig konfiguriert",
    EmailSendFailed: "Verbindung zum Mailserver fehlgeschlagen",
}


def _grund(fehler: Exception) -> str:
    for klasse in type(fehler).__mro__:
        if klasse in _GRUENDE:
            return _GRUENDE[klasse]
    return f"Unerwarteter Fehler beim Versand ({type(fehler).__name__})"


def _einstieg(beschreibung: str, message_template: Optional[str]) -> str:
    """Die eroeffnenden Zeilen; die Vorlage ersetzt sie, {beschreibung} wird eingesetzt."""
    if message_template:
        # replace statt format: geschweifte Klammern in der Vorlage bleiben harmlos
        return message_template.replace("{beschreibung}", beschreibung)
    return (
        "Sehr geehrte Damen und Herren,\n\n"
        "wir müssen Sie über eine Datenpanne informieren, die auch Ihre "
        "personenbezogenen Daten betreffen kann.\n\n"
        f"Vorfall: {beschreibung}"
    )


def nachricht(breach: DataBreach, *, message_template: Optional[str], massnahmen: List[str]) -> str:
    """Der Text an die betroffene Person: Vorfall, Datenarten, gegebenenfalls Maßnahmen."""
    kategorien = ", ".join(breach.affected_data_categories or []) or "keine Angabe"
    zeilen = [_einstieg(breach.description, message_template), "", f"Betroffene Datenarten: {kategorien}"]
    if massnahmen:
        zeilen += ["", "Was unternommen wurde:"] + [f"- {schritt}" for schritt in massnahmen]
    zeilen += ["", "Fragen zu diesem Vorfall beantwortet die Datenschutzkontaktstelle Ihres Arbeitgebers."]
    return "\n".join(zeilen)


def _html(text: str) -> str:
    """Dieselben Absaetze als HTML; der Text stammt aus dem Register und wird maskiert."""
    absaetze = "".join(
        f"<p>{html.escape(absatz).replace(chr(10), '<br>')}</p>" for absatz in text.split("\n\n")
    )
    return f"<html><body>{absaetze}</body></html>"


async def betroffene_benachrichtigen(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    breach: DataBreach,
    user_ids: List[UUID],
    message_template: Optional[str],
    include_remediation_steps: bool,
) -> List[Dict[str, object]]:
    """Stellt je Person eine Mitteilung zu und liefert ihre Register-Eintraege.

    Die Eintraege bleiben in der Reihenfolge der Kennungen, auch wenn einzelne
    Zustellungen scheitern - der Aufrufer traegt sie samt Zeitachse und Audit ein.
    """
    if settings.DEMO_MODE:
        smtp = sender = None
    else:
        smtp, sender = await MailSettingsService(session).smtp_for(tenant_id)
        if smtp is None:
            raise ZustellungNichtKonfiguriert("Es ist kein Mailserver konfiguriert")

    adressen = {
        str(kennung): email
        for kennung, email in (
            await session.execute(
                select(Mitarbeiter.id, Mitarbeiter.email).where(
                    Mitarbeiter.tenant_id == tenant_id,
                    Mitarbeiter.id.in_(user_ids),
                )
            )
        ).all()
    }

    massnahmen = (
        [
            f"{schritt['action']}: {schritt['details']}" if schritt.get("details") else schritt["action"]
            for schritt in breach.remediation_logs or []
        ]
        if include_remediation_steps
        else []
    )
    text = nachricht(breach, message_template=message_template, massnahmen=massnahmen)
    html_text = _html(text)
    jetzt = datetime.now(timezone.utc).isoformat()

    eintraege: List[Dict[str, object]] = []
    for kennung in dict.fromkeys(user_ids):
        eintrag: Dict[str, object] = {
            "id": str(uuid4()),
            "breach_id": str(breach.id),
            "notified_at": jetzt,
            "notified_entity": "user",
            "recipient_id": str(kennung),
            "content": text,
            "status": "FAILED",
            "error": None,
        }
        adresse = adressen.get(str(kennung))
        if adresse is None:
            eintrag["error"] = "Keine E-Mail-Adresse hinterlegt"
        elif settings.DEMO_MODE:
            eintrag["status"] = "SIMULATED"
        else:
            try:
                await send_email(
                    to=adresse, subject=BETREFF, html_body=html_text, text_body=text,
                    smtp=smtp, sender=sender,
                )
            except Exception as exc:  # jede Person bekommt ihren Ausgang im Register
                eintrag["error"] = _grund(exc)
            else:
                eintrag["status"] = "SUCCESS"
        eintraege.append(eintrag)
    return eintraege
