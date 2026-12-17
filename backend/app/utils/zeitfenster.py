"""
Inklusive Kalendertag-Fenster in Ortszeit (Europe/Berlin).

Ein Datum, das direkt gegen eine Timestamp-Spalte gefiltert wird, bedeutet
00:00 dieses Tages - damit fiel der ganze letzte Tag aus dem Zeitraum.
Diese Helfer uebersetzen Kalendertage in ein inklusives UTC-Fenster.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy import Date, ColumnElement, func

from app.utils.schichtpaarung import LOKALE_ZEITZONE


def lokale_mitternacht(tag: date) -> datetime:
    """Lokale Mitternacht des Tags als UTC-Zeitstempel (Query-Fenster)."""
    return datetime(
        tag.year, tag.month, tag.day, tzinfo=LOKALE_ZEITZONE
    ).astimezone(timezone.utc)


def tageszeitraum(
    von: Optional[date], bis: Optional[date]
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Inklusives UTC-Zeitfenster fuer inklusive Kalendertage in Ortszeit."""
    start = lokale_mitternacht(von) if von else None
    ende = (
        lokale_mitternacht(bis + timedelta(days=1)) - timedelta(microseconds=1)
        if bis
        else None
    )
    return start, ende


# Ausserhalb dieses Bereichs scheitert die Fensterrechnung (Jahr 0, nach dem
# letzten Datum) - und keine Zeitwirtschaft hat Daten von vor 1900.
_FRUEHESTENS = date(1900, 1, 1)
_SPAETESTENS = date(9999, 12, 30)


def pruefe_zeitraum(von: date, bis: date, max_tage: int = 366) -> None:
    """Wirft ValueError, wenn Von nach Bis liegt oder der Zeitraum zu lang ist."""
    if von > bis:
        raise ValueError("Das Von-Datum liegt nach dem Bis-Datum.")
    if (bis - von).days + 1 > max_tage:
        raise ValueError(f"Der Zeitraum darf höchstens {max_tage} Tage umfassen.")
    if von < _FRUEHESTENS or bis > _SPAETESTENS:
        raise ValueError(
            f"Das Datum liegt außerhalb des unterstützten Bereichs "
            f"({_FRUEHESTENS:%d.%m.%Y} bis {_SPAETESTENS:%d.%m.%Y})."
        )


def berlin(spalte: ColumnElement) -> ColumnElement:
    """Zeitstempel in Ortszeit (Europe/Berlin), in SQL gerechnet."""
    return func.timezone(LOKALE_ZEITZONE.key, spalte)


def lokaler_tag(spalte: ColumnElement) -> ColumnElement:
    """Kalendertag (Europe/Berlin) einer Zeitzonen-Spalte, in SQL gerechnet."""
    return berlin(spalte).cast(Date)


def ist_reiner_tag(ts: datetime) -> bool:
    """True, wenn der Zeitstensatz auf genau Mitternacht steht (also ein
    reines Datum war - Pydantic parst '2026-01-31' zu datetime(2026,1,31))."""
    return (ts.hour, ts.minute, ts.second, ts.microsecond) == (0, 0, 0, 0)


def kalendertag_filter(
    von: Optional[datetime], bis: Optional[datetime]
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Wandelt Datums-Filter in ein inklusives Ortszeit-Fenster.

    Ein reines Datum (Mitternacht) wird als ganzer Kalendertag gelesen:
    'von' = lokale Mitternacht, 'bis' = Ende des lokalen Tages. Ein Filter
    mit Uhrzeit bleibt ein exakter Zeitstempel.

    Ohne diese Umrechnung fehlte bei 'bis=2026-01-31' der komplette letzte
    Tag - ein als Datum gereichter Filter ist 00:00, nicht Tagesende.
    """
    start = lokale_mitternacht(von.date()) if von is not None and ist_reiner_tag(von) else von
    if bis is not None and ist_reiner_tag(bis):
        ende = lokale_mitternacht(bis.date() + timedelta(days=1)) - timedelta(
            microseconds=1
        )
    else:
        ende = bis
    return start, ende
