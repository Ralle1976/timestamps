"""Zustandsregeln und Risikheuristik des Datenpannen-Registers (ohne Datenbank).

Die Heuristik zaehlt Personen - frueher zaehlte sie Kategorien, mehr als 1000
Betroffene waren unerreichbar. Die Regeln legen fest, welcher Schritt in
welchem Zustand erlaubt ist.
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.schemas.data_breach import RiskLevel
from app.services.data_breach_regeln import (
    BreachStateError,
    abschluss_pruefen,
    betroffenen_info_pruefen,
    offen_pruefen,
    risiko_einstufen,
)

JETZT = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
PRUEFUNGEN = [offen_pruefen, abschluss_pruefen, betroffenen_info_pruefen]


def _panne(**felder):
    """Eine frisch gemeldete Panne; felder ueberschreiben den Ausgangszustand."""
    standard = dict(
        id=uuid4(),
        status="DETECTED",
        risk_level="unknown",
        affected_data_categories=["email"],
        approximate_data_subjects_count=None,
        authority_notified_at=None,
    )
    return SimpleNamespace(**{**standard, **felder})


@pytest.mark.parametrize(
    "personen, risiko",
    [(None, "LOW"), (0, "LOW"), (100, "LOW"), (101, "MEDIUM"), (1000, "MEDIUM"), (1001, "HIGH")],
)
def test_risiko_nach_personenzahl(personen, risiko):
    panne = _panne(approximate_data_subjects_count=personen)

    assert risiko_einstufen(panne) == RiskLevel[risiko]


@pytest.mark.parametrize("kategorie", ["financial", "Financial Records", "Health-Data"])
def test_risiko_sonderkategorie_ist_kritisch(kategorie):
    assert risiko_einstufen(_panne(affected_data_categories=[kategorie])) == RiskLevel.CRITICAL


def test_risiko_ohne_angaben_ist_niedrig():
    assert risiko_einstufen(_panne(affected_data_categories=None)) == RiskLevel.LOW


def test_fachfehler_traegt_den_kode():
    fehler = BreachStateError("RISK_TOO_LOW", "Erst ab hohem Risiko")

    assert fehler.code == "RISK_TOO_LOW"
    assert str(fehler) == "Erst ab hohem Risiko (RISK_TOO_LOW)"


@pytest.mark.parametrize("status", ["CLOSED", "DOCUMENTED"])
@pytest.mark.parametrize("pruefung", PRUEFUNGEN)
def test_geschlossen_lehnt_jeden_schritt_ab(status, pruefung):
    with pytest.raises(BreachStateError) as fehler:
        pruefung(_panne(status=status))

    assert fehler.value.code == "ALREADY_CLOSED"


def test_abschluss_verlangt_einstufung():
    with pytest.raises(BreachStateError) as fehler:
        abschluss_pruefen(_panne())

    assert fehler.value.code == "RISK_NOT_CLASSIFIED"


@pytest.mark.parametrize("risiko", ["MEDIUM", "HIGH", "CRITICAL"])
def test_abschluss_mit_meldepflicht(risiko):
    with pytest.raises(BreachStateError) as fehler:
        abschluss_pruefen(_panne(risk_level=risiko))

    assert fehler.value.code == "AUTHORITY_NOTIFICATION_MISSING"
    abschluss_pruefen(_panne(risk_level=risiko, authority_notified_at=JETZT))


def test_abschluss_ohne_meldepflicht():
    abschluss_pruefen(_panne(risk_level="LOW"))


@pytest.mark.parametrize("risiko", ["HIGH", "CRITICAL"])
def test_betroffenen_info_ab_hohem_risiko(risiko):
    betroffenen_info_pruefen(_panne(risk_level=risiko))


@pytest.mark.parametrize(
    "risiko, kode",
    [("unknown", "RISK_NOT_CLASSIFIED"), ("LOW", "RISK_TOO_LOW"), ("MEDIUM", "RISK_TOO_LOW")],
)
def test_betroffenen_info_zu_frueh(risiko, kode):
    with pytest.raises(BreachStateError) as fehler:
        betroffenen_info_pruefen(_panne(risk_level=risiko))

    assert fehler.value.code == kode


def test_abschluss_nach_begonnenen_massnahmen():
    """Begonnene Massnahmen ersetzen die Behoerdenmeldung nicht, hindern den Abschluss aber nicht."""
    abschluss_pruefen(
        _panne(status="REMEDIATION_IN_PROGRESS", risk_level="HIGH", authority_notified_at=JETZT)
    )
