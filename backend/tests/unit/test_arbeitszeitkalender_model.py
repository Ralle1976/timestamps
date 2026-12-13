"""
Unit Tests for the Arbeitszeitkalender/Feiertag models (no database required)
Covers the derived tages_soll property (ROUND_HALF_UP), day-list parsing
and the table-level CHECK/UNIQUE definitions.
"""
from decimal import Decimal

import pytest

from app.models.arbeitszeitkalender import (
    Arbeitszeitkalender,
    Feiertag,
    WOCHENTAGE,
    parse_arbeitstage,
)


def _kalender(arbeitstage: str, soll: str) -> Arbeitszeitkalender:
    return Arbeitszeitkalender(
        arbeitstage=arbeitstage,
        soll_wochenstunden=Decimal(soll),
    )


class TestWochentagMapping:
    """Test: WOCHENTAGE-Index entspricht date.weekday()"""

    def test_wochentage_reihenfolge(self):
        """Test: mo=Montag (weekday 0) bis so=Sonntag (weekday 6)"""
        assert WOCHENTAGE[0] == "mo"
        assert WOCHENTAGE[4] == "fr"
        assert WOCHENTAGE[6] == "so"
        assert len(WOCHENTAGE) == 7


class TestParseArbeitstage:
    """Test: Parsing der Komma-Liste"""

    def test_normale_liste(self):
        assert parse_arbeitstage("mo,di,mi,do,fr") == ["mo", "di", "mi", "do", "fr"]

    def test_doppelte_tage_werden_entfernt(self):
        """Test: Duplikate fliegen raus (sonst teilt tages_soll falsch)"""
        assert parse_arbeitstage("mo,di,mo,fr") == ["mo", "di", "fr"]

    def test_leerer_string(self):
        assert parse_arbeitstage("") == []


class TestTagesSollProperty:
    """Test: tages_soll = soll_wochenstunden / Anzahl(arbeitstage), ROUND_HALF_UP"""

    def test_40h_mo_fr_ergibt_8h(self):
        kalender = _kalender("mo,di,mi,do,fr", "40.00")
        assert kalender.tages_soll == Decimal("8.00")

    def test_half_up_nicht_bankers_rounding(self):
        """Test: 10.75h / 4 Tage = 2.6875 → kaufmännisch 2.69 (Banker's wäre 2.68)"""
        kalender = _kalender("mo,di,mi,do", "10.75")
        assert kalender.tages_soll == Decimal("2.69")

    def test_35h_auf_6_tage_rundet_half_up(self):
        """Test: 35 / 6 = 5.8333… → 5.83"""
        kalender = _kalender("mo,di,mi,do,fr,sa", "35.00")
        assert kalender.tages_soll == Decimal("5.83")

    def test_ein_arbeitstag_60h(self):
        kalender = _kalender("mo", "60.00")
        assert kalender.tages_soll == Decimal("60.00")

    def test_leere_arbeitstage_ergibt_null(self):
        """Test: defensively 0.00 (die DB-CHECK verhindert das live)"""
        kalender = _kalender("", "40.00")
        assert kalender.tages_soll == Decimal("0.00")


class TestArbeitstageListeProperty:
    """Test: das Modell parst die Text-Spalte"""

    def test_arbeitstage_liste(self):
        kalender = _kalender("mo,di,mi,do,fr", "40.00")
        assert kalender.arbeitstage_liste == ["mo", "di", "mi", "do", "fr"]


class TestTableConstraints:
    """Test: Constraints auf Tabellen-Metadatenebene (ohne DB prüfbar)"""

    @staticmethod
    def _constraint(model, name: str):
        return next(
            c
            for c in model.__table__.constraints
            if getattr(c, "name", None) == name
        )

    def test_arbeitstage_check_deckt_alle_tage_ab(self):
        """Test: CHECK-Regex erlaubt nur gültige Tages-Kürzel"""
        sqltext = self._constraint(Arbeitszeitkalender, "check_arbeitstage_values").sqltext.text
        for tag in ("mo", "di", "mi", "do", "fr", "sa", "so"):
            assert tag in sqltext

    def test_soll_wochenstunden_check_grenzen(self):
        """Test: CHECK erzwingt 0 < soll_wochenstunden <= 60"""
        sqltext = self._constraint(
            Arbeitszeitkalender, "check_soll_wochenstunden_range"
        ).sqltext.text
        assert "> 0" in sqltext
        assert "<= 60" in sqltext

    def test_feiertag_unique_tenant_datum(self):
        """Test: UNIQUE(tenant_id, datum) verhindert Doppel-Eintrag"""
        unique = self._constraint(Feiertag, "unique_feiertag_tenant_datum")
        assert [col.name for col in unique.columns] == ["tenant_id", "datum"]

    def test_feiertag_index_tenant_datum(self):
        """Test: Index auf (tenant_id, datum) für Feiertags-Lookups"""
        index_names = {ix.name for ix in Feiertag.__table__.indexes}
        assert "ix_feiertag_tenant_datum" in index_names

    def test_kalender_tenant_id_eindeutig(self):
        """Test: genau ein aktiver Kalender pro Tenant (unique tenant_id)"""
        assert Arbeitszeitkalender.__table__.columns["tenant_id"].unique is True
