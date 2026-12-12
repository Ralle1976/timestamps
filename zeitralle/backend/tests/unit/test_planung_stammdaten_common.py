"""Shared master-data helpers of the planner (MS 9)."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.services.planung_stammdaten_common import (
    ARBEITSTAGE_REIHENFOLGE,
    arbeitstage_text,
    audit_wert,
)


def test_arbeitstage_werden_in_wochenreihenfolge_geschrieben():
    assert arbeitstage_text(["fr", "mo", "mi"]) == "mo,mi,fr"


def test_arbeitstage_entdoppeln_sich():
    assert arbeitstage_text(["mo", "mo", "di"]) == "mo,di"


def test_leere_arbeitstage_bedeuten_mandantenkalender():
    assert arbeitstage_text([]) is None
    assert arbeitstage_text(None) is None


def test_arbeitstage_akzeptieren_enum_werte():
    class Tag(str):
        @property
        def value(self):
            return str(self)

    assert arbeitstage_text([Tag("sa")]) == "sa"


def test_alle_wochentage_bleiben_vollstaendig():
    assert arbeitstage_text(list(ARBEITSTAGE_REIHENFOLGE)) == "mo,di,mi,do,fr,sa,so"


def test_audit_wert_macht_uuid_decimal_und_datum_zu_text():
    ressource_id = uuid4()
    wert = audit_wert(
        ressource_id=ressource_id,
        satz=Decimal("12.50"),
        von=date(2026, 12, 8),
        notiz="unverändert",
        anzahl=3,
    )
    assert wert == {
        "ressource_id": str(ressource_id),
        "satz": "12.50",
        "von": "2026-12-08",
        "notiz": "unverändert",
        "anzahl": 3,
    }
