"""Time-valid hourly rates of a resource (MS 9)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.planung_saetze import satz_zum_zeitpunkt, ueberlappt_satz


def satz(von, bis, euro="85.00"):
    return SimpleNamespace(gueltig_von=von, gueltig_bis=bis, satz_eur=Decimal(euro))


@pytest.mark.parametrize("stichtag,erwartet", [
    (date(2026, 1, 1), Decimal("80.00")),
    (date(2026, 5, 31), Decimal("80.00")),
    (date(2026, 6, 1), Decimal("90.00")),
    (date(2027, 3, 1), Decimal("90.00")),
    (date(2025, 12, 31), None),
])
def test_satz_gilt_am_stichtag(stichtag, erwartet):
    saetze = [satz(date(2026, 1, 1), date(2026, 5, 31), "80.00"), satz(date(2026, 6, 1), None, "90.00")]
    assert satz_zum_zeitpunkt(saetze, stichtag) == erwartet


def test_luecke_ohne_satz():
    saetze = [satz(date(2026, 1, 1), date(2026, 3, 31)), satz(date(2026, 6, 1), None)]
    assert satz_zum_zeitpunkt(saetze, date(2026, 4, 15)) is None
    assert satz_zum_zeitpunkt([], date(2026, 4, 15)) is None


def test_bei_altdaten_gilt_der_juengste_satz():
    saetze = [satz(date(2026, 1, 1), None, "70.00"), satz(date(2026, 6, 1), None, "90.00")]
    assert satz_zum_zeitpunkt(saetze, date(2026, 7, 1)) == Decimal("90.00")


@pytest.mark.parametrize("von,bis,ueberlappt", [
    (date(2026, 5, 15), date(2026, 5, 20), True),   # inside
    (date(2026, 5, 15), date(2026, 6, 15), True),   # across the end
    (date(2025, 12, 1), None, True),                # open-ended over everything
    (date(2026, 5, 31), date(2026, 7, 1), True),    # touches the last valid day
    (date(2026, 6, 1), date(2026, 6, 30), True),    # overlaps the second rate
    (date(2026, 4, 1), date(2026, 5, 30), True),    # overlaps the first rate
    (date(2026, 7, 1), date(2026, 7, 31), True),    # second rate is open-ended
    (date(2027, 1, 1), date(2027, 1, 31), True),
])
def test_ueberlappt_vorhandene_saetze(von, bis, ueberlappt):
    saetze = [satz(date(2026, 1, 1), date(2026, 5, 31)), satz(date(2026, 6, 1), None)]
    assert ueberlappt_satz(saetze, von, bis) is ueberlappt


def test_angrenzend_ohne_ueberlappung_ist_erlaubt():
    saetze = [satz(date(2026, 1, 1), date(2026, 5, 31))]
    assert not ueberlappt_satz(saetze, date(2026, 6, 1), date(2026, 12, 31))
    assert not ueberlappt_satz(saetze, date(2025, 1, 1), date(2025, 12, 31))
    assert not ueberlappt_satz([], date(2026, 1, 1), None)
