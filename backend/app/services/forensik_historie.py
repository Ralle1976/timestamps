"""Stammdaten, Kontobewegungen, Vier-Augen-Freigaben und Monatsabschluesse
als Forensik-Ereignisse.

Mandant und Zeitfenster sind erzwungen, gelesen werden `limit` Zeilen plus
eine: die letzte meldet dem Service, dass das Limit erreicht ist.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monatsabschluss import Monatsabschluss
from app.models.vier_augen import VierAugenFreigabe
from app.models.wave5 import KontoBewegung, MitarbeiterHistorie
from app.services.forensik_helfer import im_fenster, kuerzen, uuid_aus_json, zeilen_laden
from app.services.forensik_regeln import Ereignis, als_utc, format_tag
from app.utils.download_headers import dezimal_de

KATEGORIE_LABEL = {
    "beschaeftigung": "Beschäftigung",
    "qualifikation": "Qualifikation",
    "abteilung": "Abteilung",
    "stammabteilung": "Stammabteilung",
    "rolle": "Rolle",
    "erfassungsmodus": "Erfassungsmodus",
}
STAMMDATEN_AKTION = {
    "eintritt": "Eintritt",
    "austritt": "Austritt",
    "wiedereintritt": "Wiedereintritt",
    "wechsel": "Wechsel",
}
KONTO_LABEL = {"ueberstunden": "Überstundenkonto", "urlaub": "Urlaubskonto"}
VORGANG_LABEL = {
    "auszahlung": "Auszahlung",
    "korrektur": "Korrektur",
    "uebertrag": "Übertrag",
    "verfall": "Verfall",
    "storno": "Storno",
}
VIER_AUGEN_AKTION = {
    "sammel_storno": "Sammelstorno",
    "export_wiedereroeffnung": "Export-Wiedereröffnung",
    "satz_aenderung": "Satzänderung",
    "dsgvo_anonymisierung": "DSGVO-Anonymisierung",
    "mfa_reset": "MFA-Reset",
}
VIER_AUGEN_STATUS = {
    "freigegeben": "freigegeben",
    "abgelehnt": "abgelehnt",
    "abgelaufen": "abgelaufen",
    "offen": "offen",
}
_MONATE = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)
# (Spalte, Text, Akteurs-Spalte)
_ABSCHLUSS_SCHRITTE = (
    ("freigabe_am", "freigegeben", None),
    ("geprueft_am", "geprüft", "geprueft_von"),
    ("festgeschrieben_am", "festgeschrieben", "festgeschrieben_von"),
)


async def lade_stammdaten(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    h = MitarbeiterHistorie
    bedingungen = [h.tenant_id == tenant_id, *im_fenster(h.created_at, start, ende)]
    if mitarbeiter_id is not None:
        bedingungen.append(h.mitarbeiter_id == mitarbeiter_id)
    stmt = (
        select(
            h.id, h.mitarbeiter_id, h.kategorie, h.aktion, h.alter_wert, h.neuer_wert,
            h.gueltig_ab, h.grund, h.actor_user_id, h.created_at,
        )
        .where(*bedingungen)
        .order_by(h.created_at.desc(), h.id)
        .limit(limit + 1)
    )
    return [_stammdaten_ereignis(zeile) for zeile in await zeilen_laden(db, stmt)]


def _stammdaten_ereignis(zeile) -> Ereignis:
    kategorie = KATEGORIE_LABEL.get(zeile["kategorie"], zeile["kategorie"])
    aktion = STAMMDATEN_AKTION.get(zeile["aktion"], zeile["aktion"])
    titel = f"{kategorie} gewechselt" if aktion == "Wechsel" else f"{aktion}: {kategorie}"
    details = {"Alt": kuerzen(zeile["alter_wert"], 60), "Neu": kuerzen(zeile["neuer_wert"], 60)}
    if zeile["grund"]:
        details["Grund"] = kuerzen(zeile["grund"])
    return Ereignis(
        id=f"stammdaten:{zeile['id']}",
        typ="stammdaten",
        zeitpunkt=zeile["created_at"],
        titel=titel,
        mitarbeiter_id=zeile["mitarbeiter_id"],
        akteur_id=zeile["actor_user_id"],
        wirksam_ab=zeile["gueltig_ab"],
        details=details,
    )


async def lade_kontobewegungen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    k = KontoBewegung
    bedingungen = [k.tenant_id == tenant_id, *im_fenster(k.created_at, start, ende)]
    if mitarbeiter_id is not None:
        bedingungen.append(k.user_id == mitarbeiter_id)
    stmt = (
        select(
            k.id, k.user_id, k.konto_typ, k.vorgangsart, k.betrag, k.periode_jahr,
            k.periode_monat, k.gueltig_am, k.grund, k.actor_user_id, k.created_at,
        )
        .where(*bedingungen)
        .order_by(k.created_at.desc(), k.id)
        .limit(limit + 1)
    )
    return [_konto_ereignis(zeile) for zeile in await zeilen_laden(db, stmt)]


def _konto_ereignis(zeile) -> Ereignis:
    konto = KONTO_LABEL.get(zeile["konto_typ"], zeile["konto_typ"])
    vorgang = VORGANG_LABEL.get(zeile["vorgangsart"], zeile["vorgangsart"])
    monat = zeile["periode_monat"]
    periode = f"{monat:02d}/{zeile['periode_jahr']}" if monat else str(zeile["periode_jahr"])
    return Ereignis(
        id=f"konto:{zeile['id']}",
        typ="konto",
        zeitpunkt=zeile["created_at"],
        titel=f"Kontobewegung: {vorgang} ({konto})",
        mitarbeiter_id=zeile["user_id"],
        akteur_id=zeile["actor_user_id"],
        wirksam_ab=zeile["gueltig_am"],
        details={
            "Betrag": dezimal_de(zeile["betrag"]),
            "Periode": periode,
            "Gültig am": format_tag(zeile["gueltig_am"]),
            "Grund": kuerzen(zeile["grund"]),
        },
    )


async def lade_vier_augen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    """Anforderung und Entscheidung einer Freigabe, je als eigenes Ereignis."""
    v = VierAugenFreigabe
    beruehrt = func.coalesce(v.entschieden_am, v.angefordert_am)
    bedingungen = [
        v.tenant_id == tenant_id,
        or_(
            and_(*im_fenster(v.angefordert_am, start, ende)),
            and_(v.entschieden_am.is_not(None), *im_fenster(v.entschieden_am, start, ende)),
        ),
    ]
    if mitarbeiter_id is not None:
        # Die Person steht im JSON-Ziel; dieselben Schluessel wie in _vier_augen_ereignisse
        kennung = str(mitarbeiter_id)
        bedingungen.append(
            or_(
                func.lower(v.ziel_referenz["mitarbeiter_id"].astext) == kennung,
                func.lower(v.ziel_referenz["user_id"].astext) == kennung,
            )
        )
    stmt = (
        select(
            v.id, v.aktion, v.ziel_referenz, v.grund, v.angefordert_von, v.freigegeben_von,
            v.status, v.ablehnungsgrund, v.angefordert_am, v.entschieden_am,
        )
        .where(*bedingungen)
        .order_by(beruehrt.desc(), v.id)
        .limit(limit + 1)
    )
    ereignisse: List[Ereignis] = []
    for zeile in await zeilen_laden(db, stmt):
        ereignisse.extend(_vier_augen_ereignisse(zeile, start, ende))
    return ereignisse


def _vier_augen_ereignisse(zeile, start: datetime, ende: datetime) -> List[Ereignis]:
    ziel = zeile["ziel_referenz"] or {}
    aktion = VIER_AUGEN_AKTION.get(zeile["aktion"], zeile["aktion"])
    subject = uuid_aus_json((ziel,), "mitarbeiter_id", "user_id")
    details = {
        "Aktion": aktion,
        "Ziel": ", ".join(f"{kuerzen(k, 30)}: {kuerzen(w, 40)}" for k, w in ziel.items()),
        "Grund": kuerzen(zeile["grund"]),
    }
    ereignisse = []
    if start <= als_utc(zeile["angefordert_am"]) <= ende:
        ereignisse.append(
            Ereignis(
                id=f"vier_augen:{zeile['id']}:anforderung",
                typ="vier_augen",
                zeitpunkt=zeile["angefordert_am"],
                titel=f"Vier-Augen-Freigabe angefordert: {aktion}",
                akteur_id=zeile["angefordert_von"],
                mitarbeiter_id=subject,
                details=dict(details),
            )
        )
    entschieden = zeile["entschieden_am"]
    if entschieden is not None and start <= als_utc(entschieden) <= ende:
        status = VIER_AUGEN_STATUS.get(zeile["status"], zeile["status"])
        details["Status"] = status
        if zeile["ablehnungsgrund"]:
            details["Ablehnungsgrund"] = kuerzen(zeile["ablehnungsgrund"])
        ereignisse.append(
            Ereignis(
                id=f"vier_augen:{zeile['id']}:entscheidung",
                typ="vier_augen",
                zeitpunkt=entschieden,
                titel=f"Vier-Augen-Freigabe {status}: {aktion}",
                akteur_id=zeile["freigegeben_von"],
                mitarbeiter_id=subject,
                details=details,
            )
        )
    return ereignisse


async def lade_abschluesse(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    """Freigabe, Pruefung und Festschreibung eines Monats, je ein Ereignis."""
    m = Monatsabschluss
    spalten = [getattr(m, name) for name, _, _ in _ABSCHLUSS_SCHRITTE]
    bedingungen = [
        m.tenant_id == tenant_id,
        or_(*[and_(spalte.is_not(None), *im_fenster(spalte, start, ende)) for spalte in spalten]),
    ]
    if mitarbeiter_id is not None:
        bedingungen.append(m.user_id == mitarbeiter_id)
    stmt = (
        select(
            m.id, m.user_id, m.jahr, m.monat, m.stufe, m.freigabe_kommentar,
            *spalten, m.geprueft_von, m.festgeschrieben_von,
        )
        .where(*bedingungen)
        .order_by(func.greatest(*spalten).desc(), m.id)
        .limit(limit + 1)
    )
    ereignisse: List[Ereignis] = []
    for zeile in await zeilen_laden(db, stmt):
        ereignisse.extend(_abschluss_ereignisse(zeile, start, ende))
    return ereignisse


def _abschluss_ereignisse(zeile, start: datetime, ende: datetime) -> List[Ereignis]:
    monat = f"{_MONATE[zeile['monat'] - 1]} {zeile['jahr']}"
    ereignisse = []
    for name, text, akteur_spalte in _ABSCHLUSS_SCHRITTE:
        zeitpunkt = zeile[name]
        if zeitpunkt is None or not start <= als_utc(zeitpunkt) <= ende:
            continue
        details = {"Monat": monat, "Stufe": zeile["stufe"]}
        if name == "freigabe_am" and zeile["freigabe_kommentar"]:
            details["Kommentar"] = kuerzen(zeile["freigabe_kommentar"])
        ereignisse.append(
            Ereignis(
                id=f"abschluss:{zeile['id']}:{name}",
                typ="abschluss",
                zeitpunkt=zeitpunkt,
                titel=f"Monatsabschluss {text}: {monat}",
                mitarbeiter_id=zeile["user_id"],
                akteur_id=zeile[akteur_spalte] if akteur_spalte else None,
                details=details,
            )
        )
    return ereignisse
