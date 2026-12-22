"""Halbe Tage sind die kleinste Einheit der Urlaubskonten (#226): Anspruch und
Übertrag nehmen Anlage und Änderung nur in 0,5-Schritten an. Vorher nahm die
API 30,25 an; die Spalte Numeric(5, 1) speichert davon nur eine Nachkommastelle."""
import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from app.routers import urlaubskonten as urlaub_router
from app.schemas.urlaubskonto import (
    HALBTAGE_SCHRITT,
    UrlaubskontoCreateRequest,
    UrlaubskontoUpdateRequest,
)
from tests.unit.urlaubskonten_fixtures import (
    STAND,
    baue_app,
    client_fuer,
    konto,
    konto_zeile,
)

SCHEMAS = (UrlaubskontoCreateRequest, UrlaubskontoUpdateRequest)
TAGFELDER = ("jahresanspruch_tage", "uebertrag_tage")
# der letzte ist fast ein Halbtag: ein Ungenauigkeits-Fehler wuerde ihn durchlassen
VIERTELTAGE = ("30.25", "0.75", "0.3", "28.1", "0.05", "0.01", "28.5000000001")
HALBE_TAGE = ("0", "0.5", "28.5", "365", "28.50", "3.0", "2.85E+1")


def anfrage(schema, **felder):
    """Ein gültiger Request um das geprüfte Feld; die Anlage braucht ihren Pflichtanspruch."""
    stamm = {"user_id": uuid.uuid4(), "jahr": 2026, "jahresanspruch_tage": Decimal("30")}
    return schema(**{**(stamm if schema is UrlaubskontoCreateRequest else {}), **felder})


@pytest.mark.parametrize("schema", SCHEMAS)
@pytest.mark.parametrize("feld", TAGFELDER)
@pytest.mark.parametrize("wert", VIERTELTAGE)
def test_vierteltage_lehnt_beide_schemata_ab(schema, feld, wert):
    """Eine Regel und ein Text fuer Anlage und Aenderung, je Feld."""
    with pytest.raises(ValidationError) as fehler:
        anfrage(schema, **{feld: Decimal(wert)})

    meldungen = fehler.value.errors()
    assert [eintrag["loc"] for eintrag in meldungen] == [(feld,)]
    assert meldungen[0]["msg"].endswith(f"{feld} {HALBTAGE_SCHRITT}")


@pytest.mark.parametrize("schema", SCHEMAS)
@pytest.mark.parametrize("feld", TAGFELDER)
@pytest.mark.parametrize("wert", HALBE_TAGE)
def test_halbe_tage_sind_gueltig(schema, feld, wert):
    assert getattr(anfrage(schema, **{feld: Decimal(wert)}), feld) == Decimal(wert)


@pytest.mark.parametrize("feld", TAGFELDER)
def test_null_behaelt_seine_eigene_meldung(schreibwege, feld):
    """Ein Patch mit null behält seine eigene Meldung (darf nicht null sein)."""
    antwort = client_fuer(baue_app(), konto("admin")).patch(
        f"/api/v1/urlaubskonten/{schreibwege.zeile.id}", json={feld: None, "vertreter_id": None}
    )

    assert antwort.status_code == 422
    assert f"Value error, {feld} darf nicht null sein" in antwort.text
    assert HALBTAGE_SCHRITT not in antwort.text
    schreibwege.aktualisieren.assert_not_awaited()


def test_nan_und_ueberlauf_sind_422():
    """Kein Weg zur 500 (#105 in der Nachbarschaft): nicht endliche und zu
    große Werte scheitern am Wertebereich, bevor die Halbtag-Regel sie sieht."""
    for wert in ("NaN", "sNaN", "Infinity", "1e400"):
        with pytest.raises(ValidationError) as fehler:
            UrlaubskontoUpdateRequest(jahresanspruch_tage=wert)
        assert HALBTAGE_SCHRITT not in str(fehler.value)


@pytest.fixture
def schreibwege(monkeypatch):
    """Die Services sind gefakt; entscheidend ist, ob die Anfrage sie erreicht."""
    zeile = konto_zeile(uuid.uuid4())
    monkeypatch.setattr(urlaub_router, "konto_erstellen", AsyncMock(return_value=zeile))
    monkeypatch.setattr(urlaub_router, "konto_aktualisieren", AsyncMock(return_value=zeile))
    monkeypatch.setattr(urlaub_router, "konto_stand", AsyncMock(return_value=dict(STAND)))
    monkeypatch.setattr(urlaub_router, "assert_mitarbeiter_im_mandanten", AsyncMock())
    monkeypatch.setattr(
        urlaub_router, "AuditRepo", MagicMock(return_value=SimpleNamespace(log=AsyncMock()))
    )
    return SimpleNamespace(
        zeile=zeile,
        erstellen=urlaub_router.konto_erstellen,
        aktualisieren=urlaub_router.konto_aktualisieren,
    )


def test_anlage_mit_vierteltagen_ist_422_vor_dem_service(schreibwege):
    """Der Repro des Tickets: 30,25 / 0,75 kommen mit 422 zurueck, deutsch."""
    antwort = client_fuer(baue_app(), konto("admin")).post(
        "/api/v1/urlaubskonten",
        json={
            "user_id": str(uuid.uuid4()),
            "jahr": 2026,
            "jahresanspruch_tage": 30.25,
            "uebertrag_tage": 0.75,
        },
    )

    assert antwort.status_code == 422
    # Pydantic stellt "Value error, " voran; das Frontend nimmt den Praefix ab.
    assert [eintrag["msg"].removeprefix("Value error, ") for eintrag in antwort.json()["detail"]] == [
        f"jahresanspruch_tage {HALBTAGE_SCHRITT}",
        f"uebertrag_tage {HALBTAGE_SCHRITT}",
    ]
    schreibwege.erstellen.assert_not_awaited()


def test_aenderung_mit_vierteltagen_ist_422_vor_dem_service(schreibwege):
    antwort = client_fuer(baue_app(), konto("admin")).patch(
        f"/api/v1/urlaubskonten/{schreibwege.zeile.id}",
        json={"uebertrag_tage": 0.25, "vertreter_id": None},
    )

    assert antwort.status_code == 422
    assert f"Value error, uebertrag_tage {HALBTAGE_SCHRITT}" in antwort.text
    schreibwege.aktualisieren.assert_not_awaited()


def test_halbe_tage_erreichen_den_service_ungeraundet(schreibwege):
    admin = client_fuer(baue_app(), konto("admin"))

    assert admin.post(
        "/api/v1/urlaubskonten",
        json={"user_id": str(uuid.uuid4()), "jahr": 2026, "jahresanspruch_tage": 28.5, "uebertrag_tage": 3.5},
    ).status_code == 201
    kwargs = schreibwege.erstellen.await_args.kwargs
    assert (kwargs["jahresanspruch_tage"], kwargs["uebertrag_tage"]) == (Decimal("28.5"), Decimal("3.5"))

    assert admin.patch(
        f"/api/v1/urlaubskonten/{schreibwege.zeile.id}", json={"jahresanspruch_tage": 0.5}
    ).status_code == 200
    assert schreibwege.aktualisieren.await_args.kwargs["jahresanspruch_tage"] == Decimal("0.5")


def test_patch_ohne_tagesfelder_ist_unberuehrt(schreibwege):
    antwort = client_fuer(baue_app(), konto("admin")).patch(
        f"/api/v1/urlaubskonten/{schreibwege.zeile.id}", json={"vertreter_id": None}
    )

    assert antwort.status_code == 200
    assert schreibwege.aktualisieren.await_args.kwargs == {"vertreter_id": None}


def test_recht_wird_vor_dem_wert_entschieden(schreibwege):
    """Die Grenze von #123 bleibt vor der neuen Regel: kein 422 fuer jemanden,
    der dort nicht schreiben darf, auch nicht mit einem Vierteltag im Body."""
    daten = {"user_id": str(uuid.uuid4()), "jahr": 2026, "jahresanspruch_tage": 30.25}

    assert client_fuer(baue_app(), konto("sachbearbeiter_lohn")).post(
        "/api/v1/urlaubskonten", json=daten
    ).status_code == 403
    assert client_fuer(baue_app()).post("/api/v1/urlaubskonten", json=daten).status_code == 401
    schreibwege.erstellen.assert_not_awaited()
