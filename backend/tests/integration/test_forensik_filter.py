"""Integrationstests der Forensik-Abdeckung: Vorselektion, Personenfilter, Datumsgrenzen."""
from datetime import date, datetime, timezone

import pytest

from app.core.limiter import limiter
from tests.integration.db_support import USER_ID
from tests.integration.ms3_support import lokal
from tests.integration.wave11_historie_support import stammdaten, vier_augen
from tests.integration.wave11_support import (
    FORENSIK,
    ZWEITE_PERSON_ID,
    abschluss,
    forensik,
    stempel,
    zweite_person_anlegen,
)


@pytest.fixture(autouse=True)
def _rate_limits_zuruecksetzen():
    limiter.reset()
    yield
    limiter.reset()


@pytest.mark.integration
def test_nur_anomalien_zeigt_stempel_nach_festschreibung(client, auth_headers_admin):
    """Die SQL-Vorselektion muss jeden Stempel treffen, den eine Regel markiert."""
    abschluss(festgeschrieben=datetime(2026, 4, 5, 10, 0, tzinfo=timezone.utc))
    ids = stempel(
        # tagsueber, ohne Drift, geklont: nur NACH_FESTSCHREIBUNG greift
        {"stempel": lokal(date(2026, 3, 30), 10, 0), "erstellt": lokal(date(2026, 4, 10), 12, 0), "herkunft": "geklont"},
        # vor der Festschreibung erfasst: kein Fund
        {"stempel": lokal(date(2026, 3, 31), 10, 0), "erstellt": lokal(date(2026, 4, 1), 12, 0), "herkunft": "geklont"},
    )
    zeitraum = {"von": "2026-04-01", "bis": "2026-04-30"}

    alles = forensik(client, auth_headers_admin, typen="stempel", **zeitraum)
    nur_hinweise = forensik(client, auth_headers_admin, typen="stempel", nur_anomalien="true", **zeitraum)

    # Zeitachse ist die Erfassungszeit: der neuere Stempel steht zuerst
    assert [[a["code"] for a in e["anomalien"]] for e in alles["ereignisse"]] == [
        ["NACH_FESTSCHREIBUNG"],
        [],
    ]
    assert [e["id"] for e in nur_hinweise["ereignisse"]] == [f"stempel:{ids[0]}"]
    assert nur_hinweise["gesamt"] == 1


@pytest.mark.integration
def test_personenfilter_gilt_auch_fuer_vier_augen(client, auth_headers_admin):
    zweite_person_anlegen()
    for person in (USER_ID, ZWEITE_PERSON_ID):
        vier_augen(ziel=person, angefordert_am=lokal(date(2026, 3, 18), 9, 0))

    alles = forensik(client, auth_headers_admin, typen="vier_augen")
    gefiltert = forensik(client, auth_headers_admin, typen="vier_augen", mitarbeiter_id=str(ZWEITE_PERSON_ID))

    assert sorted(e["mitarbeiter_name"] for e in alles["ereignisse"]) == ["Testperson", "Zweite Person"]
    assert [e["mitarbeiter_name"] for e in gefiltert["ereignisse"]] == ["Zweite Person"]


@pytest.mark.integration
def test_fehlende_werte_stehen_als_strich(client, auth_headers_admin):
    stammdaten(geaendert=lokal(date(2026, 3, 18), 9, 0))

    ereignis = forensik(client, auth_headers_admin, typen="stammdaten")["ereignisse"][0]

    assert ereignis["titel"] == "Abteilung gewechselt"
    assert ereignis["details"] == {"Alt": "–", "Neu": "Tiefbau", "Grund": "Versetzung"}


@pytest.mark.integration
def test_extreme_daten_werden_422_statt_500(client, auth_headers_admin):
    for zeitraum in ({"von": "9999-01-01", "bis": "9999-12-31"}, {"von": "0001-01-01", "bis": "0001-01-31"}):
        res = client.get(FORENSIK, params=zeitraum, headers=auth_headers_admin)

        assert res.status_code == 422
        assert "1900" in res.json()["detail"]
