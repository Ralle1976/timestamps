"""Nachkorrektur-Workflow (MS3): Antrag, Inbox, Freigabe, Rueckfrage.

Getestet gegen eine echte Postgres-DB. Der Kern der GoBD-Anforderung:
Die Freigabe storniert das Original und legt einen NEUEN Eintrag an —
atomar, mit Audit-Log und ohne den Original-Stempel zu ueberschreiben.
"""
from datetime import date, timedelta

import pytest

from tests.integration.db_support import OTHER_USER_ID, USER_ID
from tests.integration.ms3_support import count_audit, fetch_entry, insert_entry, lokal

pytestmark = pytest.mark.integration

TAG = date(2026, 1, 5)


def _payload(entry_id, neuer_zeitpunkt, grund="Pause begann um 12:06"):
    return {
        "zeiteintrag_id": str(entry_id),
        "feld": "timestamp",
        "neuer_wert": neuer_zeitpunkt.isoformat(),
        "grund": grund,
    }


class TestKorrekturAntrag:
    def test_eigener_eintrag_legt_antrag_an(self, client, auth_headers):
        entry_id = insert_entry(typ="pause_start", timestamp=lokal(TAG, 12, 10))
        response = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(entry_id, lokal(TAG, 12, 6)),
        )
        assert response.status_code == 201, response.text
        data = response.json()
        assert data["status"] == "offen"
        assert data["feld"] == "timestamp"
        assert data["diff"][0]["label"] == "Zeitpunkt"
        assert data["arbzg"] is not None  # Bewertung fuer die Inbox

    def test_fremder_eintrag_ist_404(self, client, auth_headers):
        fremd = insert_entry(user_id=OTHER_USER_ID, timestamp=lokal(TAG, 8))
        response = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(fremd, lokal(TAG, 8, 5)),
        )
        assert response.status_code == 404

    def test_stornierter_eintrag_ist_409(self, client, auth_headers):
        entry_id = insert_entry(timestamp=lokal(TAG, 8))
        # Storno ueber den echten Endpoint (setzt Flags + Audit).
        client.delete(
            f"/api/v1/zeiterfassung/entries/{entry_id}",
            headers=auth_headers,
            params={"grund": "Doppelstempel"},
        )
        response = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(entry_id, lokal(TAG, 8, 5)),
        )
        assert response.status_code == 409

    def test_zukunft_ist_422(self, client, auth_headers):
        entry_id = insert_entry(timestamp=lokal(TAG, 8))
        zukunft = lokal(TAG, 8) + timedelta(days=400)
        response = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(entry_id, zukunft),
        )
        assert response.status_code == 422

    def test_grund_ist_pflicht(self, client, auth_headers):
        entry_id = insert_entry(timestamp=lokal(TAG, 8))
        response = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(entry_id, lokal(TAG, 8, 5), grund="ab"),
        )
        assert response.status_code == 422

    def test_doppelter_antrag_ist_409(self, client, auth_headers):
        entry_id = insert_entry(timestamp=lokal(TAG, 8))
        erst = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(entry_id, lokal(TAG, 8, 5))
        )
        assert erst.status_code == 201
        zweit = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(entry_id, lokal(TAG, 8, 6))
        )
        assert zweit.status_code == 409


class TestEntscheidung:
    def test_freigabe_storniert_original_und_legt_neuen_an(
        self, client, auth_headers, auth_headers_admin, admin_user_id
    ):
        original = insert_entry(typ="pause_start", timestamp=lokal(TAG, 12, 10))
        antrag = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(original, lokal(TAG, 12, 6)),
        ).json()

        response = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/freigeben",
            headers=auth_headers_admin,
            json={"notiz": "mit Lohn abgestimmt"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["status"] == "freigegeben"
        assert data["korrigierter_eintrag_id"]

        alt = fetch_entry(original)
        assert alt["is_storniert"] is True
        # Der Original-Stempel wurde nicht umgeschrieben.
        assert alt["typ"] == "pause_start"
        assert alt["timestamp"] == lokal(TAG, 12, 10)  # aware: die DB gibt UTC, lokal() Berlin

        neu = fetch_entry(data["korrigierter_eintrag_id"])
        assert neu["is_storniert"] is False
        assert neu["herkunft"] == "korrektur"
        assert str(neu["korrektur_von_id"]) == str(original)
        assert str(neu["erstellt_von_user_id"]) == str(admin_user_id)
        assert neu["herkunft_grund"] == "Pause begann um 12:06"
        assert neu["typ"] == "pause_start"

        # GoBD: Storno des Originals + neuer Eintrag + Entscheidung auditiert
        assert count_audit("storno", original) == 1
        assert count_audit("korrektur_neueintrag", data["korrigierter_eintrag_id"]) == 1

    def test_zweite_freigabe_ist_409(self, client, auth_headers, auth_headers_admin):
        original = insert_entry(timestamp=lokal(TAG, 8))
        antrag = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(original, lokal(TAG, 8, 5))
        ).json()
        client.post(
            f"/api/v1/korrekturen/{antrag['id']}/freigeben",
            headers=auth_headers_admin,
            json={},
        )
        erneut = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/freigeben",
            headers=auth_headers_admin,
            json={},
        )
        assert erneut.status_code == 409

    def test_mitarbeiter_darf_nicht_freigeben(self, client, auth_headers):
        original = insert_entry(timestamp=lokal(TAG, 8))
        antrag = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(original, lokal(TAG, 8, 5))
        ).json()
        response = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/freigeben", headers=auth_headers, json={}
        )
        assert response.status_code == 403

    def test_ablehnen_braucht_begruendung(self, client, auth_headers, auth_headers_admin):
        original = insert_entry(timestamp=lokal(TAG, 8))
        antrag = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(original, lokal(TAG, 8, 5))
        ).json()
        ohne = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/ablehnen",
            headers=auth_headers_admin,
            json={"begruendung": "x"},
        )
        assert ohne.status_code == 422
        mit = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/ablehnen",
            headers=auth_headers_admin,
            json={"begruendung": "Keine nachvollziehbare Begruendung"},
        )
        assert mit.status_code == 200
        assert mit.json()["status"] == "abgelehnt"

    def test_rueckfrage_und_antwort(self, client, auth_headers, auth_headers_admin):
        original = insert_entry(timestamp=lokal(TAG, 8))
        antrag = client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(original, lokal(TAG, 8, 5))
        ).json()

        gefragt = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/rueckfrage",
            headers=auth_headers_admin,
            json={"frage": "Welche Taetigkeit wurde in der Pause ausgefuehrt?"},
        )
        assert gefragt.status_code == 200
        assert gefragt.json()["status"] == "rueckfrage"

        geantwortet = client.post(
            f"/api/v1/korrekturen/{antrag['id']}/antwort",
            headers=auth_headers,
            json={"antwort": "Kurze Unterbrechung durch Kollegen"},
        )
        assert geantwortet.status_code == 200
        assert geantwortet.json()["status"] == "offen"
        assert geantwortet.json()["antwort"].startswith("Kurze")

    def test_inbox_ist_admin_only(self, client, auth_headers, auth_headers_admin):
        assert client.get("/api/v1/korrekturen/inbox", headers=auth_headers).status_code == 403
        assert client.get("/api/v1/korrekturen/inbox", headers=auth_headers_admin).status_code == 200

    def test_inbox_zeigt_diff_und_arbzg(self, client, auth_headers, auth_headers_admin):
        # 8-16 Uhr, Pause 30 -> 25 Minuten: §4-Verstoss nach der Korrektur.
        insert_entry(typ="kommen", timestamp=lokal(TAG, 8))
        insert_entry(typ="pause_start", timestamp=lokal(TAG, 12))
        pause_ende = insert_entry(typ="pause_ende", timestamp=lokal(TAG, 12, 30))
        insert_entry(typ="gehen", timestamp=lokal(TAG, 16))
        client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json=_payload(pause_ende, lokal(TAG, 12, 25), "Pause war kuerzer"),
        )

        inbox = client.get("/api/v1/korrekturen/inbox", headers=auth_headers_admin)
        assert inbox.status_code == 200
        items = inbox.json()["items"]
        assert len(items) == 1
        assert items[0]["arbzg"]["schweregrad"] == "verstoss"
        assert items[0]["diff"][0]["alt"] != items[0]["diff"][0]["neu"]

    def test_eigene_liste_zeigt_nur_eigene(self, client, auth_headers):
        original = insert_entry(timestamp=lokal(TAG, 8))
        client.post(
            "/api/v1/korrekturen", headers=auth_headers, json=_payload(original, lokal(TAG, 8, 5))
        )
        liste = client.get("/api/v1/korrekturen", headers=auth_headers)
        assert liste.status_code == 200
        assert liste.json()["gesamt"] == 1
        assert liste.json()["items"][0]["user_id"] == str(USER_ID)
