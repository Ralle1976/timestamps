"""Unit-Tests fuer den Bautagebuch Domain Service (Wave 8B)."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.services.bautagebuch_service import (
    RECHTLICHER_HINWEIS_BAUTAGEBUCH,
    BautagesberichtEingabe,
    GeraeteEinsatz,
    MaterialPosition,
    SubunternehmerAnwesenheit,
    WetterSnapshot,
    erstelle_bautagesbericht,
)


def test_bautagesbericht_aggregiert_stunden_geraete_subunternehmer_und_wetter():
    eingabe = BautagesberichtEingabe(
        auftrag_id="auf-bauhof-01",
        datum=date(2026, 12, 14),
        arbeitsstunden_eigenpersonal=Decimal("32.5"),
        wetter=WetterSnapshot(
            temperatur_min_c=Decimal("-1.5"),
            temperatur_max_c=Decimal("4.0"),
            niederschlag_mm=Decimal("2.3"),
            wind_kmh=Decimal("18.5"),
            witterung="Leichter Regen, nasskalt",
            quelle="open-meteo",
        ),
        geraete=[
            GeraeteEinsatz(geraet_name="Minibagger 3t", stunden=Decimal("6.5"), kosten_eur=Decimal("420.00")),
            GeraeteEinsatz(geraet_name="Sprinter Pritsche", stunden=Decimal("2.0"), kosten_eur=Decimal("85.50")),
        ],
        subunternehmer=[
            SubunternehmerAnwesenheit(firma="Estrich Nord", personen=3, stunden=Decimal("8.0"), gewerk="Estrich"),
        ],
        materialien=[
            MaterialPosition(bezeichnung="Transportbeton C25/30", menge=Decimal("12.5"), einheit="m3", lieferschein_nr="LS-9921"),
        ],
        tagesleistung_text="Streifenfundament Achse A-C betoniert.",
        vob_behinderung=False,
    )

    erg = erstelle_bautagesbericht(eingabe)
    assert erg.eigenpersonal_stunden == Decimal("32.50")
    assert erg.geraete_stunden_gesamt == Decimal("8.50")
    assert erg.geraete_kosten_eur_gesamt == Decimal("505.50")
    assert erg.subunternehmer_personen_gesamt == 3
    assert erg.subunternehmer_manntage_stunden == Decimal("24.00")
    assert erg.gesamtstunden_baustelle == Decimal("56.50")
    assert erg.materialpositionen_anzahl == 1
    assert erg.wetter is not None and erg.wetter.quelle == "open-meteo"
    assert erg.hinweis_recht == RECHTLICHER_HINWEIS_BAUTAGEBUCH


def test_vob_behinderung_erfordert_begruendung_ab_10_zeichen():
    with pytest.raises(ValidationError):
        BautagesberichtEingabe(
            auftrag_id="auf-1",
            datum=date(2026, 12, 14),
            arbeitsstunden_eigenpersonal=Decimal("8"),
            vob_behinderung=True,
            vob_grund="zu kurz",
        )

    ok = BautagesberichtEingabe(
        auftrag_id="auf-1",
        datum=date(2026, 12, 14),
        arbeitsstunden_eigenpersonal=Decimal("8"),
        vob_behinderung=True,
        vob_grund="Starker Frost -9 Grad verhindert Betonage ab 09:00 Uhr.",
    )
    erg = erstelle_bautagesbericht(ok)
    assert erg.vob_behinderung is True
    assert erg.vob_grund and "Frost" in erg.vob_grund


def test_wetter_und_material_plausibilitaet():
    with pytest.raises(ValidationError):
        WetterSnapshot(
            temperatur_min_c=Decimal("10"),
            temperatur_max_c=Decimal("5"),
            witterung="ungueltig",
        )

    with pytest.raises(ValidationError):
        MaterialPosition(bezeichnung="Sand", menge=Decimal("0"), einheit="t")
