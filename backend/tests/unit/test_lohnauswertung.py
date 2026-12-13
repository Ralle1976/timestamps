"""Lohnarten aus Kennzahlen: Normalstunden, Mapping-Anwendung, Nullwerte."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.services.analytics_auswertung import MitarbeiterKennzahlen
from app.services.lohnart_mapping import MappingZeile, mapping_je_quelle
from app.services.lohnauswertung import (
    fehlende_mappings,
    mapping_zeilen_aus_orm,
    positionen_aus_kennzahlen,
)

VON = date(2026, 11, 1)
BIS = date(2026, 11, 30)


def kennzahlen(**overrides) -> MitarbeiterKennzahlen:
    basis = dict(
        user_id=uuid4(),
        name="Max Mustermann",
        personalnummer="0042",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.00"),
        saldo_stunden=Decimal("10.00"),
        kumulativ_saldo_stunden=Decimal("10.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("4.00"),
        sonntag_stunden=Decimal("2.00"),
        feiertag_stunden=Decimal("1.00"),
        pausen_verstoesse=0,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="gruen",
        warnungen=(),
    )
    basis.update(overrides)
    return MitarbeiterKennzahlen(**basis)


MAPPING = mapping_je_quelle([], VON)


def test_fuenf_standardlohnarten_ohne_abwesenheiten():
    zeilen = positionen_aus_kennzahlen([kennzahlen()], von=VON, bis=BIS, mapping=MAPPING)

    assert [z.lohnart for z in zeilen] == ["1000", "1001", "1010", "1020", "1030"]


def test_normalstunden_ziehen_urlaub_krank_und_ueberstunden_ab():
    zeilen = positionen_aus_kennzahlen(
        [kennzahlen(urlaub_stunden=Decimal("8.00"), krank_stunden=Decimal("4.00"))],
        von=VON, bis=BIS, mapping=MAPPING,
    )

    normal = next(z for z in zeilen if z.lohnart == "1000")
    ueber = next(z for z in zeilen if z.lohnart == "1001")
    # 170 Ist - 8 Urlaub - 4 Krank - 10 Ueberstunden = 148.00 (keine Doppelzahlung)
    assert normal.wert == Decimal("148.00")
    assert ueber.wert == Decimal("10.00")


def test_abwesenheiten_als_eigene_lohnarten_opt_in():
    zeilen = positionen_aus_kennzahlen(
        [kennzahlen(urlaub_stunden=Decimal("8.00"), krank_stunden=Decimal("4.00"))],
        von=VON, bis=BIS, mapping=MAPPING, mit_abwesenheiten=True,
    )

    lohnarten = {z.lohnart: z.wert for z in zeilen}
    assert lohnarten["1200"] == Decimal("8.00")
    assert lohnarten["1210"] == Decimal("4.00")
    # Normalstunden bleiben trotzdem ohne Abwesenheiten und ohne Ueberstunden gerechnet.
    assert lohnarten["1000"] == Decimal("148.00")


def test_negativer_saldo_kuerzt_normalstunden_nicht_hoch():
    zeilen = positionen_aus_kennzahlen(
        [kennzahlen(ist_stunden=Decimal("150.00"), saldo_stunden=Decimal("-10.00"))],
        von=VON, bis=BIS, mapping=MAPPING,
    )
    lohnarten = {z.lohnart: z.wert for z in zeilen}
    assert lohnarten["1000"] == Decimal("150.00")
    assert lohnarten["1001"] == Decimal("-10.00")


def test_festgehalt_doppelzahlungsschutz():
    zeilen = positionen_aus_kennzahlen(
        [kennzahlen(ist_festgehalt=True, urlaub_stunden=Decimal("8.00"))],
        von=VON, bis=BIS, mapping=MAPPING, mit_abwesenheiten=True,
    )
    lohnarten = {z.lohnart for z in zeilen}
    assert "1000" not in lohnarten
    assert "1200" not in lohnarten
    assert "1210" not in lohnarten
    assert "1001" in lohnarten


def test_nullwerte_werden_ausgelassen():
    zeilen = positionen_aus_kennzahlen(
        [kennzahlen(
            saldo_stunden=Decimal("0.00"),
            nacht_stunden=Decimal("0.00"),
            sonntag_stunden=Decimal("0.00"),
            feiertag_stunden=Decimal("0.00"),
        )],
        von=VON, bis=BIS, mapping=MAPPING,
    )

    assert [z.lohnart for z in zeilen] == ["1000"]


def test_kostenstelle_kommt_aus_dem_mapping():
    mapping = mapping_je_quelle(
        [MappingZeile("normalstunden", "1000", "Normal", kostenstelle="KOST-BAU")], VON
    )

    zeilen = positionen_aus_kennzahlen([kennzahlen()], von=VON, bis=BIS, mapping=mapping)

    assert next(z for z in zeilen if z.lohnart == "1000").kostenstelle == "KOST-BAU"


def test_fehlt_eine_regel_entfaellt_die_lohnart():
    mapping = {"normalstunden": MappingZeile("normalstunden", "1000", "Normal")}

    zeilen = positionen_aus_kennzahlen([kennzahlen()], von=VON, bis=BIS, mapping=mapping)

    assert [z.lohnart for z in zeilen] == ["1000"]
    assert "ueberstunden" in fehlende_mappings(mapping)


def test_ersatz_personalnummer_ist_deterministisch():
    k = kennzahlen(personalnummer=None)

    erste = positionen_aus_kennzahlen([k], von=VON, bis=BIS, mapping=MAPPING)[0]
    zweite = positionen_aus_kennzahlen([k], von=VON, bis=BIS, mapping=MAPPING)[0]

    assert erste.personalnummer == f"U{k.user_id.hex[:8].upper()}"
    assert erste.personalnummer == zweite.personalnummer


def test_sortierung_nach_personalnummer_ist_stabil():
    a = kennzahlen(personalnummer="B-200", name="Zora")
    b = kennzahlen(personalnummer="A-100", name="Anna")

    zeilen = positionen_aus_kennzahlen([a, b], von=VON, bis=BIS, mapping=MAPPING)

    assert zeilen[0].personalnummer == "A-100"
    assert zeilen[-1].personalnummer == "B-200"


def test_zeitraum_wird_uebernommen():
    zeilen = positionen_aus_kennzahlen([kennzahlen()], von=VON, bis=BIS, mapping=MAPPING)

    assert all(z.zeitraum_von == VON and z.zeitraum_bis == BIS for z in zeilen)


def test_orm_zeilen_werden_zu_mapping_zeilen():
    class Zeile:
        quelle = "normalstunden"
        ziel_schluessel = "2000"
        ziel_bezeichnung = "Normal"
        kostenstelle = "K1"
        gueltig_ab = None
        gueltig_bis = None
        aktiv = True

    uebersetzt = mapping_zeilen_aus_orm([Zeile()])

    assert uebersetzt[0].ziel_schluessel == "2000"
    assert uebersetzt[0].aktiv is True
