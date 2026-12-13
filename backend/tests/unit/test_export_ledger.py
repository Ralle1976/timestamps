"""Export-Ledger: Festschreibung, Delta-Rechnung, Schutz vor Doppelausgabe."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.services.export_ledger import (
    BestandZeile,
    KORREKTUR_ABWEICHUNG,
    KORREKTUR_NEU,
    KORREKTUR_STORNO,
    plane_lauf,
    quell_hash,
)
from app.services.lohn_positionen import LohnartPosition, quantisiere

VON = date(2026, 11, 1)
BIS = date(2026, 11, 30)


def position(lohnart: str = "1000", wert: str = "170.00", **overrides) -> LohnartPosition:
    basis = dict(
        mitarbeiter_id=uuid4(),
        personalnummer="0042",
        mitarbeiter_name="Max Mustermann",
        lohnart=lohnart,
        bezeichnung="Normalstunden" if lohnart == "1000" else f"Lohnart {lohnart}",
        wert=Decimal(wert),
        einheit="STD",
        kostenstelle="KOST1",
        zeitraum_von=VON,
        zeitraum_bis=BIS,
    )
    basis.update(overrides)
    return LohnartPosition(**basis)


def festgeschrieben(plan, bestand=None):
    """Simuliert die Festschreibung im Repo (eine Zeile je exportierter Zeile)."""
    stand = dict(bestand or {})
    for zeile in plan.zu_exportieren:
        quelle = zeile.quell_position
        stand[quelle.schluessel] = BestandZeile(
            personalnummer=quelle.personalnummer,
            mitarbeiter_name=quelle.mitarbeiter_name,
            lohnart=quelle.lohnart,
            bezeichnung=quelle.bezeichnung,
            kostenstelle=quelle.kostenstelle,
            einheit=quelle.einheit,
            zeitraum_von=quelle.zeitraum_von,
            zeitraum_bis=quelle.zeitraum_bis,
            voll_wert=zeile.voll_wert,
            quell_hash=quell_hash(quelle),
            item_id=zeile.vorgaenger_item_id or uuid4(),
        )
    return stand


# --- Erstlauf -------------------------------------------------------------


def test_erstlauf_exportiert_alles_als_neu():
    plan = plane_lauf([position(), position("1001", "10.00")], {})

    assert [z.korrektur_typ for z in plan.neue] == [KORREKTUR_NEU, KORREKTUR_NEU]
    assert plan.summe_wert == Decimal("180.00")
    assert not plan.korrekturen and not plan.stornos
    assert plan.lauf_typ == "ERSTLAUF"


def test_erstlauf_uebernimmt_den_vollwert():
    plan = plane_lauf([position(wert="170.00")], {})

    assert plan.neue[0].wert == Decimal("170.00")
    assert plan.neue[0].voll_wert == Decimal("170.00")


# --- Idempotenz -----------------------------------------------------------


def test_erneuter_identischer_lauf_exportiert_nichts():
    bestand = festgeschrieben(plane_lauf([position()], {}))

    zweiter = plane_lauf([position()], bestand)

    assert zweiter.leer
    assert len(zweiter.unveraendert) == 1
    assert zweiter.summe_wert == Decimal("0.00")


def test_quell_hash_ignoriert_die_mitarbeiter_id():
    """Zwei Kennzahlen-Objekte desselben Mitarbeiters sind derselbe Schluessel."""
    a = position()
    b = position(mitarbeiter_id=uuid4())

    assert quell_hash(a) == quell_hash(b)


def test_quell_hash_reagiert_auf_wert_kostenstelle_und_bezeichnung():
    basis = quell_hash(position())

    assert quell_hash(position(wert="171.00")) != basis
    assert quell_hash(position(kostenstelle="KOST2")) != basis
    assert quell_hash(position(bezeichnung="Anders")) != basis


# --- Korrektur ------------------------------------------------------------


def test_korrektur_exportiert_nur_die_differenz():
    bestand = festgeschrieben(plane_lauf([position(wert="170.00")], {}))

    plan = plane_lauf([position(wert="165.00")], bestand)

    assert len(plan.korrekturen) == 1
    zeile = plan.korrekturen[0]
    assert zeile.korrektur_typ == KORREKTUR_ABWEICHUNG
    assert zeile.wert == Decimal("-5.00")
    assert zeile.voll_wert == Decimal("165.00")
    assert zeile.vorgaenger_wert == Decimal("170.00")
    assert len(plan.unveraendert) == 0


def test_nachberechnung_setzt_den_stand_konsistent_fort():
    """Re-Export-Delta: Erstlauf + Korrektur ergeben den aktuellen Vollwert."""
    erstlauf = plane_lauf([position(wert="170.00")], {})
    bestand = festgeschrieben(erstlauf)

    korrektur = plane_lauf([position(wert="165.00")], bestand)
    bestand = festgeschrieben(korrektur, bestand)

    # Beim Empfaenger angekommen: 170 + (-5) = 165
    angekommen = erstlauf.summe_wert + korrektur.summe_wert
    assert angekommen == Decimal("165.00")
    assert bestand[position().schluessel].voll_wert == Decimal("165.00")

    # Der dritte identische Lauf exportiert wieder nichts.
    assert plane_lauf([position(wert="165.00")], bestand).leer


def test_korrektur_nach_oben_ist_positiv():
    bestand = festgeschrieben(plane_lauf([position(wert="170.00")], {}))

    plan = plane_lauf([position(wert="172.50")], bestand)

    assert plan.korrekturen[0].wert == Decimal("2.50")


def test_umkontierung_ohne_wertaenderung_erzeugt_null_korrektur():
    bestand = festgeschrieben(plane_lauf([position(kostenstelle="KOST1")], {}))

    plan = plane_lauf([position(kostenstelle="KOST2")], bestand)

    assert len(plan.korrekturen) == 1
    assert plan.korrekturen[0].wert == Decimal("0.00")
    assert plan.korrekturen[0].position.kostenstelle == "KOST2"


# --- Storno ---------------------------------------------------------------


def test_verschwundener_schluessel_wird_storniert():
    bestand = festgeschrieben(plane_lauf([position("1001", "10.00")], {}))

    plan = plane_lauf([position("1000", "170.00")], bestand)

    assert len(plan.stornos) == 1
    storno = plan.stornos[0]
    assert storno.korrektur_typ == KORREKTUR_STORNO
    assert storno.wert == Decimal("-10.00")
    assert storno.position.lohnart == "1001"


def test_nach_storno_zaehlt_der_schluessel_als_null():
    bestand = festgeschrieben(plane_lauf([position("1001", "10.00")], {}))
    bestand = festgeschrieben(
        plane_lauf([], bestand), bestand
    )

    # 10 + (-10) = 0 beim Empfaenger
    assert bestand[position("1001", "10.00").schluessel].voll_wert == Decimal("0.00")

    # Taucht der Schluessel wieder auf, wird der volle Wert gebucht.
    plan = plane_lauf([position("1001", "12.00")], bestand)
    assert plan.korrekturen[0].wert == Decimal("12.00")


def test_nullwerte_im_neuen_lauf_loesen_storno_aus():
    """Eine Lohnart, die auf 0 faellt, wird nicht stillschweigend vergessen."""
    bestand = festgeschrieben(plane_lauf([position("1010", "4.00")], {}))

    plan = plane_lauf([], bestand)

    assert plan.stornos[0].wert == Decimal("-4.00")


# --- Modi -----------------------------------------------------------------


def test_erstlauf_modus_meldet_festgeschriebene_abweichung_als_konflikt():
    bestand = festgeschrieben(plane_lauf([position(wert="170.00")], {}))

    plan = plane_lauf([position(wert="165.00")], bestand, modus="ERSTLAUF")

    assert not plan.korrekturen
    assert len(plan.konflikte) == 1
    assert "festgeschrieben" in plan.konflikte[0]


def test_erstlauf_modus_storniert_nichts():
    bestand = festgeschrieben(plane_lauf([position("1010", "4.00")], {}))

    plan = plane_lauf([], bestand, modus="ERSTLAUF")

    assert not plan.stornos


def test_unbekannter_modus_wird_abgelehnt():
    with pytest.raises(ValueError):
        plane_lauf([], {}, modus="IRGENDWAS")


def test_doppelter_schluessel_wird_abgelehnt():
    with pytest.raises(ValueError):
        plane_lauf([position(), position()], {})


# --- Lauf-Typ und Summen --------------------------------------------------


def test_korrektur_macht_den_lauf_zur_nachberechnung():
    bestand = festgeschrieben(plane_lauf([position(wert="170.00")], {}))

    plan = plane_lauf([position(wert="165.00")], bestand)

    assert plan.lauf_typ == "NACHBERECHNUNG"


def test_summe_ist_die_summe_der_exportierten_deltas():
    bestand = festgeschrieben(plane_lauf([position(wert="170.00")], {}))
    bestand = festgeschrieben(plane_lauf([position(wert="165.00")], bestand), bestand)

    plan = plane_lauf([position(wert="160.00")], bestand)

    assert plan.summe_wert == Decimal("-5.00")
    assert quantisiere(plan.summe_wert) == Decimal("-5.00")


def test_anderer_zeitraum_ist_ein_neuer_schluessel():
    bestand = festgeschrieben(plane_lauf([position()], {}))

    plan = plane_lauf(
        [position(zeitraum_von=date(2026, 12, 1), zeitraum_bis=date(2026, 12, 31))],
        bestand,
    )

    assert len(plan.neue) == 1
    assert len(plan.stornos) == 1
