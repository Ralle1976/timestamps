"""Lohnart-Mapping: Mandantenregel vor Standard, Gueltigkeitsfenster, Validierung."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.services.lohnart_mapping import (
    DATEV_STANDARD,
    MappingZeile,
    datev_standard_mapping,
    loese_mapping,
    mapping_je_quelle,
    validiere_mapping,
)

STICHTAG = date(2026, 12, 1)


def test_ohne_mandantenregel_gilt_datev_standard():
    regel = loese_mapping([], "normalstunden", STICHTAG)

    assert regel is not None
    assert regel.ziel_schluessel == "1000"
    assert regel.ziel_bezeichnung == "Normalstunden"


def test_mandantenregel_gewinnt_gegen_standard():
    mandant = [MappingZeile("normalstunden", "2000", "Normal (Mandant)")]

    assert loese_mapping(mandant, "normalstunden", STICHTAG).ziel_schluessel == "2000"


def test_inaktive_regel_faellt_auf_standard_zurueck():
    mandant = [MappingZeile("normalstunden", "2000", "Inaktiv", aktiv=False)]

    assert loese_mapping(mandant, "normalstunden", STICHTAG).ziel_schluessel == "1000"


def test_fenster_vor_stichtag_gilt_nicht():
    mandant = [
        MappingZeile("nachtstunden", "3010", "Alt", gueltig_bis=date(2026, 11, 30)),
    ]

    assert loese_mapping(mandant, "nachtstunden", STICHTAG).ziel_schluessel == "1010"


def test_fenster_ab_stichtag_gilt():
    mandant = [
        MappingZeile(
            "nachtstunden", "3010", "Neu", gueltig_ab=date(2026, 12, 1)
        ),
    ]

    assert loese_mapping(mandant, "nachtstunden", STICHTAG).ziel_schluessel == "3010"


def test_junge_regel_gewinnt_bei_zwei_gueltigen():
    mandant = [
        MappingZeile("ueberstunden", "1001", "Alt", gueltig_ab=date(2024, 1, 1)),
        MappingZeile("ueberstunden", "1101", "Neu", gueltig_ab=date(2026, 1, 1)),
    ]

    assert loese_mapping(mandant, "ueberstunden", STICHTAG).ziel_schluessel == "1101"


def test_kostenstelle_kommt_aus_der_regel():
    mandant = [MappingZeile("normalstunden", "1000", "Normal", kostenstelle="KOST-BAU")]

    assert loese_mapping(mandant, "normalstunden", STICHTAG).kostenstelle == "KOST-BAU"


def test_unbekannte_quelle_hat_keine_regel():
    assert loese_mapping([], "erfunden", STICHTAG) is None


def test_mapping_je_quelle_enthaelt_alle_sieben_quellen():
    aufgeloest = mapping_je_quelle([], STICHTAG)

    assert set(aufgeloest) == {
        "normalstunden", "ueberstunden", "nachtstunden", "sonntagsstunden",
        "feiertagsstunden", "urlaub", "krank",
    }
    assert len(aufgeloest) == len(DATEV_STANDARD)


def test_standard_ist_deterministisch_und_unveraenderlich():
    werte = {(z.quelle, z.ziel_schluessel) for z in datev_standard_mapping()}

    assert ("normalstunden", "1000") in werte
    assert ("feiertagsstunden", "1030") in werte


def test_validierung_meldet_nichtnumerische_lohnart():
    fehler = validiere_mapping(MappingZeile("normalstunden", "NORMAL", "X"))

    assert any("numerisch" in meldung for meldung in fehler)


def test_validierung_meldet_verdrehtes_fenster():
    fehler = validiere_mapping(
        MappingZeile(
            "krank", "1210", "Krank",
            gueltig_ab=date(2026, 12, 1), gueltig_bis=date(2026, 1, 1),
        )
    )

    assert any("vor Gueltig-ab" in meldung for meldung in fehler)


def test_validierung_meldet_leere_bezeichnung():
    fehler = validiere_mapping(MappingZeile("urlaub", "1200", "   "))

    assert fehler


def test_gueltige_regel_hat_keine_befunde():
    assert validiere_mapping(MappingZeile("urlaub", "1200", "Urlaub", "K1")) == []


def test_nullwerte_im_mapping_bleiben_erlaubt():
    """Eine Regel ohne Kostenstelle/Gueltigkeit ist gueltig (Standardfall)."""
    assert validiere_mapping(
        MappingZeile("normalstunden", "1000", "Normalstunden", None, None, None)
    ) == []
