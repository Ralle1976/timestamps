"""Auftrags-Inbound: Feldvergleich und Ergebnisform (ohne DB).

Die Persistenz selbst deckt tests/integration/test_integrations_orders.py
ab; hier steht die Entscheidung "unveraendert vs. aktualisiert".
"""
from types import SimpleNamespace

from app.services.auftrag_inbound import InboundErgebnis, _differenzen


def auftrag(**overrides):
    basis = dict(
        name="Baustelle Nord",
        nummer="P-1",
        beschreibung=None,
        kunde="Musterbau",
        adresse=None,
        start_datum=None,
        ende_datum=None,
        status="aktiv",
    )
    basis.update(overrides)
    return SimpleNamespace(**basis)


def test_identischer_payload_hat_keine_differenz():
    assert _differenzen(auftrag(), {"name": "Baustelle Nord", "kunde": "Musterbau"}) == []


def test_geaendertes_feld_wird_gemeldet():
    assert _differenzen(auftrag(), {"name": "Neu", "kunde": "Musterbau"}) == ["name"]


def test_none_im_payload_aendert_nichts():
    """Ein Webhook ohne Feld soll das Feld nicht leeren."""
    assert _differenzen(auftrag(kunde="Musterbau"), {"kunde": None}) == []


def test_leere_zeichenkette_ist_eine_aenderung():
    assert _differenzen(auftrag(kunde="Musterbau"), {"kunde": ""}) == ["kunde"]


def test_mehrere_aenderungen_bleiben_in_payload_reihenfolge():
    aenderungen = _differenzen(
        auftrag(), {"name": "Neu", "kunde": "Andere AG", "adresse": "Weg 1"}
    )

    assert aenderungen == ["name", "kunde", "adresse"]


def test_ergebnis_dict_ist_json_freundlich():
    ergebnis = InboundErgebnis(
        referenz="EXT-1", status="angelegt", auftrag_id=None, aenderungen=("name",)
    )

    assert ergebnis.als_dict() == {
        "referenz": "EXT-1",
        "status": "angelegt",
        "auftrag_id": None,
        "aenderungen": ["name"],
        "fehler": None,
    }
