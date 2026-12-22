"""DSGVO against the routes that exist (app/routers/gdpr.py, gdpr_deletion.py).

The file of #302 was written against /dsgvo/*, /user/profile, /user/settings
and /auth/register - none of them exists, and half of the bodies were empty.
What the product has: a synchronous export under /gdpr, deletion requests
over resource routes, alert preferences, the backoffice's employee route.
The running GDPR tests cover the deletion service; these go the HTTP way.
Fourteen old tests were duplicates or empty bodies - SPEC_WALL.md names the
test that runs instead of each.
"""
import pytest

from tests.integration import wave11_support
from tests.integration.db_support import ADMIN_ID, OTHER_USER_ID, TENANT_ID, USER_ID
from tests.integration.s302_support import EMAIL, konto_anlegen, lesen
from tests.integration.stempel_support import (
    rate_limiter_zurueck,  # noqa: F401 - fixture, autouse
    audit_zeilen,
    token,
)

pytestmark = pytest.mark.integration

GDPR = "/api/v1/gdpr"
LOESCHEN = f"{GDPR}/deletion-requests"
MITARBEITER = "/api/v1/mitarbeiter"
PREFERENCES = "/api/v1/notifications/preferences"
GRUND = "Meine Daten sollen nach Art. 17 DSGVO geloescht werden"
ABGESCHALTET = {"notify_target_reached": False, "notify_arbzg_warning": False, "notify_forgot_clockout": False}


def loeschantrag(client, headers) -> dict:
    response = client.post(LOESCHEN, headers=headers, json={"reason": GRUND})
    assert response.status_code == 201, response.text
    return response.json()


def antrag_zeile(antrag_id) -> tuple:
    """Status, whose request it is, and whether it was executed."""
    status, user_id, ausgefuehrt = lesen(
        "SELECT status, user_id, executed_at IS NOT NULL FROM deletion_requests WHERE id = %s",
        (antrag_id,),
    )[0]
    return status, str(user_id), ausgefuehrt


def abteilung() -> list[tuple]:
    return lesen("SELECT abteilung FROM mitarbeiter WHERE id = %s", (str(USER_ID),))


def wahl(client, headers) -> dict:
    """The employee's alert choices as the API states them."""
    return {name: wert for name, wert in client.get(PREFERENCES, headers=headers).json().items() if name in ABGESCHALTET}


class TestDSGVOAuskunftsrecht:
    def test_export_includes_metadata(self, client, auth_headers):
        response = client.get(f"{GDPR}/export-my-data", headers=auth_headers)

        assert response.status_code == 200, response.text
        assert response.headers["X-Export-Format"] == "json"
        assert response.headers["X-Export-Date"].endswith("Z")
        assert "attachment" in response.headers["Content-Disposition"]
        data = response.json()
        assert data["export_format"] == "json"
        assert data["user_id"] == str(USER_ID)
        assert data["tenant_id"] == str(TENANT_ID)
        assert data["export_timestamp"]
        assert data["stammdaten"]["email"] == "test.user@testbetrieb.de"

    def test_data_access_is_logged(self, client, auth_headers):
        response = client.get(f"{GDPR}/export-my-data", headers=auth_headers)
        auswahl = client.get(
            f"{GDPR}/export-my-data/custom",
            headers=auth_headers,
            params={"format": "csv", "categories": "stammdaten,zeiterfassung", "date_from": "2026-03-01"},
        )

        assert response.status_code == 200, response.text
        assert auswahl.status_code == 200, auswahl.text
        # the export is the one call that reads everything: it belongs in the audit trail
        assert audit_zeilen("gdpr_export_requested", USER_ID) == [
            {"user_id": str(USER_ID), "alt_wert": None, "neuer_wert": {"format": "json"}}
        ]
        assert audit_zeilen("gdpr_export_custom", USER_ID) == [
            {
                "user_id": str(USER_ID),
                "alt_wert": None,
                "neuer_wert": {"format": "csv", "categories": "stammdaten,zeiterfassung", "date_from": "2026-03-01", "date_to": None},
            }
        ]


class TestDSGVOLoeschrecht:
    def test_user_can_request_deletion(self, client, auth_headers):
        data = loeschantrag(client, auth_headers)

        assert data["status"] == "pending"
        assert data["user_id"] == str(USER_ID)
        assert data["tenant_id"] == str(TENANT_ID)
        assert data["requested_reason"] == GRUND
        assert antrag_zeile(data["id"]) == ("pending", str(USER_ID), False)
        # the reason belongs to the request (Art. 17), anonymous callers get nothing
        zu_kurz = client.post(LOESCHEN, headers=auth_headers, json={"reason": "weg"})
        assert zu_kurz.status_code == 422
        assert client.post(LOESCHEN, json={"reason": GRUND}).status_code == 401

    def test_deletion_creates_audit_log(self, client, auth_headers):
        data = loeschantrag(client, auth_headers)

        assert audit_zeilen("deletion_request_created", data["id"]) == [
            {"user_id": str(USER_ID), "alt_wert": None, "neuer_wert": {"requested_reason": GRUND, "status": "pending"}}
        ]

    def test_deletion_pseudonymizes(self, client, auth_headers_admin):
        eigene = token(OTHER_USER_ID, email="test.other@testbetrieb.de")
        wave11_support.stempel(
            {"stempel": "2026-03-02T08:00:00+01:00", "user": OTHER_USER_ID},
            {"stempel": "2026-03-02T16:00:00+01:00", "user": OTHER_USER_ID},
        )
        antrag_id = loeschantrag(client, eigene)["id"]

        response = client.post(f"{LOESCHEN}/{antrag_id}/approve", headers=auth_headers_admin)

        assert response.status_code == 200, response.text
        assert response.json()["user_id"] == str(OTHER_USER_ID)
        assert antrag_zeile(antrag_id) == ("approved", str(OTHER_USER_ID), True)
        # the account stays for the books, without a person in it
        email, name, aktiv = lesen("SELECT email, name, is_active FROM mitarbeiter WHERE id = %s", (str(OTHER_USER_ID),))[0]
        assert email.startswith("gelöscht_") and email.endswith("@anonymisiert.local")
        assert name.startswith("Gelöschter Mitarbeiter")
        assert aktiv is False
        # the time entries stay: HGB §257 keeps them for ten years
        assert len(lesen("SELECT id FROM zeiteintrag WHERE user_id = %s", (str(OTHER_USER_ID),))) == 2
        assert audit_zeilen("deletion_approved", antrag_id)[0]["user_id"] == str(ADMIN_ID)
        # a decided request is not decided twice
        erneut = client.post(f"{LOESCHEN}/{antrag_id}/approve", headers=auth_headers_admin)
        assert erneut.status_code == 409


class TestDSGVOWiderspruchsrecht:
    def test_user_can_opt_out_of_notifications(self, client, auth_headers):
        response = client.put(PREFERENCES, headers=auth_headers, json=ABGESCHALTET)

        assert response.status_code == 200, response.text
        assert wahl(client, auth_headers) == ABGESCHALTET
        assert lesen(
            "SELECT notify_target_reached, notify_arbzg_warning, notify_forgot_clockout FROM mitarbeiter WHERE id = %s",
            (str(USER_ID),),
        ) == [(False, False, False)]

        # one alert back on changes nothing else
        wieder = client.put(PREFERENCES, headers=auth_headers, json={"notify_target_reached": True})
        assert wieder.status_code == 200
        assert wahl(client, auth_headers) == {**ABGESCHALTET, "notify_target_reached": True}


class TestDSGVOBerichtigungsrecht:
    """The backoffice corrects master data; the employee asks, not edits."""

    def test_backoffice_corrects_employee_data(self, client, auth_headers, auth_headers_admin):
        vorher = abteilung()
        verweigert = client.patch(f"{MITARBEITER}/{USER_ID}", headers=auth_headers, json={"abteilung": "Bau"})
        assert verweigert.status_code == 403
        assert abteilung() == vorher

        response = client.patch(f"{MITARBEITER}/{USER_ID}", headers=auth_headers_admin, json={"abteilung": "Bau"})

        assert response.status_code == 200, response.text
        assert response.json()["abteilung"] == "Bau"
        assert abteilung() == [("Bau",)]

    def test_correction_creates_audit_log(self, client, auth_headers_admin):
        response = client.patch(f"{MITARBEITER}/{USER_ID}", headers=auth_headers_admin, json={"abteilung": "Bau"})

        assert response.status_code == 200, response.text
        audit = audit_zeilen("update_mitarbeiter", USER_ID)
        assert len(audit) == 1
        assert audit[0]["user_id"] == str(ADMIN_ID)
        assert audit[0]["alt_wert"]["abteilung"] is None
        assert audit[0]["neuer_wert"]["abteilung"] == "Bau"


class TestDSGVODataMinimization:
    def test_optional_fields_are_truly_optional(self, client, auth_headers_admin):
        data = konto_anlegen(client, auth_headers_admin)

        # five fields make an account, and the answer carries no secret
        assert "password" not in data and "password_hash" not in data
        assert lesen(
            "SELECT telefon, personalnummer, abteilung, email_privat, eintrittsdatum FROM mitarbeiter WHERE id = %s",
            (data["id"],),
        ) == [(None, None, None, None, None)]


class TestDSGVORetention:
    def test_retention_period_configurable_per_tenant(self, client, auth_headers_admin):
        # the books keep their statutory ten years; the retention of location data is the tenant's call
        response = client.put(
            "/api/v1/settings/gps", headers=auth_headers_admin, json={"gps_addon_aktiv": True, "gps_retention_days": 30}
        )

        assert response.status_code == 200, response.text
        assert response.json()["gps_retention_days"] == 30
        assert lesen("SELECT gps_retention_days FROM tenant_settings WHERE tenant_id = %s", (str(TENANT_ID),)) == [(30,)]
        zu_kurz = client.put(
            "/api/v1/settings/gps", headers=auth_headers_admin, json={"gps_addon_aktiv": True, "gps_retention_days": 6}
        )
        assert zu_kurz.status_code == 422
