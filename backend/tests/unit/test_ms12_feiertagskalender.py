"""
Unit-Tests MS 12: Pure Feiertagskalender-Engine (DACH).

Deckt ab: alle 18 Regionen, bewegliche Feiertage via Ostern (Meeus/
Jones/Butcher), regionale Zusatz-Feiertage, halbe Feiertage (nur DE),
Buß- und Bettag-Regel (Sachsen) und die Arbeitstage-Berechnung
(Voll-/Halbfeiertag + Betriebsferien-Abzug).
"""
from datetime import date
from decimal import Decimal

import pytest

from app.services.feiertagskalender import (
    arbeitstage_fuer_zeitraum,
    feiertage_fuer_jahr,
    region_gueltig,
    regionen,
)


# =============================================================================
# Regionen
# =============================================================================


def test_regionen_18_regionen():
    regionen_map = regionen()
    assert len(regionen_map) == 18
    for code in ("de-bw", "de-by", "de-be", "de-bb", "de-hb", "de-hh", "de-he",
                 "de-mv", "de-ni", "de-nw", "de-rp", "de-sl", "de-sn", "de-st",
                 "de-sh", "de-th", "at", "ch"):
        assert region_gueltig(code)


def test_unbekannte_region_error():
    with pytest.raises(ValueError, match="Unbekannte Region"):
        feiertage_fuer_jahr("de-xx", 2026)


# =============================================================================
# Feiertage je Region
# =============================================================================


def test_de_by_2026():
    """Bayern 2026: Oster-Offsets (E=05.04.2026), Drei Könige,
    Allerheiligen, Fronleichnam, halbe Feiertage."""
    nach_datum = {f.datum: f for f in feiertage_fuer_jahr("de-by", 2026)}
    assert nach_datum[date(2026, 4, 3)].bezeichnung == "Karfreitag"
    assert date(2026, 4, 6) in nach_datum  # Ostermontag (E+1)
    assert date(2026, 5, 14) in nach_datum  # Himmelfahrt (E+39)
    assert date(2026, 5, 25) in nach_datum  # Pfingstmontag (E+50)
    assert date(2026, 1, 6) in nach_datum  # Drei Könige (BY)
    assert date(2026, 11, 1) in nach_datum  # Allerheiligen (BY)
    assert date(2026, 6, 4) in nach_datum  # Fronleichnam (E+60, BY)
    assert nach_datum[date(2026, 12, 24)].halber_tag is True
    assert nach_datum[date(2026, 12, 31)].halber_tag is True


def test_de_sn_buss_und_bettag():
    """Sachsen: Buß- und Bettag = letzter Mittwoch vor dem 23.11."""
    nach_datum = {f.datum: f for f in feiertage_fuer_jahr("de-sn", 2026)}
    buss = [f for f in nach_datum.values() if f.bezeichnung == "Buß- und Bettag"]
    assert len(buss) == 1
    # 23.11.2026 ist ein Montag; letzter Mittwoch davor = 18.11.2026
    assert buss[0].datum == date(2026, 11, 18)
    assert buss[0].datum.weekday() == 2


def test_de_be_frauentag_und_kein_drei_koenige():
    nach_datum = {f.datum: f for f in feiertage_fuer_jahr("de-be", 2026)}
    assert date(2026, 3, 8) in nach_datum  # Frauentag (BE)
    assert date(2026, 1, 6) not in nach_datum  # Drei Könige NICHT in BE


def test_at_2026():
    nach_datum = {f.datum: f for f in feiertage_fuer_jahr("at", 2026)}
    assert len(nach_datum) == 13
    assert date(2026, 10, 26) in nach_datum  # Nationalfeiertag
    assert date(2026, 12, 8) in nach_datum  # Mariä Empfängnis
    assert not any(f.halber_tag for f in nach_datum.values())


def test_ch_2026():
    nach_datum = {f.datum: f for f in feiertage_fuer_jahr("ch", 2026)}
    assert len(nach_datum) == 8
    assert date(2026, 8, 1) in nach_datum  # Nationalfeiertag CH


def test_halbe_feiertage_nur_de():
    for region in ("at", "ch"):
        jahr = feiertage_fuer_jahr(region, 2026)
        assert not any(f.halber_tag for f in jahr)
    for region in ("de-bw", "de-ni", "de-sn"):
        jahr = feiertage_fuer_jahr(region, 2026)
        heilig = [f for f in jahr if f.datum == date(2026, 12, 24)]
        assert len(heilig) == 1 and heilig[0].halber_tag is True


# =============================================================================
# Arbeitstage-Berechnung
# =============================================================================


def test_arbeitstage_wochenende_und_feiertag():
    feiertage = feiertage_fuer_jahr("de-by", 2026)
    # Mo 21.12. bis Do 24.12.2026: Mo/Di/Mi = 3 volle Tage + halber 24.12.
    wert = arbeitstage_fuer_zeitraum(
        date(2026, 12, 21), date(2026, 12, 24),
        frozenset({0, 1, 2, 3, 4}), feiertage,
    )
    assert wert == Decimal("3.5")


def test_arbeitstage_betriebsferien_streichen():
    feiertage = feiertage_fuer_jahr("de-by", 2026)
    wert = arbeitstage_fuer_zeitraum(
        date(2026, 12, 21), date(2026, 12, 24),
        frozenset({0, 1, 2, 3, 4}), feiertage,
        betriebsferien=[(date(2026, 12, 21), date(2026, 12, 22))],
    )
    # Mi 23.12. + halber Do 24.12. = 1.5
    assert wert == Decimal("1.5")


def test_arbeitstage_alle_tage_ohne_soll():
    wert = arbeitstage_fuer_zeitraum(
        date(2026, 1, 5), date(2026, 1, 11), None, None
    )
    assert wert == Decimal("7")


def test_regionen_labels_komplett():
    labels = regionen()
    assert labels["de-by"] == "Bayern"
    assert labels["at"] == "Österreich"
