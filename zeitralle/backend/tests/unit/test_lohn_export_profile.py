"""Lohn-Export-Profile: Dispatch, Dateinamen, lokale Formatpruefung."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.analytics_service import AnalyticsBericht
from app.services.analytics_auswertung import summen
from app.services.lohn_export_profile import (
    PROFILE,
    ExportProfil,
    FormatUngueltig,
    Kopfdaten,
    erzeuge_datei,
    get_profil,
    profil_katalog,
    sha256,
    zusatzdatei,
)
from app.services.lohn_positionen import LohnartPosition

BERICHT = AnalyticsBericht(
    zeitraum_typ="monat",
    zeitraum_label="11/2026",
    von=date(2026, 11, 1),
    bis=date(2026, 11, 30),
    kennzahlen=(),
    serie=(),
    summe=summen([]),
    hinweise=(),
    gesamt_mitarbeiter=1,
)


def position(**overrides) -> LohnartPosition:
    basis = dict(
        mitarbeiter_id=uuid4(),
        personalnummer="0042",
        mitarbeiter_name="Max Mustermann",
        lohnart="1000",
        bezeichnung="Normalstunden",
        wert=Decimal("170.00"),
        einheit="STD",
        kostenstelle="KOST1",
        zeitraum_von=date(2026, 11, 1),
        zeitraum_bis=date(2026, 11, 30),
    )
    basis.update(overrides)
    return LohnartPosition(**basis)


def test_alle_acht_profile_sind_waehlbar():
    assert len(PROFILE) == 8
    assert {p.code for p in PROFILE} == {
        "DATEV_LODAS", "DATEV_LUG", "LEXWARE", "ADDISON", "SAGE",
        "AGENDA", "BRZ_BAULOHN", "CUSTOM_CSV",
    }


def test_profil_lookup_ist_case_insensitive():
    assert get_profil("datev_lodas").code == "DATEV_LODAS"
    assert get_profil("gibtsnicht") is None


def test_dateiname_enthaelt_profil_und_zeitraum():
    name, _ = erzeuge_datei(
        get_profil("DATEV_LODAS"), [position()], bericht=BERICHT, kopf=Kopfdaten()
    )

    assert name == "TimeStamps_DATEV_LODAS_2026-11-01_2026-11-30.txt"


def test_lodas_datei_wird_lokal_validiert_und_ist_cp1252():
    _, inhalt = erzeuge_datei(
        get_profil("DATEV_LODAS"), [position()], bericht=BERICHT, kopf=Kopfdaten()
    )

    assert inhalt.decode("cp1252").startswith("100;0;0;2026-01-01;")


def test_lug_datei_hat_achtzig_zeichen_saetze():
    _, inhalt = erzeuge_datei(
        get_profil("DATEV_LUG"), [position()], bericht=BERICHT, kopf=Kopfdaten()
    )

    zeilen = inhalt.decode("cp1252").split("\r\n")[:-1]
    assert all(len(zeile) == 80 for zeile in zeilen)


def test_standard_ini_nur_fuer_lug():
    assert zusatzdatei(get_profil("DATEV_LUG"), bericht=BERICHT, kopf=Kopfdaten())[0] == "Standard.ini"
    assert zusatzdatei(get_profil("DATEV_LODAS"), bericht=BERICHT, kopf=Kopfdaten()) is None


def test_kopfdaten_landen_im_dateikopf():
    kopf = Kopfdaten(beraternummer="1111111", mandantennummer="22222", mandant="Musterbau")

    _, inhalt = erzeuge_datei(
        get_profil("DATEV_LODAS"), [position()], bericht=BERICHT, kopf=kopf
    )

    assert "100;1111111;22222;2026-01-01;" in inhalt.decode("cp1252")


def test_ungueltige_lohnart_bricht_mit_formatfehler_ab():
    profil = get_profil("DATEV_LODAS")

    with pytest.raises(FormatUngueltig) as fehler:
        erzeuge_datei(
            profil, [position(lohnart="NORMAL")], bericht=BERICHT, kopf=Kopfdaten()
        )

    assert any("numerisch" in meldung for meldung in fehler.value.fehler)


def test_custom_csv_ohne_definition_bricht_ab():
    with pytest.raises(FormatUngueltig):
        erzeuge_datei(
            get_profil("CUSTOM_CSV"), [position()], bericht=BERICHT, kopf=Kopfdaten()
        )


def test_custom_csv_mit_definition_wird_erzeugt():
    from app.services import dach_csv

    eigenes = dach_csv.baue_profil(
        code="CUSTOM_CSV",
        name="Eigenes",
        spalten=[("PersNr", "personalnummer"), ("Art", "lohnart"), ("Wert", "wert")],
    )

    name, inhalt = erzeuge_datei(
        get_profil("CUSTOM_CSV"), [position()], bericht=BERICHT,
        kopf=Kopfdaten(), custom_profil=eigenes,
    )

    assert name.endswith(".csv")
    assert "0042;1000;170,00" in inhalt.decode("utf-8-sig")


def test_csv_profil_erzeugt_csv():
    for code in ("LEXWARE", "ADDISON", "SAGE", "AGENDA", "BRZ_BAULOHN"):
        name, inhalt = erzeuge_datei(
            get_profil(code), [position()], bericht=BERICHT, kopf=Kopfdaten()
        )
        assert name.endswith(".csv"), code
        assert inhalt, code


def test_sha256_ist_stabil():
    assert sha256(b"abc") == sha256(b"abc")
    assert sha256(b"abc") != sha256(b"abd")


def test_katalog_liefert_die_spalten_der_csv_profile():
    katalog = {eintrag["code"]: eintrag for eintrag in profil_katalog()}

    assert katalog["DATEV_LODAS"]["braucht_kopfdaten"] is True
    assert katalog["LEXWARE"]["format"] == "CSV"
    assert "Personalnummer" in katalog["LEXWARE"]["spalten"]
    assert katalog["DATEV_LUG"]["spalten"] == []
