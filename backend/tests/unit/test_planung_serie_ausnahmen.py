"""Serien und Ausnahme-Flags: Default-Skip vs. Override (MS 9)."""
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from app.schemas.planung_serie import SerieIn
from app.services.planung_arbeitstage import HINDERNIS_SAMSTAG, HINDERNIS_SONNTAG
from app.utils.schichtpaarung import LOKALE_ZEITZONE

MONTAG = datetime(2026, 3, 2, 7, 0, tzinfo=LOKALE_ZEITZONE)  # Monday
SONNTAG = date(2026, 3, 8)
SAMSTAG = date(2026, 3, 7)
FEIERTAG = date(2026, 3, 3)


def serie(regel, bis, **kwargs):
    from app.services.planung_serie import termine_der_serie

    return termine_der_serie(
        regel,
        MONTAG,
        60,
        bis=bis,
        feiertags_regel=kwargs.pop("feiertags_regel", "auslassen"),
        feiertage=kwargs.pop("feiertage", {}),
        **kwargs,
    )


def test_woechentlich_am_sonntag_wird_uebersprungen():
    result = serie("FREQ=WEEKLY;BYDAY=SU", date(2026, 3, 22))
    assert alle_ausgelassen(result)
    assert {t.hindernis for t in result} == {HINDERNIS_SONNTAG}


def test_sonntag_mit_include_sundays_wird_angelegt():
    result = serie("FREQ=WEEKLY;BYDAY=SU", date(2026, 3, 22), include_sundays=True)
    assert [t.start.date() for t in result if t.wird_angelegt] == [
        date(2026, 3, 8), date(2026, 3, 15), date(2026, 3, 22),
    ]


def test_taeglich_ueberspringt_samstag_und_sonntag():
    result = serie("FREQ=DAILY", date(2026, 3, 9))
    assert [t.start.date() for t in result if t.wird_angelegt] == [
        date(2026, 3, 2), date(2026, 3, 3), date(2026, 3, 4),
        date(2026, 3, 5), date(2026, 3, 6), date(2026, 3, 9),
    ]
    assert {t.hindernis for t in result if not t.wird_angelegt} == {
        HINDERNIS_SAMSTAG, HINDERNIS_SONNTAG,
    }


def test_taeglich_mit_include_saturdays_plant_samstag():
    result = serie("FREQ=DAILY", date(2026, 3, 9), include_saturdays=True)
    angelegt_tage = [t.start.date() for t in result if t.wird_angelegt]
    assert SAMSTAG in angelegt_tage
    assert SONNTAG not in angelegt_tage


def test_feiertag_wird_uebersprungen():
    result = serie("FREQ=DAILY", date(2026, 3, 4), feiertage={FEIERTAG: "Fastnacht"})
    assert [t.start.date() for t in result if t.wird_angelegt] == [
        date(2026, 3, 2), date(2026, 3, 4),
    ]
    skip = [t for t in result if not t.wird_angelegt][0]
    assert skip.hindernis == "feiertag"


def test_feiertag_verschieben_auf_den_naechsten_arbeitstag():
    # a weekly series leaves the Tuesday free; a daily one is fully occupied
    result = serie(
        "FREQ=WEEKLY;BYDAY=MO", date(2026, 3, 16),
        feiertags_regel="verschieben", feiertage={date(2026, 3, 2): "F"},
    )
    verschoben = [t for t in result if t.verschoben]
    assert len(verschoben) == 1
    assert verschoben[0].serie_start.date() == date(2026, 3, 2)
    assert verschoben[0].start.date() == date(2026, 3, 3)


def test_feiertag_mit_include_holidays_wird_angelegt():
    result = serie(
        "FREQ=DAILY", date(2026, 3, 3),
        feiertage={FEIERTAG: "F"}, include_holidays=True,
    )
    assert [(t.start.date(), t.feiertag) for t in result] == [
        (date(2026, 3, 2), False), (FEIERTAG, True),
    ]


def test_wochenende_und_feiertag_zusammen():
    # Tue is a holiday, weekend skipped: only Mon and Wed remain
    result = serie(
        "FREQ=DAILY", date(2026, 3, 8),
        feiertage={FEIERTAG: "F"},
    )
    assert [t.start.date() for t in result if t.wird_angelegt] == [
        date(2026, 3, 2), date(2026, 3, 4), date(2026, 3, 5), date(2026, 3, 6),
    ]


def test_skip_sundays_alias_setzt_include_sundays():
    modell = SerieIn(
        titel="S", rrule="FREQ=DAILY", start=MONTAG, dauer_minuten=60,
        skip_sundays=False,
    )
    assert modell.include_sundays is True


def test_skip_holidays_alias_setzt_include_holidays():
    modell = SerieIn(
        titel="S", rrule="FREQ=DAILY", start=MONTAG, dauer_minuten=60,
        skip_holidays=False,
    )
    assert modell.include_holidays is True


def test_feiertags_strategie_include_setzt_regel_und_flag():
    modell = SerieIn(
        titel="S", rrule="FREQ=DAILY", start=MONTAG, dauer_minuten=60,
        feiertags_strategie="include",
    )
    assert modell.feiertags_regel.value == "ignorieren"
    assert modell.include_holidays is True


def test_widerspruechliche_flags_werden_abgelehnt():
    with pytest.raises(ValidationError):
        SerieIn(
            titel="S", rrule="FREQ=DAILY", start=MONTAG, dauer_minuten=60,
            include_sundays=True, skip_sundays=True,
        )


def alle_ausgelassen(termine):
    return all(not termin.wird_angelegt for termin in termine)
