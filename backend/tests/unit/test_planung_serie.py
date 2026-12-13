"""RRULE series of the planning board (MS 9)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.services.planung_serie import DECKEL, SerienRegelUngueltig, parse_regel, regel_text, termine_der_serie
from app.utils.schichtpaarung import LOKALE_ZEITZONE

# Monday 02.03.2026 07:00 local
MONTAG = datetime(2026, 3, 2, 7, 0, tzinfo=LOKALE_ZEITZONE)
KEINE_FEIERTAGE = {}


def termine(regel, start, bis, **optionen):
    return termine_der_serie(
        regel, start, 240, bis=bis, feiertags_regel=optionen.pop("feiertags_regel", "auslassen"),
        feiertage=optionen.pop("feiertage", KEINE_FEIERTAGE), **optionen,
    )


def uhrzeit(stempel):
    return stempel.astimezone(LOKALE_ZEITZONE).strftime("%d.%m. %H:%M")


def angelegt(result):
    return [uhrzeit(t.start) for t in result if t.wird_angelegt]


def test_woechentlich_an_zwei_tagen():
    result = termine("FREQ=WEEKLY;BYDAY=MO,TU", MONTAG, date(2026, 3, 15))
    assert angelegt(result) == ["02.03. 07:00", "03.03. 07:00", "09.03. 07:00", "10.03. 07:00"]
    assert all(t.ende - t.start == timedelta(minutes=240) for t in result)
    assert all(t.serie_start == t.start for t in result)


def test_taeglich_alle_zwei_tage():
    # RRULE mechanics only: weekends are explicitly included (default skips them)
    result = termine(
        "FREQ=DAILY;INTERVAL=2", MONTAG, date(2026, 3, 10),
        include_saturdays=True, include_sundays=True,
    )
    # 'bis' is inclusive
    assert angelegt(result) == ["02.03. 07:00", "04.03. 07:00", "06.03. 07:00", "08.03. 07:00", "10.03. 07:00"]


def test_monatlich_am_15():
    # 15.03.2026 is a Sunday; include it explicitly to test the RRULE itself
    result = termine(
        "FREQ=MONTHLY;BYMONTHDAY=15",
        datetime(2026, 3, 15, 7, 0, tzinfo=LOKALE_ZEITZONE),
        date(2026, 6, 30),
        include_sundays=True,
    )
    assert angelegt(result) == ["15.03. 07:00", "15.04. 07:00", "15.05. 07:00", "15.06. 07:00"]


def test_uhrzeit_bleibt_ueber_die_umstellung():
    # DST switch on Sunday 29.03.2026: the Monday before is CET, the Monday after CEST
    start = datetime(2026, 3, 23, 7, 0, tzinfo=LOKALE_ZEITZONE)
    result = termine("FREQ=WEEKLY;BYDAY=MO", start, date(2026, 4, 6))
    assert angelegt(result) == ["23.03. 07:00", "30.03. 07:00", "06.04. 07:00"]
    assert {t.start.utcoffset() for t in result} == {timedelta(hours=1), timedelta(hours=2)}
    assert [t.ende.astimezone(LOKALE_ZEITZONE).hour for t in result] == [11, 11, 11]


def test_start_als_utc_wird_lokal_verstanden():
    # 06:00 UTC is 07:00 local
    result = termine("FREQ=DAILY", datetime(2026, 3, 2, 6, 0, tzinfo=timezone.utc), date(2026, 3, 3))
    assert angelegt(result) == ["02.03. 07:00", "03.03. 07:00"]


def test_feiertag_auslassen():
    freiertag = date(2026, 3, 3)
    result = termine("FREQ=DAILY", MONTAG, date(2026, 3, 4), feiertage={freiertag: "Fastnacht"})
    assert [(t.serie_start.date(), t.feiertag, t.ausgelassen) for t in result] == [
        (date(2026, 3, 2), False, False), (freiertag, True, True), (date(2026, 3, 4), False, False),
    ]


def test_feiertag_verschieben():
    # Friday 06.03. is a holiday -> the occurrence moves to Monday, same time
    freitag = date(2026, 3, 6)
    start = datetime(2026, 3, 6, 7, 0, tzinfo=LOKALE_ZEITZONE)
    result = termine("FREQ=WEEKLY;BYDAY=FR", start, date(2026, 3, 20),
                     feiertags_regel="verschieben", feiertage={freitag: "Fastnacht"})
    assert [(uhrzeit(t.serie_start), uhrzeit(t.start), t.verschoben) for t in result] == [
        ("06.03. 07:00", "09.03. 07:00", True),
        ("13.03. 07:00", "13.03. 07:00", False),
        ("20.03. 07:00", "20.03. 07:00", False),
    ]


def test_verschieben_zum_arbeitstag():
    # Thursday 05.03. is a holiday -> Friday; a Friday holiday would go to Monday, not Saturday
    start = datetime(2026, 3, 5, 7, 0, tzinfo=LOKALE_ZEITZONE)
    result = termine("FREQ=WEEKLY;BYDAY=TH", start, date(2026, 3, 6),
                     feiertags_regel="verschieben", feiertage={date(2026, 3, 5): "F"})
    assert [(uhrzeit(t.serie_start), uhrzeit(t.start)) for t in result] == [("05.03. 07:00", "06.03. 07:00")]


def test_taegliche_serie_verdoppelt_nicht():
    # every following day already has its own occurrence, so the holiday is simply skipped
    donnerstag = date(2026, 3, 5)
    result = termine("FREQ=DAILY", MONTAG, date(2026, 3, 9), feiertags_regel="verschieben",
                     feiertage={donnerstag: "F"}, include_saturdays=True, include_sundays=True)
    assert angelegt(result) == ["02.03. 07:00", "03.03. 07:00", "04.03. 07:00",
                                "06.03. 07:00", "07.03. 07:00", "08.03. 07:00", "09.03. 07:00"]
    uebersprungen = [t for t in result if not t.wird_angelegt]
    assert [(t.serie_start.date(), t.feiertag, t.verschoben) for t in uebersprungen] == [(donnerstag, True, False)]


def test_feiertag_ignorieren():
    freiertag = date(2026, 3, 3)
    result = termine("FREQ=DAILY", MONTAG, date(2026, 3, 3), feiertags_regel="ignorieren",
                     feiertage={freiertag: "Fastnacht"})
    assert [(t.serie_start.date(), t.feiertag, t.wird_angelegt) for t in result] == [
        (date(2026, 3, 2), False, True), (freiertag, True, True),
    ]


def test_ab_begrenzt_nach_unten():
    result = termine("FREQ=DAILY", MONTAG, date(2026, 3, 9), ab=date(2026, 3, 5))
    assert [t.serie_start.date() for t in result] == [date(2026, 3, tag) for tag in range(5, 10)]


def test_vor_dem_ersten_termin_leer():
    assert termine("FREQ=WEEKLY;BYDAY=MO", MONTAG, date(2026, 3, 1)) == []


@pytest.mark.parametrize("regel", [
    "", "WOCHENTAGS", "FREQ=YEARLY", "FREQ=HOURLY", "FREQ=MONTHLY;BYMONTHDAY=32",
    "DTSTART:20260302T070000\nRRULE:FREQ=DAILY", "FREQ=DAILY;UNTIL=20260401T000000Z",
    "RRULE:FREQ=DAILY", "FREQ=DAILY;BYDAY=XX", "FREQ=MONTHLY;BYMONTH=13",
    "FREQ=MONTHLY;BYMONTHDAY=0", "FREQ=MONTHLY;BYMONTHDAY=1,32", "FREQ=DAILY;INTERVAL=0",
])
def test_ungueltige_regeln(regel):
    with pytest.raises(SerienRegelUngueltig):
        parse_regel(regel)


def test_count_begrenzt_die_serie():
    assert len(termine("FREQ=DAILY;COUNT=2", MONTAG, date(2026, 12, 31))) == 2


def test_deckel():
    with pytest.raises(SerienRegelUngueltig, match="mehr als 366"):
        termine("FREQ=DAILY", MONTAG, date(2027, 12, 31))
    assert len(termine("FREQ=DAILY", MONTAG, date(2027, 3, 2))) == DECKEL


def test_uralter_start_wird_abgebrochen():
    with pytest.raises(SerienRegelUngueltig, match="zu weit vor"):
        termine("FREQ=DAILY", datetime(1800, 1, 1, 7, 0, tzinfo=timezone.utc), date(2026, 12, 31), ab=date(2026, 1, 1))


def test_unbekannte_feiertagsregel():
    with pytest.raises(SerienRegelUngueltig):
        termine("FREQ=DAILY", MONTAG, date(2026, 3, 3), feiertags_regel="verschieben!")


@pytest.mark.parametrize("regel,erwartet", [
    ("FREQ=DAILY", "Jeden Tag"),
    ("FREQ=DAILY;INTERVAL=3", "Alle 3 Tage"),
    ("FREQ=WEEKLY", "Jede Woche"),
    ("FREQ=WEEKLY;BYDAY=MO,TU", "Jede Woche am Mo, Di"),
    ("FREQ=WEEKLY;INTERVAL=2;BYDAY=FR", "Alle 2 Wochen am Fr"),
    ("FREQ=MONTHLY", "Jeden Monat"),
    ("FREQ=MONTHLY;BYMONTHDAY=15", "Jeden Monat am 15."),
    ("FREQ=MONTHLY;BYMONTHDAY=-1", "Jeden Monat am letzten Tag des Monats"),
    ("FREQ=MONTHLY;BYDAY=1MO", "Jeden Monat am 1. Mo"),
    ("FREQ=MONTHLY;INTERVAL=6;BYDAY=-1FR", "Alle 6 Monate am letzten Fr"),
    ("FREQ=DAILY;COUNT=10", "Jeden Tag, 10 Termine"),
])
def test_regel_text(regel, erwartet):
    assert regel_text(regel) == erwartet
