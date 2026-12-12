"""
TimeStamps Backend - Projekt-Stundenzettel Regeln (MS 13)

Pure logic of the weekly sheet: sums, input checks, the conflict with
existing stamps and the audit image of the matrix. No database, no FastAPI -
the service decides the state machine, these functions only compute and check.
"""
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from uuid import UUID

from app.repositories.stundenzettel_repo import PositionEingabe
from app.utils.schichtpaarung import lokales_datum

TAGE_PRO_WOCHE = 7
MAX_TAGESSTUNDEN = Decimal("16")
MAX_ZELLSTUNDEN = Decimal("1000")
MIN_GRUND_LAENGE = 3

_TAG_NAMEN = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


class StundenzettelFehler(Exception):
    """Domain error of the sheet; the router maps it to its HTTP status."""

    def __init__(self, status_code: int, message: str, **zusatz: Any):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.zusatz = zusatz


def stunden_text(wert: Decimal) -> str:
    """JSON image of hours: always two decimal places ("7.50")."""
    return str(Decimal(str(wert)).quantize(Decimal("0.01")))


def tages_summen(positionen: Sequence[Any]) -> List[Decimal]:
    """Seven sums, index = weekday (0 = Monday)."""
    summen = [Decimal("0")] * TAGE_PRO_WOCHE
    for position in positionen:
        summen[position.wochentag] += Decimal(str(position.stunden))
    return summen


def auftrag_summen(positionen: Sequence[Any]) -> Dict[UUID, Decimal]:
    summen: Dict[UUID, Decimal] = {}
    for position in positionen:
        bisher = summen.get(position.auftrag_id, Decimal("0"))
        summen[position.auftrag_id] = bisher + Decimal(str(position.stunden))
    return summen


def gesamt_stunden(positionen: Sequence[Any]) -> Decimal:
    return sum(tages_summen(positionen), Decimal("0"))


def pruefe_kw_start(kw_start: date, heute: date) -> None:
    """422 when the week does not start on a Monday or lies entirely in the future."""
    if kw_start.weekday() != 0:
        raise StundenzettelFehler(422, "Die Woche muss mit einem Montag beginnen.")
    if kw_start > heute:
        raise StundenzettelFehler(422, "Diese Woche liegt vollständig in der Zukunft.")


def pruefe_positionen(
    positionen: Sequence[PositionEingabe], auftrag_ids: Set[UUID]
) -> None:
    """422 for an order outside the tenant, a cell given twice, negative,
    too large or too precise hours."""
    zellen: Set[Tuple[UUID, int]] = set()
    for position in positionen:
        if position.auftrag_id not in auftrag_ids:
            raise StundenzettelFehler(422, "Ein Auftrag gehört nicht zu Ihrem Mandanten.")
        zelle = (position.auftrag_id, position.wochentag)
        if zelle in zellen:
            raise StundenzettelFehler(
                422, f"Ein Auftrag ist am {_TAG_NAMEN[position.wochentag]} doppelt belegt."
            )
        zellen.add(zelle)
        stunden = Decimal(str(position.stunden))
        if stunden < 0:
            raise StundenzettelFehler(422, "Stunden dürfen nicht negativ sein.")
        if stunden >= MAX_ZELLSTUNDEN:
            raise StundenzettelFehler(422, "Es sind höchstens 999,99 Stunden pro Tag möglich.")
        if -stunden.as_tuple().exponent > 2:
            raise StundenzettelFehler(
                422, "Stunden dürfen höchstens zwei Nachkommastellen haben."
            )


def pruefe_grund(grund: str) -> str:
    """422 for a reason shorter than MIN_GRUND_LAENGE characters."""
    text = (grund or "").strip()
    if len(text) < MIN_GRUND_LAENGE:
        raise StundenzettelFehler(
            422, f"Der Grund muss mindestens {MIN_GRUND_LAENGE} Zeichen haben."
        )
    return text


def tages_ueberschreitung(kw_start: date, positionen: Sequence[Any]) -> Optional[date]:
    """First day of the sheet with more than MAX_TAGESSTUNDEN hours."""
    for wochentag, summe in enumerate(tages_summen(positionen)):
        if summe > MAX_TAGESSTUNDEN:
            return kw_start + timedelta(days=wochentag)
    return None


def stempel_konflikt_tage(
    kw_start: date, positionen: Sequence[Any], stempel: Sequence[Any]
) -> List[date]:
    """Days with hours on the sheet that already carry stamps (local date)."""
    belegt = {
        kw_start + timedelta(days=wochentag)
        for wochentag, summe in enumerate(tages_summen(positionen))
        if summe > 0
    }
    return sorted({lokales_datum(eintrag.timestamp) for eintrag in stempel} & belegt)


def matrixbild(kw_start: date, positionen: Sequence[Any]) -> Dict[str, Any]:
    """Audit image of the sheet content: the complete matrix, day by day."""
    geordnet = sorted(positionen, key=lambda p: (p.wochentag, str(p.auftrag_id)))
    return {
        "kw_start": kw_start.isoformat(),
        "gesamt_stunden": stunden_text(gesamt_stunden(positionen)),
        "positionen": [
            {
                "auftrag_id": str(position.auftrag_id),
                "wochentag": position.wochentag,
                "stunden": stunden_text(position.stunden),
                "notiz": position.notiz,
            }
            for position in geordnet
        ],
    }
