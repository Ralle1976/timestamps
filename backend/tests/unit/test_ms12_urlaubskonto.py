"""
Unit-Tests MS 12: Urlaubskonto-Engine (pure Teile).

Deckt ab: anteiliger Anspruch (§3 BUrlG: 1/12 je voller
Beschäftigungsmonat, kaufmännische Rundung), Standard-Verfallsdatum
(§7 BUrlG: 31.03.) und Arbeitstage-Zuschnitt über den tenant-Kontext.
DB-abhängige Pfade (konto_stand, verbrauchte_tage, Kollisionen) laufen
in den Router-/Integrations-Tests.
"""
from datetime import date
from decimal import Decimal

from app.services.urlaubskonto_service import (
    anteiliger_anspruch,
    arbeitstage_im_zeitraum,
    standard_verfallen_am,
)


def test_ganzjahres_anspruch_ohne_datums_bedingungen():
    assert anteiliger_anspruch(Decimal(30), 2026) == Decimal("30.0")


def test_eintritt_1_juli_halber_anspruch():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 7, 1)) == Decimal("15.0")


def test_austritt_30_juni_halber_anspruch():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 1, 1), date(2026, 6, 30)) == Decimal("15.0")


def test_eintritt_mitten_im_monat_rest_monate():
    # 15.07.-Eintritt: Juli zählt nicht, Aug-Dez = 5 Monate -> 30 * 5/12 = 12.5
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 7, 15)) == Decimal("12.5")


def test_nur_voll_monate_zaehlen():
    # 01.04.-20.05.: nur April ist ein voller Monat -> 24 * 1/12 = 2.0
    assert anteiliger_anspruch(Decimal(24), 2026, date(2026, 4, 1), date(2026, 5, 20)) == Decimal("2.0")


def test_eintritt_vor_dem_jahr_zaehlt_voll():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2025, 3, 1)) == Decimal("30.0")


def test_invertiertes_fenster_gibt_null():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 3, 1), date(2025, 1, 1)) == Decimal("0.0")


def test_rundung_kaufmaennisch_halb_auf():
    # 21 Tage * 3/12 = 5.25 -> kaufmännisch 5.3
    assert anteiliger_anspruch(Decimal(21), 2026, date(2026, 4, 1), date(2026, 6, 30)) == Decimal("5.3")


def test_standard_verfallen_am_31_märz_folgejahr():
    assert standard_verfallen_am(2026) == date(2027, 3, 31)


def test_arbeitstage_im_zeitraum_mit_kontext():
    from app.services.feiertagskalender import feiertage_fuer_jahr
    kontext = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": feiertage_fuer_jahr("de-by", 2026),
        "betriebsferien": [],
    }
    assert arbeitstage_im_zeitraum(
        date(2026, 12, 21), date(2026, 12, 24), kontext
    ) == Decimal("3.5")