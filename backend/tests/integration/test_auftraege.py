"""Auftraege API against the contract the router lives (app/routers/auftraege.py).

The file of #302 expected routes that never existed: PUT, /close, /hours,
/team, and 400 for an inverted date range. The router has PATCH, /status, an
honest 501 on /stats; the team of an order is the membership of its kolonne;
the schema refuses with 422. Every write is read a second time, from the
table or the audit log.
"""
import uuid

import pytest

from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, OTHER_USER_ID, TENANT_ID, USER_ID
from tests.integration.s302_support import dauer_von, lesen
from tests.integration.stempel_support import (
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    audit_zeilen,
)
from tests.integration.wave11_support import run

pytestmark = pytest.mark.integration

AUFTRAEGE = "/api/v1/auftraege"
KOLONNEN = "/api/v1/kolonnen"


def anlegen(client, auth_headers_admin, name="Baustelle Nord", **zusatz) -> dict:
    response = client.post(
        AUFTRAEGE, headers=auth_headers_admin, json={"name": name, "kunde": "Bauherr Meier", **zusatz}
    )
    assert response.status_code == 201, response.text
    return response.json()


def zeile(auftrag_id) -> tuple:
    """What the table kept of an order: name, status and is_active."""
    return lesen(
        "SELECT name, status, is_active FROM auftraege WHERE id = %s", (str(auftrag_id),)
    )[0]


def ids(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [auftrag["id"] for auftrag in response.json()]


def eigene_auftraege() -> list[tuple]:
    return lesen("SELECT id FROM auftraege WHERE tenant_id = %s", (str(TENANT_ID),))


def status_setzen(client, auth_headers_admin, auftrag_id, new_status):
    return client.patch(
        f"{AUFTRAEGE}/{auftrag_id}/status", headers=auth_headers_admin, params={"new_status": new_status}
    )


class TestAuftraegeCRUD:
    """Create, read, update and close of orders."""

    def test_create_auftrag(self, client, auth_headers_admin):
        data = anlegen(client, auth_headers_admin)

        assert data["name"] == "Baustelle Nord"
        assert data["kunde"] == "Bauherr Meier"
        assert data["status"] == "aktiv"
        assert zeile(data["id"]) == ("Baustelle Nord", "aktiv", True)
        audit = audit_zeilen("create_auftrag", data["id"])
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["neuer_wert"]["status"] == "aktiv"

    def test_user_cannot_create_auftrag(self, client, auth_headers):
        response = client.post(AUFTRAEGE, headers=auth_headers, json={"name": "Baustelle Nord"})

        assert response.status_code == 403
        assert eigene_auftraege() == []

    def test_get_all_auftraege(self, client, auth_headers_admin):
        nord = anlegen(client, auth_headers_admin, "Baustelle Nord")["id"]
        sued = anlegen(client, auth_headers_admin, "Baustelle Süd")["id"]

        assert sorted(ids(client.get(AUFTRAEGE, headers=auth_headers_admin))) == sorted([nord, sued])

    def test_get_active_auftraege_only(self, client, auth_headers_admin):
        offen = anlegen(client, auth_headers_admin, "Baustelle Nord")["id"]
        geschlossen = anlegen(client, auth_headers_admin, "Baustelle Süd")["id"]
        assert status_setzen(client, auth_headers_admin, geschlossen, "abgeschlossen").status_code == 200

        # the router filters by status_filter
        aktiv = client.get(AUFTRAEGE, headers=auth_headers_admin, params={"status_filter": "aktiv"})
        assert ids(aktiv) == [offen]
        fertig = client.get(AUFTRAEGE, headers=auth_headers_admin, params={"status_filter": "abgeschlossen"})
        assert ids(fertig) == [geschlossen]
        ungueltig = client.get(AUFTRAEGE, headers=auth_headers_admin, params={"status_filter": "offen"})
        assert ungueltig.status_code == 422

    def test_get_single_auftrag(self, client, auth_headers_admin):
        auftrag_id = anlegen(client, auth_headers_admin)["id"]

        response = client.get(f"{AUFTRAEGE}/{auftrag_id}", headers=auth_headers_admin)

        assert response.status_code == 200
        assert response.json()["id"] == auftrag_id
        assert response.json()["name"] == "Baustelle Nord"
        assert response.json()["kunde"] == "Bauherr Meier"

    def test_update_auftrag(self, client, auth_headers_admin):
        auftrag_id = anlegen(client, auth_headers_admin)["id"]

        # the router has PATCH only, and the status has its own route
        put = client.put(f"{AUFTRAEGE}/{auftrag_id}", headers=auth_headers_admin, json={"name": "Baustelle West"})
        assert put.status_code == 405

        response = client.patch(f"{AUFTRAEGE}/{auftrag_id}", headers=auth_headers_admin, json={"name": "Baustelle West"})
        assert response.status_code == 200
        assert response.json()["name"] == "Baustelle West"
        assert response.json()["status"] == "aktiv"
        assert zeile(auftrag_id) == ("Baustelle West", "aktiv", True)
        audit = audit_zeilen("update_auftrag", auftrag_id)
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["alt_wert"]["name"] == "Baustelle Nord"
        assert audit[0]["neuer_wert"]["name"] == "Baustelle West"

    def test_close_auftrag(self, client, auth_headers_admin):
        auftrag_id = anlegen(client, auth_headers_admin)["id"]

        # there is no /close; the status is set where the router takes it
        assert client.post(f"{AUFTRAEGE}/{auftrag_id}/close", headers=auth_headers_admin).status_code == 404
        assert status_setzen(client, auth_headers_admin, auftrag_id, "erledigt").status_code == 422
        assert zeile(auftrag_id) == ("Baustelle Nord", "aktiv", True)

        response = status_setzen(client, auth_headers_admin, auftrag_id, "abgeschlossen")
        assert response.status_code == 200
        assert response.json()["status"] == "abgeschlossen"
        assert zeile(auftrag_id) == ("Baustelle Nord", "abgeschlossen", True)
        assert audit_zeilen("update_auftrag_status", auftrag_id) == [
            {"user_id": str(ADMIN_ID), "alt_wert": {"status": "aktiv"}, "neuer_wert": {"status": "abgeschlossen"}}
        ]
        assert ids(client.get(AUFTRAEGE, headers=auth_headers_admin, params={"status_filter": "aktiv"})) == []


class TestAuftragStatistics:
    """What the router says about hours and team - honestly."""

    def test_get_auftrag_hours(self, client, auth_headers_admin):
        auftrag_id = anlegen(client, auth_headers_admin)["id"]

        # no /hours; /stats refuses with numbers it does not have
        assert client.get(f"{AUFTRAEGE}/{auftrag_id}/hours", headers=auth_headers_admin).status_code == 404
        stats = client.get(f"{AUFTRAEGE}/{auftrag_id}/stats", headers=auth_headers_admin)
        assert stats.status_code == 501
        assert stats.json()["detail"].startswith("Auftrags-Statistiken erfordern auftragsbezogene Ist-Stunden")

    def test_get_auftrag_team_members(self, client, auth_headers_admin):
        kolonne = client.post(KOLONNEN, headers=auth_headers_admin, json={"name": "Kolonne West"})
        assert kolonne.status_code == 201, kolonne.text
        kolonne_id = kolonne.json()["id"]
        for user_id in (USER_ID, OTHER_USER_ID):
            mitglied = client.post(
                f"{KOLONNEN}/{kolonne_id}/members", headers=auth_headers_admin, json={"user_id": str(user_id)}
            )
            assert mitglied.status_code == 201, mitglied.text
        auftrag_id = anlegen(client, auth_headers_admin, kolonne_id=str(kolonne_id))["id"]

        # no /team; the team of an order is the membership of its kolonne
        assert client.get(f"{AUFTRAEGE}/{auftrag_id}/team", headers=auth_headers_admin).status_code == 404
        assert client.get(f"{AUFTRAEGE}/{auftrag_id}", headers=auth_headers_admin).json()["kolonne_id"] == str(kolonne_id)
        team = client.get(f"{KOLONNEN}/{kolonne_id}/members", headers=auth_headers_admin)
        assert team.status_code == 200
        assert {m["user_id"] for m in team.json()} == {str(USER_ID), str(OTHER_USER_ID)}


class TestMultiTenantAuftraege:
    """Orders of another tenant do not exist for this one."""

    def test_user_sees_only_own_tenant_auftraege(self, client, auth_headers_admin):
        eigene = anlegen(client, auth_headers_admin)["id"]
        fremde = uuid.uuid4()
        run(
            "INSERT INTO auftraege (id, tenant_id, name) VALUES (%s, %s, 'Baustelle Nord')",
            [(str(fremde), str(OTHER_TENANT_ID))],
        )

        assert ids(client.get(AUFTRAEGE, headers=auth_headers_admin)) == [eigene]
        assert client.get(f"{AUFTRAEGE}/{fremde}", headers=auth_headers_admin).status_code == 404
        assert client.delete(f"{AUFTRAEGE}/{fremde}", headers=auth_headers_admin).status_code == 404
        assert status_setzen(client, auth_headers_admin, fremde, "abgeschlossen").status_code == 404
        assert len(lesen("SELECT id, status FROM auftraege WHERE id = %s", (str(fremde),))) == 1


class TestAuftraegeValidation:
    """The schema refuses what has no place in the table."""

    @pytest.mark.parametrize("name", ["", "   "])
    def test_empty_name_rejected(self, client, auth_headers_admin, name):
        response = client.post(AUFTRAEGE, headers=auth_headers_admin, json={"name": name, "kunde": "Bauherr Meier"})

        assert response.status_code == 422, response.text
        assert [fehler["loc"] for fehler in response.json()["detail"]] == [["body", "name"]]
        assert eigene_auftraege() == []

    def test_invalid_date_range_rejected(self, client, auth_headers_admin):
        response = client.post(
            AUFTRAEGE,
            headers=auth_headers_admin,
            json={"name": "Baustelle Nord", "start_datum": "2026-03-10", "ende_datum": "2026-03-01"},
        )

        assert response.status_code == 422, response.text
        assert eigene_auftraege() == []

        # the same dates the other way round are an order
        in_reihenfolge = anlegen(
            client, auth_headers_admin, start_datum="2026-03-01", ende_datum="2026-03-10"
        )
        assert in_reihenfolge["start_datum"] == "2026-03-01"
        assert in_reihenfolge["ende_datum"] == "2026-03-10"


class TestAuftraegePerformance:
    def test_list_auftraege_performance(self, client, auth_headers_admin):
        for nr in range(20):
            anlegen(client, auth_headers_admin, f"Baustelle {nr}")

        def aufruf():
            assert client.get(AUFTRAEGE, headers=auth_headers_admin).status_code == 200

        dauer = dauer_von(aufruf)
        print(f"\nlist auftraege, slowest of 5: {dauer * 1000:.1f} ms")
        assert dauer < 0.3, f"List auftraege too slow: {dauer:.3f}s"
