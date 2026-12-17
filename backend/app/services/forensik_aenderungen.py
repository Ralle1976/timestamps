"""Aenderungshistorie (audit_change_history) als Forensik-Ereignisse.

Mandant und Zeitfenster sind erzwungen, gelesen werden `limit` Zeilen plus
eine: die letzte meldet dem Service, dass das Limit erreicht ist.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, not_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_change_history import AuditChangeHistory
from app.services.forensik_helfer import (
    datum_aus_wert,
    im_fenster,
    kuerzen,
    uuid_aus_json,
    uuid_aus_wert,
    zeilen_laden,
)
from app.services.forensik_regeln import Ereignis, format_tag
from app.utils.download_headers import dezimal_de

SATZ_TYPEN = ("mitarbeiter_stundensatz", "qualifikation_satz", "verrechnungssatz", "zuschlagssatz")
ZEITMODELL_TYPEN = ("zeitmodell", "mitarbeiter_zeitmodell", "time_model")
# Diese Typen hat die Aenderungshistorie, aber ein eigener Lader zeigt sie
# mit Werten an - sie hier noch einmal zu listen wuerde alles verdoppeln.
_VON_TYP_LADERN_ABGEDECKT = frozenset(SATZ_TYPEN + ZEITMODELL_TYPEN + ("korrektur_antrag",))

SATZ_TITEL = {
    "mitarbeiter_stundensatz": "Stundensatz",
    "qualifikation_satz": "Qualifikationssatz",
    "verrechnungssatz": "Verrechnungssatz",
    "zuschlagssatz": "Zuschlagssatz",
}
# Werte, die der Bericht nennt; alle anderen Felder bleiben ungenannt
SATZ_FELDER = {
    "lohnsatz_eur": "Lohnsatz",
    "kostensatz_eur": "Kostensatz",
    "satz_eur": "Satz",
    "prozent": "Prozent",
    "fix_eur": "Fixbetrag",
    "gueltig_von": "Gültig ab",
    "gueltig_bis": "Gültig bis",
}
AKTION_TEXT = {
    "CREATE": "angelegt",
    "UPDATE": "geändert",
    "DELETE": "gelöscht",
    "DEACTIVATE": "deaktiviert",
    "STORNO": "storniert",
}
ENTITY_LABEL = {
    "mitarbeiter": "Mitarbeiterstammsatz",
    "antrag": "Antrag",
    "auftrag_dokument": "Auftragsdokument",
    "auftrag_akte_eintrag": "Akteneintrag",
    "qualifikation": "Qualifikation",
    "plan_eintrag": "Planungseintrag",
    "konto_bewegung": "Kontobewegung",
    "merkmal_definition": "Merkmal",
    "clock_event_correction": "Uhrenkorrektur",
    "correction": "Eingangs-Korrektur",
    "betriebsferien": "Betriebsferien",
    "api_token": "API-Token",
    "abwesenheitsart": "Abwesenheitsart",
    "monats_retro_delta": "Monats-Nachkorrektur",
    "auftrag_sync": "Auftrags-Abgleich",
}


async def lade_change_history(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
    typ: str,
) -> List[Ereignis]:
    """typ: "satz", "zeitmodell" oder "aenderung" (alles andere)."""
    h = AuditChangeHistory
    bedingungen = [h.tenant_id == tenant_id, *im_fenster(h.changed_at_utc, start, ende)]
    if typ == "satz":
        bedingungen.append(h.entity_type.in_(SATZ_TYPEN))
    elif typ == "zeitmodell":
        bedingungen.append(h.entity_type.in_(ZEITMODELL_TYPEN))
    else:
        bedingungen.append(not_(h.entity_type.in_(_VON_TYP_LADERN_ABGEDECKT)))
    if mitarbeiter_id is not None:
        kennung = str(mitarbeiter_id)
        bedingungen.append(
            or_(
                *[
                    snapshot[schluessel].astext == kennung
                    for snapshot in (h.before_json, h.after_json)
                    for schluessel in ("mitarbeiter_id", "user_id")
                ],
                and_(h.entity_type == "mitarbeiter", h.entity_id == kennung),
            )
        )
    stmt = (
        select(
            h.id,
            h.entity_type,
            h.entity_id,
            h.action,
            h.actor_user_id,
            h.changed_at_utc,
            h.valid_from_date,
            h.reason,
            h.before_json,
            h.after_json,
            h.changed_fields,
        )
        .where(*bedingungen)
        .order_by(h.changed_at_utc.desc(), h.id)
        .limit(limit + 1)
    )
    return [_change_ereignis(zeile, typ) for zeile in await zeilen_laden(db, stmt)]


def _change_ereignis(zeile, typ: str) -> Ereignis:
    entity_typ, aktion = zeile["entity_type"], zeile["action"]
    vor, nach = zeile["before_json"] or {}, zeile["after_json"] or {}
    aktion_text = AKTION_TEXT.get(aktion, aktion)
    if entity_typ == "mitarbeiter":
        subject = uuid_aus_wert(zeile["entity_id"])
    else:
        subject = uuid_aus_json((nach, vor), "mitarbeiter_id", "user_id")
    details = {}
    if typ == "satz":
        titel = f"{SATZ_TITEL.get(entity_typ, entity_typ)} {aktion_text}"
        for feld in zeile["changed_fields"]:
            if feld in SATZ_FELDER:
                details[SATZ_FELDER[feld]] = _satz_wert(feld, vor.get(feld), nach.get(feld))
    elif typ == "zeitmodell":
        titel = (
            f"Zeitmodell {aktion_text}"
            if entity_typ != "mitarbeiter_zeitmodell"
            else f"Zeitmodell-Zuweisung {aktion_text}"
        )
        for schluessel, label in (("gueltig_von", "Gültig ab"), ("gueltig_bis", "Gültig bis")):
            if nach.get(schluessel) is not None:
                details[label] = format_tag(datum_aus_wert(nach[schluessel]))
    else:
        titel = f"{ENTITY_LABEL.get(entity_typ, entity_typ)} {aktion_text}"
    felder = [name for name in zeile["changed_fields"] if name not in SATZ_FELDER]
    if typ != "satz" and felder:
        details["Felder"] = ", ".join(felder[:8]) + (" …" if len(felder) > 8 else "")
    if zeile["reason"]:
        details["Grund"] = kuerzen(zeile["reason"])
    return Ereignis(
        id=f"aenderung:{zeile['id']}",
        typ=typ,
        zeitpunkt=zeile["changed_at_utc"],
        titel=titel,
        akteur_id=zeile["actor_user_id"],
        mitarbeiter_id=subject,
        wirksam_ab=zeile["valid_from_date"] or datum_aus_wert(nach.get("gueltig_von")),
        details=details,
    )


def _satz_wert(feld: str, vor, nach) -> str:
    alt, neu = (_satz_format(feld, wert) for wert in (vor, nach))
    return neu if alt == neu else f"{alt} → {neu}"


def _satz_format(feld: str, wert) -> str:
    if wert is None:
        return "–"
    if feld.endswith("_eur"):
        return f"{dezimal_de(wert)} €"
    if feld == "prozent":
        return f"{dezimal_de(wert)} %"
    tag = datum_aus_wert(wert)
    return format_tag(tag) if tag is not None else kuerzen(wert, 40)
