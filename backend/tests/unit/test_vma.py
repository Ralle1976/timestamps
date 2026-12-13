"""Unit-Tests VMA (R 9.11 LStR, MS 14): Schwellen 8 h / 24 h und die
fixierten Betraege (14/28 EUR) - Grenzen inklusiv/exklusiv korrekt."""
from decimal import Decimal

from app.services.vma import (
    SCHWELLE_8H_MINUTEN,
    SCHWELLE_24H_MINUTEN,
    VMA_BETRAEGE,
    vma_fuer_dauer,
)


def test_schwellen_konstanten():
    assert SCHWELLE_8H_MINUTEN == 480
    assert SCHWELLE_24H_MINUTEN == 1440


def test_unter_8_stunden_kein_vma():
    typ, betrag = vma_fuer_dauer(479)
    assert typ == "kein"
    assert betrag == Decimal("0.00")


def test_ab_8_stunden_14_eur():
    typ, betrag = vma_fuer_dauer(480)
    assert typ == "8h"
    assert betrag == Decimal("14.00")


def test_bis_24_stunden_14_eur():
    typ, betrag = vma_fuer_dauer(1439)
    assert typ == "8h"
    assert betrag == Decimal("14.00")


def test_ab_24_stunden_28_eur():
    typ, betrag = vma_fuer_dauer(1440)
    assert typ == "24h"
    assert betrag == Decimal("28.00")


def test_null_und_negativ_ohne_vma():
    for minuten in (0, -5):
        typ, betrag = vma_fuer_dauer(minuten)
        assert typ == "kein"
        assert betrag == Decimal("0.00")


def test_betraege_map_konsistent():
    assert VMA_BETRAEGE["kein"] == Decimal("0.00")
    assert VMA_BETRAEGE["8h"] == Decimal("14.00")
    assert VMA_BETRAEGE["24h"] == Decimal("28.00")
