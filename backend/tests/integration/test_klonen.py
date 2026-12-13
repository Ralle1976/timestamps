"""GoBD-Klonen (MS3): Herkunft, Pflichtgrund, Konflikt-Vorschau."""
from datetime import date, timedelta

import pytest

from tests.integration.db_support import OTHER_USER_ID
from tests.integration.ms3_support import count_audit, fetch_entry, insert_entry, lokal

pytestmark = pytest.mark.integration

TAG = date(2026, 1, 5)
GRUND = "Kollege hat am selben Auftrag gearbeitet"


def _payload(**overrides):
    daten = {"ziel_datum": TAG.isoformat(), "grund": GRUND}
    daten.update(overrides)
    return daten


class TestKlonVorschau:
    def test_ohne_konflikt_nicht_blockiert(self, client, auth_headers):
        quelle = insert_entry(typ="kommen", timestamp=lokal(TAG, 8))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen/vorschau",
            headers=auth_headers,
            json=_payload(ziel_datum=(TAG + timedelta(days=1)).isoformat()),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["blockiert"] is False
        assert data["konflikte"] == []

    def test_doppelter_stempel_blockiert(self, client, auth_headers_admin):
        quelle = insert_entry(typ="kommen", timestamp=lokal(TAG, 8))
        insert_entry(user_id=OTHER_USER_ID, typ="kommen", timestamp=lokal(TAG, 8, 2))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen/vorschau",
            headers=auth_headers_admin,
            json=_payload(ziel_user_id=str(OTHER_USER_ID)),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["blockiert"] is True
        assert any(k["code"] == "doppelter_stempel" for k in data["konflikte"])

    def test_zukunft_ist_422(self, client, auth_headers):
        quelle = insert_entry(timestamp=lokal(TAG, 8))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen/vorschau",
            headers=auth_headers,
            json=_payload(ziel_datum=(date.today() + timedelta(days=5)).isoformat()),
        )
        assert response.status_code == 422

    def test_grund_ist_pflicht(self, client, auth_headers):
        quelle = insert_entry(timestamp=lokal(TAG, 8))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen/vorschau",
            headers=auth_headers,
            json=_payload(grund="zu kurz"),
        )
        assert response.status_code == 422


class TestKlonen:
    def test_admin_klont_auf_kollegen(self, client, auth_headers_admin, admin_user_id):
        quelle = insert_entry(typ="kommen", timestamp=lokal(TAG, 8))

        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers_admin,
            json=_payload(ziel_user_id=str(OTHER_USER_ID), ziel_datum=(TAG + timedelta(days=1)).isoformat()),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["herkunft"] == "geklont"
        assert data["ziel_user_id"] == str(OTHER_USER_ID)

        klon = fetch_entry(data["entry_id"])
        assert str(klon["user_id"]) == str(OTHER_USER_ID)
        assert klon["herkunft"] == "geklont"
        assert str(klon["geklont_von_zeiteintrag_id"]) == str(quelle)
        assert str(klon["erstellt_von_user_id"]) == str(admin_user_id)
        assert klon["herkunft_grund"] == GRUND
        assert klon["is_storniert"] is False

        # Quelle bleibt unveraendert.
        original = fetch_entry(quelle)
        assert original["is_storniert"] is False
        assert original["herkunft"] == "stempel"

        assert count_audit("klonen", data["entry_id"]) == 1

    def test_mitarbeiter_darf_nicht_auf_kollegen_klonen(self, client, auth_headers):
        quelle = insert_entry(timestamp=lokal(TAG, 8))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers,
            json=_payload(ziel_user_id=str(OTHER_USER_ID)),
        )
        assert response.status_code == 403

    def test_eigener_klon_ist_erlaubt(self, client, auth_headers):
        quelle = insert_entry(typ="dienstgang", timestamp=lokal(TAG, 10))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers,
            json=_payload(ziel_datum=(TAG + timedelta(days=1)).isoformat()),
        )
        assert response.status_code == 200, response.text

    def test_blockierender_konflikt_verhindert_schreiben(self, client, auth_headers_admin):
        quelle = insert_entry(typ="kommen", timestamp=lokal(TAG, 8))
        insert_entry(user_id=OTHER_USER_ID, typ="kommen", timestamp=lokal(TAG, 8, 2))
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers_admin,
            json=_payload(ziel_user_id=str(OTHER_USER_ID)),
        )
        assert response.status_code == 409
        assert "Konflikt" in response.json()["detail"]["message"]

    def test_stornierte_quelle_ist_409(self, client, auth_headers):
        quelle = insert_entry(timestamp=lokal(TAG, 8))
        client.delete(
            f"/api/v1/zeiterfassung/entries/{quelle}",
            headers=auth_headers,
            params={"grund": "Fehlstempel"},
        )
        response = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers,
            json=_payload(),
        )
        assert response.status_code == 409

    def test_zweiter_klon_am_selben_tag_blockiert(self, client, auth_headers):
        quelle = insert_entry(typ="dienstgang", timestamp=lokal(TAG, 10))
        ziel = (TAG + timedelta(days=1)).isoformat()
        erst = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers,
            json=_payload(ziel_datum=ziel),
        )
        assert erst.status_code == 200
        zweit = client.post(
            f"/api/v1/zeiterfassung/entries/{quelle}/klonen",
            headers=auth_headers,
            json=_payload(ziel_datum=ziel),
        )
        assert zweit.status_code == 409
