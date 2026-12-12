"""DACH-CSV-Profile und der frei konfigurierbare Template-Builder."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services import dach_csv
from app.services.lohn_positionen import LohnartPosition


def position(**overrides) -> LohnartPosition:
    basis = dict(
        mitarbeiter_id=uuid4(),
        personalnummer="0042",
        mitarbeiter_name="Max Mustermann",
        lohnart="1000",
        bezeichnung="Normalstunden",
        wert=Decimal("170.50"),
        einheit="STD",
        kostenstelle="KOST1",
        zeitraum_von=date(2026, 11, 1),
        zeitraum_bis=date(2026, 11, 30),
    )
    basis.update(overrides)
    return LohnartPosition(**basis)


def test_alle_geforderten_herstellerprofile_existieren():
    codes = {profil.code for profil in dach_csv.PROFILE}

    assert {"LEXWARE", "ADDISON", "SAGE", "AGENDA", "BRZ_BAULOHN"} <= codes


def test_jedes_vordefinierte_profil_ist_gueltig():
    for profil in dach_csv.PROFILE:
        assert dach_csv.validiere_profil(profil) == [], profil.code


def test_lexware_ist_semikolon_cp1252_mit_dezimalkomma():
    profil = dach_csv.get_profil("LEXWARE")
    text = dach_csv.erzeuge_csv([position()], profil).decode("cp1252")

    kopf, zeile = text.split("\r\n")[:2]
    assert kopf.startswith("Personalnummer;Name;Lohnart")
    assert zeile.startswith("0042;Max Mustermann;1000;Normalstunden;170,50;STD;KOST1;01.11.2026")


def test_brz_baulohn_nutzt_komma_und_dezimalpunkt():
    profil = dach_csv.get_profil("BRZ_BAULOHN")
    text = dach_csv.erzeuge_csv([position()], profil).decode("cp1252")

    zeile = text.split("\r\n")[1]
    assert zeile.startswith("0042,1000,170.50,KOST1,")
    assert "2026-11-01" in zeile


def test_agenda_schreibt_utf8_bom():
    profil = dach_csv.get_profil("AGENDA")
    inhalt = dach_csv.erzeuge_csv([position()], profil)

    assert inhalt.startswith(b"\xef\xbb\xbf")


def test_addison_hat_korrektur_spalte():
    profil = dach_csv.get_profil("ADDISON")
    text = dach_csv.erzeuge_csv(
        [position(korrektur_typ="KORREKTUR")], profil
    ).decode("cp1252")

    assert text.split("\r\n")[0].endswith(";Korrektur")
    assert text.split("\r\n")[1].endswith(";KORREKTUR")


def test_kopfzeile_kann_abgeschaltet_werden():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        kopfzeile=False,
        spalten=[("PersNr", "personalnummer"), ("Art", "lohnart"), ("Wert", "wert")],
    )
    zeilen = dach_csv.erzeuge_csv([position()], profil).decode("utf-8-sig").split("\r\n")

    assert zeilen[0].startswith("0042;1000;170,50")


def test_custom_profil_nutzt_gewaehltes_trennzeichen_und_dezimal():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        trennzeichen="|",
        dezimal=".",
        datum_format="%Y-%m-%d",
        spalten=[("PersNr", "personalnummer"), ("Art", "lohnart"), ("Wert", "wert")],
    )
    zeile = dach_csv.erzeuge_csv([position()], profil).decode("utf-8-sig").split("\r\n")[1]

    assert zeile == "0042|1000|170.50"


def test_custom_profil_mit_mandantenspalte():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        spalten=[("PersNr", "personalnummer"), ("Art", "lohnart"),
                 ("Wert", "wert"), ("Mandant", "mandant")],
    )
    zeile = dach_csv.erzeuge_csv([position()], profil, mandant="Musterbau").decode(
        "utf-8-sig"
    ).split("\r\n")[1]

    assert zeile.endswith(";Musterbau")


def test_builder_lehnt_unbekanntes_feld_ab():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        spalten=[("PersNr", "personalnummer"), ("Art", "lohnart"),
                 ("Wert", "wert"), ("X", "gibtsnicht")],
    )

    assert any("Unbekannte Felder" in f for f in dach_csv.validiere_profil(profil))


def test_builder_verlangt_pflichtfelder():
    profil = dach_csv.baue_profil(
        code="eigen", name="Eigenes", spalten=[("PersNr", "personalnummer")]
    )

    fehler = dach_csv.validiere_profil(profil)
    assert any("lohnart" in f for f in fehler)
    assert any("wert" in f for f in fehler)


def test_doppeltes_feld_wird_abgelehnt():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        spalten=[("A", "personalnummer"), ("B", "personalnummer"),
                 ("C", "lohnart"), ("D", "wert")],
    )

    assert any("nur einmal" in f for f in dach_csv.validiere_profil(profil))


def test_doppelter_spaltenkopf_wird_abgelehnt():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        spalten=[("X", "personalnummer"), ("X", "lohnart"), ("Wert", "wert")],
    )

    assert any("eindeutig" in f for f in dach_csv.validiere_profil(profil))


def test_unbekannte_kodierung_wird_beim_erzeugen_abgelehnt():
    profil = dach_csv.baue_profil(
        code="eigen",
        name="Eigenes",
        encoding="latin-9",
        spalten=[("A", "personalnummer"), ("B", "lohnart"), ("C", "wert")],
    )

    with pytest.raises(ValueError):
        dach_csv.erzeuge_csv([position()], profil)


def test_formel_in_personalfeld_wird_entschaerft():
    profil = dach_csv.get_profil("LEXWARE")
    text = dach_csv.erzeuge_csv(
        [position(personalnummer="=cmd|' /C calc'!A0")], profil
    ).decode("cp1252")

    assert "\r\n'=cmd" in text


def test_leere_liste_liefert_nur_kopfzeile():
    profil = dach_csv.get_profil("SAGE")
    zeilen = [z for z in dach_csv.erzeuge_csv([], profil).decode("cp1252").split("\r\n") if z]

    assert len(zeilen) == 1


def test_profil_katalog_liefert_metadaten_fuer_die_ui():
    katalog = dach_csv.profil_katalog()
    lexware = next(eintrag for eintrag in katalog if eintrag["code"] == "LEXWARE")

    assert lexware["format"] == "CSV"
    assert lexware["encoding"] == "cp1252"
    assert "Personalnummer" in lexware["spalten"]
