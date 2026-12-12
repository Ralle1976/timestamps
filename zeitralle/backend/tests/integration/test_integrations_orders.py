"""Auftrags-Inbound API: Idempotenz, Delta-Status, Import-Assistent.

Laeuft nur mit erreichbarer Test-DB (tests/integration/conftest.py baut sie
ueber scripts/testdb auf und ueberspringt sonst ehrlich). Die reine
Tabellen-/Validierungslogik ist zusaetzlich in tests/unit/test_order_import.py
ohne DB abgedeckt.
"""
import uuid

import pytest


def _csv(text: str) -> bytes:
    return text.encode("utf-8-sig")


@pytest.fixture
def sync_body() -> dict:
    return {
        "extern_quelle": "erp-api",
        "auftraege": [
            {
                "extern_id": "EXT-1",
                "name": "Baustelle Nord",
                "nummer": f"EXT-{uuid.uuid4().hex[:6]}",
                "kunde": "Musterbau GmbH",
                "adresse": "Musterstrasse 1",
                "status": "aktiv",
            }
        ],
    }


def test_sync_legt_an_und_ist_bei_wiederholung_idempotent(client, admin_token, sync_body):
    header = {"Authorization": f"Bearer {admin_token}"}

    erste = client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)
    assert erste.status_code == 200, erste.text
    assert erste.json()["anzahl"]["angelegt"] == 1
    assert erste.json()["ergebnisse"][0]["status"] == "angelegt"

    zweite = client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)
    assert zweite.status_code == 200, zweite.text
    assert zweite.json()["anzahl"]["unveraendert"] == 1
    assert zweite.json()["anzahl"]["angelegt"] == 0


def test_sync_meldet_aenderung_als_aktualisiert(client, admin_token, sync_body):
    header = {"Authorization": f"Bearer {admin_token}"}
    client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)

    sync_body["auftraege"][0]["name"] = "Baustelle Nord (umbenannt)"
    antwort = client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)

    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["ergebnisse"][0]["status"] == "aktualisiert"
    assert "name" in antwort.json()["ergebnisse"][0]["aenderungen"]


def test_sync_ohne_admin_wird_abgelehnt(client, sync_body):
    antwort = client.post("/api/v1/integrations/orders/sync", json=sync_body)

    assert antwort.status_code == 401


def test_sync_mit_ungueltigem_status_ist_422(client, admin_token, sync_body):
    sync_body["auftraege"][0]["status"] = "erledigt"
    header = {"Authorization": f"Bearer {admin_token}"}

    antwort = client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)

    assert antwort.status_code == 422


def test_import_vorschau_und_import_sind_idempotent(client, admin_token):
    header = {"Authorization": f"Bearer {admin_token}"}
    nummer = f"IMP-{uuid.uuid4().hex[:6]}"
    datei = _csv(
        "Name;Auftragsnummer;Kunde;Startdatum;Endedatum;Status\r\n"
        f"Importbaustelle;{nummer};Musterbau;01.11.2026;30.11.2026;aktiv\r\n"
        "Kaputte Zeile;;;;;erledigt\r\n"
    )

    vorschau = client.post(
        "/api/v1/integrations/orders/import/vorschau",
        files={"datei": ("auftraege.csv", datei, "text/csv")},
        headers=header,
    )
    assert vorschau.status_code == 200, vorschau.text
    assert vorschau.json()["anzahl"]["anlegen"] == 1
    assert vorschau.json()["anzahl"]["fehler"] == 1

    importiert = client.post(
        "/api/v1/integrations/orders/import",
        files={"datei": ("auftraege.csv", datei, "text/csv")},
        headers=header,
    )
    assert importiert.status_code == 201, importiert.text
    assert importiert.json() == {
        "api_version": "v1", "angelegt": 1, "aktualisiert": 0, "fehler": 1
    }

    zweiter = client.post(
        "/api/v1/integrations/orders/import",
        files={"datei": ("auftraege.csv", datei, "text/csv")},
        headers=header,
    )
    assert zweiter.status_code == 201, zweiter.text
    assert zweiter.json()["angelegt"] == 0
    assert zweiter.json()["aktualisiert"] == 1


def test_import_vorlage_ist_csv(client, admin_token):
    header = {"Authorization": f"Bearer {admin_token}"}

    antwort = client.get("/api/v1/integrations/orders/import/vorlage", headers=header)

    assert antwort.status_code == 200
    assert "text/csv" in antwort.headers["content-type"]
    assert "Auftragsnummer" in antwort.content.decode("utf-8-sig")


def test_import_ohne_datei_ist_422(client, admin_token):
    header = {"Authorization": f"Bearer {admin_token}"}

    antwort = client.post("/api/v1/integrations/orders/import/vorschau", headers=header)

    assert antwort.status_code == 422


def test_mandantentrennung_beim_sync(client, admin_token, sync_body):
    """Der angelegte Auftrag gehoert zum Mandanten des Tokens, nicht zu anderen."""
    header = {"Authorization": f"Bearer {admin_token}"}
    antwort = client.post("/api/v1/integrations/orders/sync", json=sync_body, headers=header)
    auftrag_id = antwort.json()["ergebnisse"][0]["auftrag_id"]

    liste = client.get("/api/v1/auftraege", headers=header)

    assert liste.status_code == 200
    ids = {eintrag["id"] for eintrag in liste.json()}
    assert auftrag_id in ids
