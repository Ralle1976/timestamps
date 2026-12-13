"""Reine Zeit-Auswertung: Zuschlagsfenster, Pausenabzug, DST.

Die Tests laufen ohne DB und ohne Uhr. Nachtfenster-Grenzfaelle sind
zusaeztlich in test_arbzg_nachtfenster.py abgedeckt (dieselbe Funktion).
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app.services import zeit_auswertung as za

BERLIN = ZoneInfo("Europe/Berlin")


def _dt(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=BERLIN)


def test_sonntag_zaehlt_nur_den_sonntagsanteil():
    # Samstag 22:00 bis Sonntag 02:00 = 2h Sonntag
    start = _dt(2026, 11, 28, 22)
    ende = _dt(2026, 11, 29, 2)

    assert za.sonntag_anteil_sek(start, ende) == 2 * 3600


def test_feiertag_zaehlt_nur_den_feiertagsanteil():
    start = _dt(2026, 12, 24, 22)
    ende = _dt(2026, 12, 25, 4)
    feiertage = {date(2026, 12, 25)}

    assert za.feiertag_anteil_sek(start, ende, feiertage) == 4 * 3600
    assert za.feiertag_anteil_sek(start, ende, set()) == 0


def test_pause_im_nachtfenster_wird_abgezogen():
    """20:00-04:00 = 5h Nacht; Pause 23:30-00:00 liegt im Fenster."""
    schichten = [(_dt(2026, 11, 24, 20), _dt(2026, 11, 25, 4))]
    pausen = [(_dt(2026, 11, 24, 23, 30), _dt(2026, 11, 25, 0, 0))]

    assert za.nacht_netto_sek(schichten, []) == 5 * 3600
    assert za.nacht_netto_sek(schichten, pausen) == int(4.5 * 3600)


def test_pause_ausserhalb_des_zuschlagsfensters_aendert_nichts():
    schichten = [(_dt(2026, 11, 24, 18), _dt(2026, 11, 25, 2))]
    pausen = [(_dt(2026, 11, 24, 18, 30), _dt(2026, 11, 24, 19, 0))]

    # Nachtfenster ist 23:00-02:00 = 3h, die Pause um 18:30 liegt davor
    assert za.nacht_netto_sek(schichten, pausen) == 3 * 3600


def test_sonntag_netto_zieht_eine_pause_am_sonntag_ab():
    schichten = [(_dt(2026, 11, 29, 8), _dt(2026, 11, 29, 14))]
    pausen = [(_dt(2026, 11, 29, 11), _dt(2026, 11, 29, 11, 30))]

    assert za.sonntag_netto_sek(schichten, pausen) == int(5.5 * 3600)


def test_naive_zeitstempel_werden_als_utc_behandelt():
    start = datetime(2026, 11, 24, 22)  # 23:00 Berlin (Winter)
    ende = datetime(2026, 11, 25, 1)    # 02:00 Berlin

    assert za.nacht_anteil_sek(start, ende) == 3 * 3600


def test_schichten_einer_zeile_liest_weitere_schichten():
    from types import SimpleNamespace

    zeile = SimpleNamespace(
        schicht_start=_dt(2026, 11, 24, 8),
        schicht_ende=_dt(2026, 11, 24, 12),
        weitere_schichten=[
            {"start": "2026-11-24T13:00:00+01:00", "ende": "2026-11-24T17:00:00+01:00"},
            {"start": "2026-11-24T18:00:00+01:00", "ende": None},
        ],
    )

    schichten = za.schichten_einer_zeile(zeile)

    assert len(schichten) == 2
    assert schichten[0] == (_dt(2026, 11, 24, 8), _dt(2026, 11, 24, 12))
    assert schichten[1] == (_dt(2026, 11, 24, 13), _dt(2026, 11, 24, 17))


def test_leere_oder_ungueltige_fenster_ergeben_null():
    start = _dt(2026, 11, 24, 12)
    assert za.nacht_anteil_sek(start, start) == 0
    assert za.nacht_anteil_sek(start, _dt(2026, 11, 24, 11)) == 0


@pytest.mark.parametrize("sekunden,erwartet", [(0, "0.00"), (5400, "1.50"), (3599, "1.00")])
def test_sekunden_zu_stunden_rundet_kaufmaennisch(sekunden, erwartet):
    assert str(za.sekunden_zu_stunden(sekunden)) == erwartet
