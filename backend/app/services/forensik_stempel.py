"""Stempel, Stornos und Korrekturantraege als Forensik-Ereignisse.

Alle Lader haben dieselbe Signatur und filtern zwingend nach Mandant und
Zeitfenster. Gelesen werden `limit` Zeilen plus eine: die letzte meldet dem
Service, dass das Limit erreicht ist.
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import ColumnElement, and_, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.korrektur_antrag import KorrekturAntrag
from app.models.monatsabschluss import Monatsabschluss
from app.models.zeiteintrag import Zeiteintrag
from app.services.forensik_helfer import im_fenster, kuerzen, zeilen_laden
from app.services.forensik_regeln import SCHWELLEN, Ereignis, als_utc, format_zeit, lokal
from app.utils.zeitfenster import berlin, lokaler_tag

STEMPEL_TYPEN = {
    "kommen": "Kommen",
    "gehen": "Gehen",
    "pause_start": "Pause begonnen",
    "pause_ende": "Pause beendet",
    "dienstgang": "Dienstgang",
}
TITEL_NACH_HERKUNFT = {
    "manuell": "Stempel {art} nachgetragen",
    "geklont": "Stempel {art} geklont",
    "korrektur": "Stempel {art} aus Korrektur",
}
HERKUNFT_LABEL = {
    "stempel": "Gestempelt",
    "manuell": "Manuell erfasst",
    "geklont": "Geklont",
    "korrektur": "Aus Korrektur",
}
FELD_LABEL = {"timestamp": "Zeitstempel", "typ": "Stempelart", "notiz": "Notiz"}
STATUS_TEXT = {
    "offen": "offen",
    "rueckfrage": "mit Rückfrage",
    "gegenvorschlag": "mit Gegenvorschlag",
    "freigegeben": "freigegeben",
    "abgelehnt": "abgelehnt",
    "zurueckgezogen": "zurückgezogen",
}

_STEMPEL_SPALTEN = (
    Zeiteintrag.id,
    Zeiteintrag.user_id,
    Zeiteintrag.typ,
    Zeiteintrag.timestamp,
    Zeiteintrag.created_at,
    Zeiteintrag.herkunft,
    Zeiteintrag.herkunft_grund,
    Zeiteintrag.erstellt_von_user_id,
    Zeiteintrag.client_clock_drift_sec,
    Zeiteintrag.storniert_am,
    Zeiteintrag.storniert_von,
    Zeiteintrag.storno_grund,
)


async def lade_stempel(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
    nur_anomalien: bool = False,
    drift_schwelle: int = SCHWELLEN["drift_standard_sec"],
) -> List[Ereignis]:
    z = Zeiteintrag
    bedingungen = [z.tenant_id == tenant_id, *im_fenster(z.created_at, start, ende)]
    if mitarbeiter_id is not None:
        bedingungen.append(z.user_id == mitarbeiter_id)
    if nur_anomalien:
        # Dieselben Regeln wie in forensik_regeln, hier in SQL: nur so deckt
        # die Vorselektion den ganzen Zeitraum ab, nicht die neuesten Stempel.
        stunde = extract("hour", berlin(z.timestamp))
        stunden_seit_stempel = extract("epoch", z.created_at - z.timestamp)
        bedingungen.append(
            or_(
                stunde >= SCHWELLEN["nachtstempel_von_stunde"],
                stunde < SCHWELLEN["nachtstempel_bis_stunde"],
                func.abs(z.client_clock_drift_sec) >= drift_schwelle,
                and_(
                    z.herkunft == "manuell",
                    stunden_seit_stempel > SCHWELLEN["spaet_erfasst_stunden"] * 3600,
                ),
                _nach_festschreibung(z),
            )
        )
    stmt = (
        select(*_STEMPEL_SPALTEN)
        .where(*bedingungen)
        .order_by(z.created_at.desc(), z.id)
        .limit(limit + 1)
    )
    return [_stempel_ereignis(zeile) for zeile in await zeilen_laden(db, stmt)]


def _nach_festschreibung(z: Zeiteintrag) -> ColumnElement:
    """Stempel, die nach der Festschreibung ihres Wirkungsmonats erfasst wurden."""
    m = Monatsabschluss
    ortszeit = berlin(z.timestamp)
    return (
        select(m.id)
        .where(
            m.tenant_id == z.tenant_id,
            m.user_id == z.user_id,
            m.jahr == extract("year", ortszeit),
            m.monat == extract("month", ortszeit),
            m.festgeschrieben_am.is_not(None),
            m.festgeschrieben_am < z.created_at,
        )
        .exists()
    )


async def lade_stornos(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    z = Zeiteintrag
    bedingungen = [
        z.tenant_id == tenant_id,
        z.is_storniert.is_(True),
        *im_fenster(z.storniert_am, start, ende),
    ]
    if mitarbeiter_id is not None:
        bedingungen.append(z.user_id == mitarbeiter_id)
    stmt = (
        select(*_STEMPEL_SPALTEN)
        .where(*bedingungen)
        .order_by(z.storniert_am.desc(), z.id)
        .limit(limit + 1)
    )
    return [_storno_ereignis(zeile) for zeile in await zeilen_laden(db, stmt)]


def _stempel_ereignis(zeile) -> Ereignis:
    art = STEMPEL_TYPEN.get(zeile["typ"], zeile["typ"])
    herkunft = zeile["herkunft"]
    details = {
        "Stempelart": art,
        "Stempelzeit": format_zeit(zeile["timestamp"]),
        "Herkunft": HERKUNFT_LABEL.get(herkunft, herkunft or "ohne Angabe"),
    }
    if zeile["herkunft_grund"]:
        details["Grund"] = kuerzen(zeile["herkunft_grund"])
    drift = zeile["client_clock_drift_sec"]
    if drift is not None:
        details["Drift"] = f"{drift:+d} s"
    return Ereignis(
        id=f"stempel:{zeile['id']}",
        typ="stempel",
        zeitpunkt=zeile["created_at"],
        titel=TITEL_NACH_HERKUNFT.get(herkunft, "Stempel {art}").format(art=art),
        mitarbeiter_id=zeile["user_id"],
        akteur_id=zeile["erstellt_von_user_id"] or zeile["user_id"],
        wirksam_ab=lokal(zeile["timestamp"]).date(),
        details=details,
        stempelzeit=zeile["timestamp"],
        herkunft=herkunft,
        drift_sec=drift,
    )


def _storno_ereignis(zeile) -> Ereignis:
    art = STEMPEL_TYPEN.get(zeile["typ"], zeile["typ"])
    details = {
        "Stempelart": art,
        "Stempelzeit": format_zeit(zeile["timestamp"]),
        "Grund": kuerzen(zeile["storno_grund"]) if zeile["storno_grund"] else "ohne Grund",
    }
    return Ereignis(
        id=f"storno:{zeile['id']}",
        typ="storno",
        zeitpunkt=zeile["storniert_am"],
        titel=f"Stempel storniert ({art})",
        mitarbeiter_id=zeile["user_id"],
        akteur_id=zeile["storniert_von"],
        wirksam_ab=lokal(zeile["timestamp"]).date(),
        details=details,
    )


async def lade_korrekturen(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    start: datetime,
    ende: datetime,
    limit: int,
    mitarbeiter_id: Optional[UUID] = None,
) -> List[Ereignis]:
    """Antrag und Entscheidung einer Zeile, je als eigenes Ereignis."""
    k, z = KorrekturAntrag, Zeiteintrag
    beruehrt = func.greatest(k.created_at, k.entschieden_am)
    bedingungen = [
        k.tenant_id == tenant_id,
        or_(
            and_(*im_fenster(k.created_at, start, ende)),
            and_(k.entschieden_am.is_not(None), *im_fenster(k.entschieden_am, start, ende)),
        ),
    ]
    if mitarbeiter_id is not None:
        bedingungen.append(k.user_id == mitarbeiter_id)
    stmt = (
        select(
            k.id,
            k.user_id,
            k.feld,
            k.status,
            k.grund,
            k.alt_wert,
            k.neu_wert,
            k.created_at,
            k.entschieden_am,
            k.entschieden_von,
            k.entscheidung_notiz,
            lokaler_tag(z.timestamp).label("stempel_tag"),
        )
        .select_from(k)
        .outerjoin(z, and_(z.id == k.zeiteintrag_id, z.tenant_id == k.tenant_id))
        .where(*bedingungen)
        .order_by(beruehrt.desc(), k.id)
        .limit(limit + 1)
    )
    ereignisse: List[Ereignis] = []
    for zeile in await zeilen_laden(db, stmt):
        ereignisse.extend(_korrektur_ereignisse(zeile, start, ende))
    return ereignisse


def _korrektur_ereignisse(zeile, start: datetime, ende: datetime) -> List[Ereignis]:
    feld = FELD_LABEL.get(zeile["feld"], zeile["feld"])
    gemein = {"mitarbeiter_id": zeile["user_id"], "wirksam_ab": zeile["stempel_tag"]}
    ereignisse = []
    if start <= als_utc(zeile["created_at"]) <= ende:
        ereignisse.append(
            Ereignis(
                id=f"korrektur:{zeile['id']}",
                typ="korrektur",
                zeitpunkt=zeile["created_at"],
                titel=f"Korrekturantrag gestellt: {feld}",
                akteur_id=zeile["user_id"],
                details={
                    "Feld": feld,
                    "Alt": _wert(zeile["alt_wert"], zeile["feld"]),
                    "Neu": _wert(zeile["neu_wert"], zeile["feld"]),
                    "Grund": kuerzen(zeile["grund"]),
                },
                **gemein,
            )
        )
    if zeile["entschieden_am"] is not None and start <= als_utc(zeile["entschieden_am"]) <= ende:
        status = STATUS_TEXT.get(zeile["status"], zeile["status"])
        details = {
            "Feld": feld,
            "Antrag": format_zeit(zeile["created_at"]),
            "Entscheidung": status,
        }
        if zeile["entscheidung_notiz"]:
            details["Notiz"] = kuerzen(zeile["entscheidung_notiz"])
        ereignisse.append(
            Ereignis(
                id=f"entscheidung:{zeile['id']}",
                typ="entscheidung",
                zeitpunkt=zeile["entschieden_am"],
                titel=f"Korrekturantrag {status}: {feld}",
                akteur_id=zeile["entschieden_von"],
                details=details,
                **gemein,
            )
        )
    return ereignisse


def _wert(snapshot: object, feld: str) -> str:
    wert = snapshot.get(feld) if isinstance(snapshot, dict) else snapshot
    if isinstance(wert, str):
        try:
            return format_zeit(datetime.fromisoformat(wert))
        except ValueError:
            return kuerzen(wert, 80)
    return "–" if wert is None else kuerzen(wert, 80)
