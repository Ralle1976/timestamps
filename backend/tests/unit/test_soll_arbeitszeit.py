"""
TimeStamps Backend - Soll-Arbeitszeit-Berechnung Unit Tests
Pure function tests for soll_stunden_fuer_zeitraum (no database)

Referenzdaten 2025/2026 (verifiziert gegen date.weekday()):
- 2026-03-02 = Montag, 2026-03-06 = Freitag
- 2025-12-29 = Montag, 2026-01-04 = Sonntag
"""
from datetime import date
from decimal import Decimal

import pytest

from app.services.soll_arbeitszeit_service import soll_stunden_fuer_zeitraum

MO_FR = ["mo", "di", "mi", "do", "fr"]
MO_SA = ["mo", "di", "mi", "do", "fr", "sa"]


def _rechne(
    arbeitstage=MO_FR,
    soll_wochenstunden=Decimal("40.00"),
    tages_soll=Decimal("8.00"),
    feiertage=frozenset(),
    von=date(2026, 3, 2),
    bis=date(2026, 3, 6),
) -> Decimal:
    return soll_stunden_fuer_zeitraum(
        arbeitstage=arbeitstage,
        soll_wochenstunden=soll_wochenstunden,
        tages_soll=tages_soll,
        feiertage=set(feiertage),
        von=von,
        bis=bis,
    )


class TestSollStundenFuerZeitraum:
    """Test Suite für die Soll-Arbeitszeit-Berechnung (reine Funktion)"""

    def test_normale_woche_mo_fr_40h(self):
        """Test: Mo–Fr mit 40h Wochen-Soll → 5 × 8h = 40h"""
        ergebnis = _rechne(von=date(2026, 3, 2), bis=date(2026, 3, 6))
        assert ergebnis == Decimal("40.00")

    def test_zwei_feiertage_in_der_woche(self):
        """Test: 2 Feiertage (Di, Mi) ziehen 2 Tages-Solls ab → 24h"""
        ergebnis = _rechne(
            feiertage={date(2026, 3, 3), date(2026, 3, 4)},
            von=date(2026, 3, 2),
            bis=date(2026, 3, 6),
        )
        assert ergebnis == Decimal("24.00")

    def test_zeitraum_ueber_monatsgrenze(self):
        """Test: Di 27.01. bis Di 03.02. → 6 Arbeitstage × 8h = 48h"""
        ergebnis = _rechne(von=date(2026, 1, 27), bis=date(2026, 2, 3))
        assert ergebnis == Decimal("48.00")

    def test_zeitraum_ueber_jahresgrenze_mit_feiertag(self):
        """Test: Mo 29.12.2025 bis So 04.01.2026, Neujahr (Do) feiert → 32h"""
        ergebnis = _rechne(
            feiertage={date(2026, 1, 1)},
            von=date(2025, 12, 29),
            bis=date(2026, 1, 4),
        )
        assert ergebnis == Decimal("32.00")

    def test_von_nach_bis_liefert_null(self):
        """Test: von > bis (invertierter Zeitraum) → 0.00"""
        ergebnis = _rechne(von=date(2026, 3, 6), bis=date(2026, 3, 2))
        assert ergebnis == Decimal("0.00")

    def test_leere_arbeitstage_liefert_null(self):
        """Test: keine konfigurierten Arbeitstage → 0.00"""
        ergebnis = _rechne(arbeitstage=[])
        assert ergebnis == Decimal("0.00")

    def test_samstag_als_arbeitstag(self):
        """Test: Mo–Sa mit 42h Wochen-Soll → 6 × 7h = 42h (Di..Di-Zeitraum: 3 Tage = 21h)"""
        volle_woche = _rechne(
            arbeitstage=MO_SA,
            soll_wochenstunden=Decimal("42.00"),
            tages_soll=Decimal("7.00"),
            von=date(2026, 3, 2),
            bis=date(2026, 3, 8),
        )
        assert volle_woche == Decimal("42.00")

        teilwoche = _rechne(
            arbeitstage=MO_SA,
            soll_wochenstunden=Decimal("42.00"),
            tages_soll=Decimal("7.00"),
            von=date(2026, 3, 3),
            bis=date(2026, 3, 5),
        )
        assert teilwoche == Decimal("21.00")

    def test_feiertag_auf_sonntag_zaehlt_nicht(self):
        """Test: Feiertag auf einem Nicht-Arbeitstag (So) ändert nichts → 42h"""
        ergebnis = _rechne(
            arbeitstage=MO_SA,
            soll_wochenstunden=Decimal("42.00"),
            tages_soll=Decimal("7.00"),
            feiertage={date(2026, 3, 8)},  # Sonntag
            von=date(2026, 3, 2),
            bis=date(2026, 3, 8),
        )
        assert ergebnis == Decimal("42.00")

    def test_feiertag_auf_arbeitsfreiem_tag_neutral(self):
        """Test: Feiertag am Samstag bei Mo–Fr-Konfiguration → volle Woche 40h"""
        ergebnis = _rechne(
            feiertage={date(2026, 3, 7)},  # Samstag
            von=date(2026, 3, 2),
            bis=date(2026, 3, 7),
        )
        assert ergebnis == Decimal("40.00")

    def test_decimal_rundung_35h_auf_6_tage(self):
        """Test: 35h / 6 Tage → tages_soll 5.83 (HALF_UP), volle Woche = 34.98 (nicht 35)"""
        tages_soll = Decimal("5.83")
        ergebnis = _rechne(
            arbeitstage=MO_SA,
            soll_wochenstunden=Decimal("35.00"),
            tages_soll=tages_soll,
            von=date(2026, 3, 2),
            bis=date(2026, 3, 7),
        )
        assert ergebnis == Decimal("34.98")

    def test_einzelner_arbeitstag_grenzen_inklusiv(self):
        """Test: von == bis auf einem Arbeitstag → genau ein Tages-Soll"""
        ergebnis = _rechne(von=date(2026, 3, 4), bis=date(2026, 3, 4))
        assert ergebnis == Decimal("8.00")

    def test_einzelner_tag_ist_feiertag(self):
        """Test: von == bis auf einem Feiertag → 0.00"""
        ergebnis = _rechne(
            feiertage={date(2026, 3, 4)},
            von=date(2026, 3, 4),
            bis=date(2026, 3, 4),
        )
        assert ergebnis == Decimal("0.00")

    def test_rueckgabe_immer_zwei_dezimalstellen(self):
        """Test: ganzzahliges Ergebnis wird als 2-Dezimal-Decimal zurückgegeben"""
        ergebnis = _rechne(von=date(2026, 3, 2), bis=date(2026, 3, 2))
        assert ergebnis.as_tuple().exponent == -2

    def test_grosser_zeitraum_quartal(self):
        """Test: Q1 2026 (Do 01.01. bis Di 31.03., 90 Tage) → 64 Arbeitstage,
        minus Neujahr = 63 × 8h = 504h"""
        ergebnis = _rechne(
            feiertage={date(2026, 1, 1)},
            von=date(2026, 1, 1),
            bis=date(2026, 3, 31),
        )
        assert ergebnis == Decimal("504.00")
