"""Team-Matrix (MS3): Status, Fehlbuchungen, Abwesenheit, Export-Sperre."""
from datetime import date, timedelta

import pytest

from tests.integration.db_support import USER_ID
from tests.integration.ms3_support import insert_entry, lokal

pytestmark = pytest.mark.integration

MONTAG = date(2026, 1, 5)
SONNTAG = date(2026, 1, 11)
JAHR = 2026


def _matrix(client, headers, von=MONTAG, bis=SONNTAG):
    return client.get(
        "/api/v1/kalender/matrix",
        headers=headers,
        params={"von_datum": von.isoformat(), "bis_datum": bis.isoformat()},
    )


def _konto_eroeffnen(client, admin_headers, jahr: int = JAHR) -> None:
    """Erstellt ein Urlaubskonto für den Test-User."""
    anlage = client.post(
        "/api/v1/urlaubskonten",
        headers=admin_headers,
        json={"user_id": str(USER_ID), "jahr": jahr, "jahresanspruch_tage": 30},
    )
    assert anlage.status_code == 201, anlage.text


class TestZugriff:
    def test_mitarbeiter_darf_matrix_nicht_sehen(self, client, auth_headers):
        assert _matrix(client, auth_headers).status_code == 403

    def test_zeitraum_ueber_92_tage_ist_422(self, client, auth_headers_admin):
        response = _matrix(
            client, auth_headers_admin, von=MONTAG, bis=MONTAG + timedelta(days=93)
        )
        assert response.status_code == 422

    def test_bis_vor_von_ist_422(self, client, auth_headers_admin):
        response = _matrix(client, auth_headers_admin, von=SONNTAG, bis=MONTAG)
        assert response.status_code == 422


class TestStatus:
    def test_status_je_tag(self, client, auth_headers, auth_headers_admin):
        # Montag: vollstaendige Schicht 8-16 Uhr mit 30 Min Pause
        insert_entry(typ="kommen", timestamp=lokal(MONTAG, 8))
        insert_entry(typ="pause_start", timestamp=lokal(MONTAG, 12))
        insert_entry(typ="pause_ende", timestamp=lokal(MONTAG, 12, 30))
        insert_entry(typ="gehen", timestamp=lokal(MONTAG, 16))
        # Mittwoch: offene Schicht (nur kommen)
        insert_entry(typ="kommen", timestamp=lokal(MONTAG + timedelta(days=2), 8))

        response = _matrix(client, auth_headers_admin)
        assert response.status_code == 200, response.text
        data = response.json()
        assert len(data["tage"]) == 7
        assert data["tage"][5]["ist_wochenende"] is True

        zeile = next(m for m in data["mitarbeiter"] if m["id"] == str(USER_ID))
        assert zeile["tage"][MONTAG.isoformat()]["status"] == "vollstaendig"
        assert zeile["tage"][MONTAG.isoformat()]["netto_stunden"] == 7.5
        # Dienstag: nichts gebucht -> Fehlbuchung
        assert zeile["tage"][(MONTAG + timedelta(days=1)).isoformat()]["status"] == "fehlt"
        # Mittwoch: kommen ohne gehen -> offen
        assert zeile["tage"][(MONTAG + timedelta(days=2)).isoformat()]["status"] == "offen"
        # Wochenende bleibt frei, nicht Fehlbuchung
        assert zeile["tage"][SONNTAG.isoformat()]["status"] == "frei"

    def test_genehmigter_urlaub_ist_abwesend(self, client, auth_headers, auth_headers_admin):
        _konto_eroeffnen(client, auth_headers_admin)
        antrag = client.post(
            "/api/v1/antraege",
            headers=auth_headers,
            json={
                "typ": "urlaub",
                "von_datum": (MONTAG + timedelta(days=1)).isoformat(),
                "bis_datum": (MONTAG + timedelta(days=1)).isoformat(),
                "grund": "Testurlaub",
            },
        )
        assert antrag.status_code == 201, antrag.text
        genehmigt = client.patch(
            f"/api/v1/antraege/{antrag.json()['id']}/approve",
            headers=auth_headers_admin,
            json={"status": "genehmigt"},
        )
        assert genehmigt.status_code == 200, genehmigt.text

        response = _matrix(client, auth_headers_admin)
        zeile = next(m for m in response.json()["mitarbeiter"] if m["id"] == str(USER_ID))
        zelle = zeile["tage"][(MONTAG + timedelta(days=1)).isoformat()]
        assert zelle["status"] == "abwesend"
        assert zelle["fehlbuchungen"] == []

    def test_offener_korrekturantrag_sperrt_export(self, client, auth_headers, auth_headers_admin):
        entry_id = insert_entry(typ="kommen", timestamp=lokal(MONTAG, 8))
        antrag = client.post(
            "/api/v1/korrekturen",
            headers=auth_headers,
            json={
                "zeiteintrag_id": str(entry_id),
                "feld": "timestamp",
                "neuer_wert": lokal(MONTAG, 8, 5).isoformat(),
                "grund": "Stempel zu frueh gedrueckt",
            },
        )
        assert antrag.status_code == 201, antrag.text

        response = _matrix(client, auth_headers_admin)
        zeile = next(m for m in response.json()["mitarbeiter"] if m["id"] == str(USER_ID))
        zelle = zeile["tage"][MONTAG.isoformat()]
        assert zelle["export_gesperrt"] is True
        assert zelle["korrektur_offen"] == 1
        assert "Korrekturantrag" in zelle["export_sperre_grund"]

    def test_legende_enthaelt_alle_status_werte(self, client, auth_headers_admin):
        response = _matrix(client, auth_headers_admin)
        legende = response.json()["legende"]
        assert {
            "vollstaendig",
            "offen",
            "unvollstaendig",
            "arbzg",
            "fehlt",
            "abwesend",
            "frei",
            "zukunft",
        } <= set(legende)
        assert legende["fehlt"]["ton"] == "rot"
