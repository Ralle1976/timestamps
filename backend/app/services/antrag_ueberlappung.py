"""Own absences must not occupy the same day twice (GitHub #217).

Creation, approval and the counter-proposal routes share one lookup and one
set of rules; the approval context reports the same hits beforehand. Gleitzeit
is no absence day (as in the team collision check). Sick notes are displays
(§ 5 EFZG) and occupy no day either way: they block nothing and are never
blocked, because nothing can correct or withdraw one — a wrongly dated note
must not lock days for good.
"""
from datetime import date
from typing import List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.schemas import AntragStatus, AntragTyp
from app.services.abwesenheits_klassifikation import klassifiziere_fehlzeit

ANZEIGE_TYPEN = (AntragTyp.KRANK.value, AntragTyp.KRANK_OHNE_LFZ.value)
KEIN_ABWESENHEITSTAG = AntragTyp.GLEITZEIT.value
# Booked for good: approving on top of them books the day a second time.
GEBUCHT_STATUSEN = (AntragStatus.GENEHMIGT.value,)
SPERRTEXT = "Eine Genehmigung ist nicht möglich."

_BEZUG = {
    AntragStatus.GENEHMIGT.value: "bereits genehmigter Abwesenheit",
    AntragStatus.OFFEN.value: "eigenem offenen Antrag",
    AntragStatus.GEGENVORSCHLAG.value: "eigenem Antrag im Gegenvorschlag",
}
# Requests that still occupy the days or could do so again; in this order a hit
# sets the hint when several of them overlap. The lookup takes its statuses from
# here, so every hit has its hint.
_ANLAGE_HINWEIS = {
    AntragStatus.GENEHMIGT.value: "Ein Tag kann nicht doppelt abwesend sein, anderen Zeitraum wählen.",
    AntragStatus.GEGENVORSCHLAG.value: "Zuerst über den Gegenvorschlag entscheiden.",
    AntragStatus.OFFEN.value: "Offenen Antrag zuerst zurückziehen oder anderen Zeitraum wählen.",
}
BELEGEND_STATUSEN = tuple(_ANLAGE_HINWEIS)


def ist_abwesenheitstag(typ: str) -> bool:
    return typ != KEIN_ABWESENHEITSTAG


async def eigene_abwesenheiten_im_zeitraum(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    von_datum: date,
    bis_datum: date,
    *,
    ausgeschlossen_id: Optional[uuid.UUID] = None,
) -> List[Antrag]:
    """Own requests that occupy the period; `ausgeschlossen_id` leaves one request out (itself)."""
    bedingungen = [
        Antrag.tenant_id == tenant_id,
        Antrag.user_id == user_id,
        Antrag.status.in_(BELEGEND_STATUSEN),
        Antrag.typ != KEIN_ABWESENHEITSTAG,
        Antrag.von_datum <= bis_datum,
        Antrag.bis_datum >= von_datum,
    ]
    if ausgeschlossen_id is not None:
        bedingungen.append(Antrag.id != ausgeschlossen_id)
    result = await db.execute(select(Antrag).where(*bedingungen).order_by(Antrag.von_datum))
    return list(result.scalars().all())


def blockt_anlage(typ: str, treffer: List[Antrag]) -> bool:
    """Any own request on the day blocks a new one; sick notes must stay possible during leave."""
    return ist_abwesenheitstag(typ) and typ not in ANZEIGE_TYPEN and bool(treffer)


def blockt_genehmigung(typ: str, treffer: List[Antrag]) -> bool:
    """Only booked days double-book; a pending request can still be withdrawn or rejected."""
    return ist_abwesenheitstag(typ) and any(t.status in GEBUCHT_STATUSEN for t in treffer)


def _saetze(subjekt: str, treffer: List[Antrag]) -> List[str]:
    return [
        f"{subjekt} überschneidet sich mit {_BEZUG.get(t.status, 'eigener Abwesenheit')}: "
        f"{klassifiziere_fehlzeit(t.typ).label}, {t.von_datum:%d.%m.%Y} – {t.bis_datum:%d.%m.%Y}."
        for t in treffer
    ]


def ueberlappung_warnungen(typ: str, treffer: List[Antrag]) -> List[str]:
    """One line per hit for the approval context; the ones blocking an approval say so."""
    if not ist_abwesenheitstag(typ):
        return []
    return [
        satz + (" " + SPERRTEXT if t.status in GEBUCHT_STATUSEN else "")
        for satz, t in zip(_saetze("Antrag", treffer), treffer)
    ]


async def assert_anlage_ohne_ueberlappung(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    typ: str,
    von_datum: date,
    bis_datum: date,
) -> None:
    """Refuses a new request whose days the person already has a request for (409)."""
    treffer = await eigene_abwesenheiten_im_zeitraum(db, tenant_id, user_id, von_datum, bis_datum)
    if blockt_anlage(typ, treffer):
        hinweis = next(_ANLAGE_HINWEIS[s] for s in _ANLAGE_HINWEIS if any(t.status == s for t in treffer))
        raise HTTPException(status.HTTP_409_CONFLICT, detail=" ".join([*_saetze("Zeitraum", treffer), hinweis]))


async def assert_genehmigung_ohne_doppelung(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    antrag: Antrag,
    *,
    von_datum: Optional[date] = None,
    bis_datum: Optional[date] = None,
    typ: Optional[str] = None,
    subjekt: str = "Antrag",
    hinweis: str = SPERRTEXT,
) -> None:
    """Refuses days the person is booked absent for; the optional period is a counter-proposal."""
    treffer = await eigene_abwesenheiten_im_zeitraum(
        db,
        tenant_id,
        antrag.user_id,
        von_datum or antrag.von_datum,
        bis_datum or antrag.bis_datum,
        ausgeschlossen_id=antrag.id,
    )
    if blockt_genehmigung(typ or antrag.typ, treffer):
        gebucht = [t for t in treffer if t.status in GEBUCHT_STATUSEN]
        raise HTTPException(status.HTTP_409_CONFLICT, detail=" ".join([*_saetze(subjekt, gebucht), hinweis]))
