"""Kolonnen API against the contract the router lives (app/routers/kolonnen.py).

The file of #302 was written against an API that never existed: an async
client fixture, PUT, a field named aktiv, members under /mitglieder, 400 for
a duplicate name. The router answers PATCH, is_active, /members, 409. Every
write is read a second time, from the table or the audit log.

A plain employee sees the kolonnen they belong to or lead, nothing else; the
admin sees the whole tenant.
"""
import uuid

import pytest

from tests.integration.db_support import (
    ADMIN_ID,
    OTHER_TENANT_ID,
    OTHER_USER_ID,
    TENANT_ID,
    USER_ID,
)
from tests.integration.s302_support import dauer_von, lesen
from tests.integration.stempel_support import (
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    audit_zeilen,
)
from tests.integration.wave11_support import FREMD_PERSON_ID, fremde_person_anlegen, run

pytestmark = pytest.mark.integration

KOLONNEN = "/api/v1/kolonnen"


def anlegen(client, auth_headers_admin, name="Kolonne West", **zusatz) -> dict:
    response = client.post(KOLONNEN, headers=auth_headers_admin, json={"name": name, **zusatz})
    assert response.status_code == 201, response.text
    return response.json()


def mitglied_werden(client, auth_headers_admin, kolonne_id, user_id) -> None:
    response = client.post(
        f"{KOLONNEN}/{kolonne_id}/members", headers=auth_headers_admin, json={"user_id": str(user_id)}
    )
    assert response.status_code == 201, response.text


def zeile(kolonne_id) -> tuple:
    """What the table kept of a kolonne: name and is_active."""
    return lesen("SELECT name, is_active FROM kolonnen WHERE id = %s", (str(kolonne_id),))[0]


def eigene_kolonnen() -> list[tuple]:
    return lesen("SELECT id FROM kolonnen WHERE tenant_id = %s", (str(TENANT_ID),))


class TestKolonnenCRUD:
    """Create, read, update and soft delete of kolonnen."""

    def test_create_kolonne(self, client, auth_headers_admin):
        data = anlegen(client, auth_headers_admin, beschreibung="Dachdeckerei")

        assert data["name"] == "Kolonne West"
        assert data["is_active"] is True
        assert zeile(data["id"]) == ("Kolonne West", True)
        audit = audit_zeilen("create_kolonne", data["id"])
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["alt_wert"] is None
        assert audit[0]["neuer_wert"] == {"name": "Kolonne West", "kolonnenfuehrer_id": None}

    def test_user_cannot_create_kolonne(self, client, auth_headers):
        response = client.post(KOLONNEN, headers=auth_headers, json={"name": "Kolonne Nord"})

        assert response.status_code == 403
        assert eigene_kolonnen() == []

    def test_get_all_kolonnen(self, client, auth_headers_admin, auth_headers):
        eigene = anlegen(client, auth_headers_admin, "Kolonne West")["id"]
        andere = anlegen(client, auth_headers_admin, "Kolonne Ost")["id"]
        mitglied_werden(client, auth_headers_admin, eigene, USER_ID)

        response = client.get(KOLONNEN, headers=auth_headers_admin)
        assert response.status_code == 200
        assert {k["id"] for k in response.json()} == {eigene, andere}

        # the plain employee belongs to one kolonne and sees exactly that one
        sichtbar = client.get(KOLONNEN, headers=auth_headers)
        assert sichtbar.status_code == 200
        assert [k["id"] for k in sichtbar.json()] == [eigene]

    def test_get_single_kolonne(self, client, auth_headers_admin, auth_headers):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]

        # outside the kolonne there is nothing to read
        verweigert = client.get(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers)
        assert verweigert.status_code == 403

        mitglied_werden(client, auth_headers_admin, kolonne_id, USER_ID)
        response = client.get(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["name"] == "Kolonne West"
        assert [m["user_id"] for m in response.json()["mitglieder"]] == [str(USER_ID)]

    def test_update_kolonne(self, client, auth_headers_admin):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]

        # the router has PATCH only
        put = client.put(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers_admin, json={"name": "Kolonne B"})
        assert put.status_code == 405

        response = client.patch(
            f"{KOLONNEN}/{kolonne_id}",
            headers=auth_headers_admin,
            json={"name": "Kolonne B", "beschreibung": "Updated"},
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Kolonne B"
        assert response.json()["beschreibung"] == "Updated"
        assert zeile(kolonne_id) == ("Kolonne B", True)
        audit = audit_zeilen("update_kolonne", kolonne_id)
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["alt_wert"]["name"] == "Kolonne West"
        assert audit[0]["neuer_wert"]["name"] == "Kolonne B"

    def test_delete_kolonne(self, client, auth_headers_admin):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]

        assert client.delete(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers_admin).status_code == 204

        # soft delete: the row stays, deactivated
        assert zeile(kolonne_id) == ("Kolonne West", False)
        response = client.get(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers_admin)
        assert response.status_code == 200
        assert response.json()["is_active"] is False
        aktiv = client.get(KOLONNEN, headers=auth_headers_admin, params={"is_active": "true"})
        assert aktiv.status_code == 200
        assert aktiv.json() == []
        audit = audit_zeilen("deactivate_kolonne", kolonne_id)
        assert [(z["user_id"], z["alt_wert"], z["neuer_wert"]) for z in audit] == [
            (str(ADMIN_ID), {"is_active": True}, {"is_active": False})
        ]

    def test_duplicate_kolonne_name_rejected(self, client, auth_headers_admin):
        anlegen(client, auth_headers_admin)

        response = client.post(KOLONNEN, headers=auth_headers_admin, json={"name": "Kolonne West"})

        assert response.status_code == 409
        assert len(eigene_kolonnen()) == 1
        assert len(lesen("SELECT entitaet_id FROM audit_log WHERE aktion = 'create_kolonne'")) == 1


class TestKolonneMitglieder:
    """Memberships under /members (table kolonne_mitglied)."""

    def test_add_mitglied_to_kolonne(self, client, auth_headers_admin):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]

        response = client.post(
            f"{KOLONNEN}/{kolonne_id}/members",
            headers=auth_headers_admin,
            json={"user_id": str(OTHER_USER_ID)},
        )

        assert response.status_code == 201
        assert response.json()["user_id"] == str(OTHER_USER_ID)
        assert response.json()["rolle"] == "mitglied"
        assert response.json()["ist_haupt"] is False
        assert lesen(
            "SELECT rolle, ist_haupt FROM kolonne_mitglied WHERE kolonne_id = %s AND user_id = %s",
            (str(kolonne_id), str(OTHER_USER_ID)),
        ) == [("mitglied", False)]
        audit = audit_zeilen("add_kolonne_member", response.json()["id"])
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["neuer_wert"] == {
            "kolonne_id": str(kolonne_id),
            "user_id": str(OTHER_USER_ID),
            "rolle": "mitglied",
            "ist_haupt": False,
        }

    def test_remove_mitglied_from_kolonne(self, client, auth_headers_admin):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]
        mitglied_werden(client, auth_headers_admin, kolonne_id, OTHER_USER_ID)
        mitglied_id = lesen(
            "SELECT id FROM kolonne_mitglied WHERE kolonne_id = %s", (str(kolonne_id),)
        )[0][0]

        assert (
            client.delete(
                f"{KOLONNEN}/{kolonne_id}/members/{OTHER_USER_ID}", headers=auth_headers_admin
            ).status_code
            == 204
        )

        assert lesen("SELECT id FROM kolonne_mitglied WHERE kolonne_id = %s", (str(kolonne_id),)) == []
        assert client.get(f"{KOLONNEN}/{kolonne_id}/members", headers=auth_headers_admin).json() == []
        # a second removal finds nothing
        erneut = client.delete(f"{KOLONNEN}/{kolonne_id}/members/{OTHER_USER_ID}", headers=auth_headers_admin)
        assert erneut.status_code == 404
        audit = audit_zeilen("remove_kolonne_member", mitglied_id)
        assert len(audit) == 1
        assert audit[0]["alt_wert"]["user_id"] == str(OTHER_USER_ID)

    def test_get_kolonne_mitglieder(self, client, auth_headers_admin):
        kolonne_id = anlegen(client, auth_headers_admin)["id"]
        for user_id in (USER_ID, OTHER_USER_ID):
            mitglied_werden(client, auth_headers_admin, kolonne_id, user_id)

        response = client.get(f"{KOLONNEN}/{kolonne_id}/members", headers=auth_headers_admin)
        assert response.status_code == 200
        assert {m["user_id"] for m in response.json()} == {str(USER_ID), str(OTHER_USER_ID)}

        # the single kolonne carries the same members
        einzel = client.get(f"{KOLONNEN}/{kolonne_id}", headers=auth_headers_admin)
        assert {m["user_id"] for m in einzel.json()["mitglieder"]} == {str(USER_ID), str(OTHER_USER_ID)}


class TestMultiTenantKolonnen:
    """Kolonnen of another tenant do not exist for this one."""

    def test_user_sees_only_own_tenant_kolonnen(self, client, auth_headers_admin):
        eigene = anlegen(client, auth_headers_admin)["id"]
        # the same name is free in the other tenant
        fremde = uuid.uuid4()
        run(
            "INSERT INTO kolonnen (id, tenant_id, name) VALUES (%s, %s, 'Kolonne West')",
            [(str(fremde), str(OTHER_TENANT_ID))],
        )

        response = client.get(KOLONNEN, headers=auth_headers_admin)
        assert response.status_code == 200
        assert [k["id"] for k in response.json()] == [eigene]
        assert client.get(f"{KOLONNEN}/{fremde}", headers=auth_headers_admin).status_code == 404
        assert client.delete(f"{KOLONNEN}/{fremde}", headers=auth_headers_admin).status_code == 404
        assert len(lesen("SELECT id FROM kolonnen WHERE id = %s", (str(fremde),))) == 1

    def test_cannot_add_user_from_other_tenant(self, client, auth_headers_admin):
        fremde_person_anlegen()
        kolonne_id = anlegen(client, auth_headers_admin)["id"]

        response = client.post(
            f"{KOLONNEN}/{kolonne_id}/members",
            headers=auth_headers_admin,
            json={"user_id": str(FREMD_PERSON_ID)},
        )

        assert response.status_code == 400
        assert lesen("SELECT id FROM kolonne_mitglied WHERE kolonne_id = %s", (str(kolonne_id),)) == []


class TestKolonnenValidation:
    """The schema and the tenant check refuse what has no place in the table."""

    @pytest.mark.parametrize("name", ["", "   "])
    def test_empty_name_rejected(self, client, auth_headers_admin, name):
        response = client.post(KOLONNEN, headers=auth_headers_admin, json={"name": name})

        assert response.status_code == 422, response.text
        assert [fehler["loc"] for fehler in response.json()["detail"]] == [["body", "name"]]
        assert eigene_kolonnen() == []

    def test_invalid_leiter_id_rejected(self, client, auth_headers_admin):
        fremde_person_anlegen()

        # an unknown id and an employee of another tenant read the same
        for kennung in (uuid.uuid4(), FREMD_PERSON_ID):
            response = client.post(
                KOLONNEN,
                headers=auth_headers_admin,
                json={"name": "Kolonne West", "kolonnenführer_id": str(kennung)},
            )
            assert response.status_code == 400
            assert response.json()["detail"] == "kolonnenführer_id references no employee in this tenant"
        assert eigene_kolonnen() == []


class TestKolonnenPerformance:
    def test_list_kolonnen_performance(self, client, auth_headers_admin):
        for nr in range(20):
            anlegen(client, auth_headers_admin, f"Kolonne {nr}")

        def aufruf():
            assert client.get(KOLONNEN, headers=auth_headers_admin).status_code == 200

        dauer = dauer_von(aufruf)
        print(f"\nlist kolonnen, slowest of 5: {dauer * 1000:.1f} ms")
        assert dauer < 0.3, f"List kolonnen too slow: {dauer:.3f}s"
