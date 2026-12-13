"""Unit-Tests Wave 4: Auslands-VMA (BMF 2026), Portfolio-Exporte, Nachtfenster & Erfassungsmodus."""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.auth_schemas import AuthUserResponse, DemoLoginRequest
from app.models.mitarbeiter import Mitarbeiter
from app.services.auswertung_portfolio_service import (
    default_zeitraum,
    export_arbeitsnachweis,
    export_fehlzeitenstatistik,
    export_leistungsnachweis,
)
from app.services.nachkalkulation_service import _nacht_stunden
from app.services.vma import (
    AUSLANDS_PAUSCHALEN_BMF,
    BMF_GUELTIG_AB,
    BMF_STAND_JAHR,
    kuerze_verpflegung,
    pauschale_fuer_land,
    pruefe_bmf_aktualitaet,
)


def test_bmf_auslandspauschalen_wien_paris_schweiz():
    assert BMF_STAND_JAHR == 2026
    assert BMF_GUELTIG_AB == "2026-01-01"
    assert len(AUSLANDS_PAUSCHALEN_BMF) >= 15

    at_24 = pauschale_fuer_land("AT", 1440)
    assert at_24["vma_typ"] == "24h"
    assert at_24["vma_eur"] == "50.00"
    assert at_24["uebernachtung_eur"] == "117.00"

    fr_paris_8 = pauschale_fuer_land("FR-PARIS", 600)
    assert fr_paris_8["vma_typ"] == "8h"
    assert fr_paris_8["vma_eur"] == "39.00"
    assert fr_paris_8["uebernachtung_eur"] == "159.00"


def test_bmf_mahlzeiten_kuerzung_20_40_40():
    # Oesterreich 24h=50 EUR, Anreisetag 8h=33 EUR, mit Fruehstueck (-20% v. 50 = -10) -> 23 EUR
    gekuerzt = kuerze_verpflegung(Decimal("33.00"), Decimal("50.00"), fruehstueck=True)
    assert gekuerzt == Decimal("23.00")

    # Alle Mahlzeiten gestellt -> Deckel auf 0.00
    null_rest = kuerze_verpflegung(
        Decimal("50.00"), Decimal("50.00"), fruehstueck=True, mittag=True, abend=True
    )
    assert null_rest == Decimal("0.00")


def test_bmf_aktualitaets_pruefung():
    aktuell = pruefe_bmf_aktualitaet(date(2026, 6, 15))
    assert aktuell["veraltet"] is False
    assert aktuell["stand_jahr"] == 2026

    alt = pruefe_bmf_aktualitaet(date(2027, 1, 10))
    assert alt["veraltet"] is True
    assert "2027" in str(alt["warnung"])


def test_default_zeitraum_validation():
    von, bis = default_zeitraum(date(2026, 12, 1), date(2026, 12, 13))
    assert von == date(2026, 12, 1)
    assert bis == date(2026, 12, 13)

    with pytest.raises(ValueError, match="vor"):
        default_zeitraum(date(2026, 12, 10), date(2026, 12, 1))

    with pytest.raises(ValueError, match="366"):
        default_zeitraum(date(2025, 1, 1), date(2026, 12, 31))


def test_portfolio_export_csv_xlsx_pdf():
    an_daten = {
        "zeitraum": {"von": "2026-12-01", "bis": "2026-12-13"},
        "mitarbeiter": [
            {
                "name": "Lukas Becker",
                "personalnummer": "1003",
                "tage": 5,
                "soll_stunden": 40.0,
                "ist_stunden": 41.5,
                "saldo_stunden": 1.5,
                "pause_minuten": 150,
                "urlaub_stunden": 0.0,
                "krank_stunden": 0.0,
                "nacht_stunden": 2.0,
                "sonntag_stunden": 0.0,
                "feiertag_stunden": 0.0,
                "compliance_status": "ok",
            }
        ],
    }
    assert b"Lukas Becker" in export_arbeitsnachweis(an_daten, "csv")
    assert export_arbeitsnachweis(an_daten, "xlsx").startswith(b"PK")
    assert export_arbeitsnachweis(an_daten, "pdf").startswith(b"%PDF")

    ln_daten = {
        "zeitraum": {"von": "2026-12-01", "bis": "2026-12-13"},
        "bereich": "laufend",
        "auftraege": [
            {
                "nummer": "AUF-2026-101",
                "name": "Neubau Kita",
                "kunde": "Stadt Musterstadt",
                "status": "aktiv",
                "budget_stunden": 120.0,
                "ist_stunden": 45.0,
                "produktiv_stunden": 40.0,
                "unproduktiv_stunden": 5.0,
                "auslastung_prozent": 37.5,
                "vma_eur": 50.0,
                "uebernachtung_eur": 117.0,
                "regieberichte_gesamt": 2,
            }
        ],
    }
    assert b"AUF-2026-101" in export_leistungsnachweis(ln_daten, "csv")
    assert export_leistungsnachweis(ln_daten, "xlsx").startswith(b"PK")
    assert export_leistungsnachweis(ln_daten, "pdf").startswith(b"%PDF")

    fz_daten = {
        "zeitraum": {"von": "2026-12-01", "bis": "2026-12-13"},
        "kategorie": "alle",
        "mitarbeiter": [
            {
                "name": "Anna Schmidt",
                "urlaub_tage": 2,
                "krank_lfz_tage": 1,
                "krank_ohne_lfz_tage": 0,
                "fza_tage": 0,
                "sonstige_tage": 0,
                "gesamt_tage": 3,
                "krank_quote_prozent": 10.0,
                "ausfall_quote_prozent": 30.0,
                "bradford_faktor": 1,
            }
        ],
    }
    assert b"Anna Schmidt" in export_fehlzeitenstatistik(fz_daten, "csv")
    assert export_fehlzeitenstatistik(fz_daten, "xlsx").startswith(b"PK")
    assert export_fehlzeitenstatistik(fz_daten, "pdf").startswith(b"%PDF")


def test_nacht_stunden_fruehschicht_04_bis_07():
    # 04:00 bis 07:00 CET (+01:00) -> 04:00..06:00 sind 2.0 Nachtstunden vom Vortagsfenster
    eintrag = SimpleNamespace(
        arbeitsbeginn=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc),
        arbeitsende=datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc),
    )
    assert _nacht_stunden(eintrag) == pytest.approx(2.0, abs=0.01)


def test_erfassungsmodus_default_und_demo_login_rollen():
    assert Mitarbeiter.__table__.c.erfassungsmodus.default.arg == "kommen_gehen"
    m = Mitarbeiter(tenant_id=uuid4(), email="x@example.com", name="Test", erfassungsmodus="kommen_gehen")
    assert m.erfassungsmodus == "kommen_gehen"

    resp = AuthUserResponse(
        id=uuid4(), email="x@example.com", tenant_id=uuid4(), erfassungsmodus="auftragsbezogen"
    )
    assert resp.erfassungsmodus == "auftragsbezogen"

    for r in ("mitarbeiter", "mitarbeiter_auftrag", "kolonnenführer", "kolonnenfuehrer_multi", "admin"):
        req = DemoLoginRequest(rolle=r)
        assert req.rolle == r
