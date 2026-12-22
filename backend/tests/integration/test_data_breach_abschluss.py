"""Massnahmen und Abschluss einer Datenpanne.

Eine Panne liess sich frueher nicht schliessen: keine Route, closes_breach
wirkte nicht (#254). Der Abschluss verlangt die Einstufung und - bei
Meldepflicht - die Behoerdenmeldung.
"""
from uuid import UUID

import pytest

from tests.integration.data_breach_support import (
    API,
    NIL,
    audit_aktionen,
    behoerde_melden,
    klassifizieren,
    kritische_panner,  # noqa: F401 — Fixture
    lesen,
    melden,
    rate_limiter_zurueck,  # noqa: F401 — Fixture (autouse)
    zeile,
)
from tests.integration.db_support import USER_ID

pytestmark = [pytest.mark.integration, pytest.mark.dsgvo, pytest.mark.critical]


# --- Massnahmen (Art. 33 Abs. 3 d) ---


class TestRemediationDocumentation:
    def test_document_remediation(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        antwort = client.post(
            f"{API}/{kennung}/remediation",
            headers=auth_headers_admin,
            json={"action": "Zugriff gesperrt", "details": "Accounts zurückgesetzt"},
        )

        assert antwort.status_code == 200, antwort.text
        assert UUID(antwort.json()["id"]) != NIL
        panne = lesen(client, auth_headers_admin, kennung)
        assert panne["status"] == "REMEDIATION_IN_PROGRESS"
        assert [(r["action"], r["details"]) for r in panne["remediation_logs"]] == [
            ("Zugriff gesperrt", "Accounts zurückgesetzt")
        ]
        assert "REMEDIATION_LOGGED" in [e["event_type"] for e in zeile(kennung)["timeline"]]
        assert audit_aktionen(kennung) == ["data_breach_reported", "data_breach_remediation"]

    def test_multiple_remediation_steps(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        ids = [
            client.post(
                f"{API}/{kennung}/remediation",
                headers=auth_headers_admin,
                json={"action": f"Schritt {nummer}", "details": "Beschreibung"},
            ).json()["id"]
            for nummer in (1, 2)
        ]

        panne = lesen(client, auth_headers_admin, kennung)
        assert [r["action"] for r in panne["remediation_logs"]] == ["Schritt 1", "Schritt 2"]
        assert len(set(ids)) == 2

    def test_remediation_can_close(self, client, auth_headers_admin, kritische_panner):
        """closes_breach wirkt - vorher nahm der Request das Feld an und verwarf es (#254)."""
        behoerde_melden(client, auth_headers_admin, kritische_panner)

        antwort = client.post(
            f"{API}/{kritische_panner}/remediation",
            headers=auth_headers_admin,
            json={"action": "Vorfall abgeschlossen", "details": "Alle Konten gesperrt", "closes_breach": True},
        )

        assert antwort.status_code == 200, antwort.text
        assert zeile(kritische_panner)["status"] == "CLOSED"
        assert "data_breach_closed" in audit_aktionen(kritische_panner)

    def test_remediation_cannot_close_without_authority(self, client, auth_headers_admin, kritische_panner):
        antwort = client.post(
            f"{API}/{kritische_panner}/remediation",
            headers=auth_headers_admin,
            json={"action": "Vorfall abgeschlossen", "details": "Alle Konten gesperrt", "closes_breach": True},
        )

        assert antwort.status_code == 409, antwort.text
        assert "AUTHORITY_NOTIFICATION_MISSING" in antwort.json()["detail"]
        assert zeile(kritische_panner)["remediation_logs"] == []
        assert zeile(kritische_panner)["status"] != "CLOSED"

    def test_remediation_after_close_keeps_closed(self, client, auth_headers_admin, kritische_panner):
        """Eine spaeter dokumentierte Massnahme oeffnet die Panne nicht erneut."""
        behoerde_melden(client, auth_headers_admin, kritische_panner)
        client.post(
            f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": "Erledigt"}
        )

        antwort = client.post(
            f"{API}/{kritische_panner}/remediation",
            headers=auth_headers_admin,
            json={"action": "Verschlüsselung aktiviert", "details": "Alle Geraete"},
        )

        assert antwort.status_code == 200, antwort.text
        assert zeile(kritische_panner)["status"] == "CLOSED"
        assert len(zeile(kritische_panner)["remediation_logs"]) == 1


# --- Abschluss ---


class TestBreachClosure:
    def test_close_breach_after_remediation(self, client, auth_headers_admin, kritische_panner):
        behoerde_melden(client, auth_headers_admin, kritische_panner)
        client.post(
            f"{API}/{kritische_panner}/remediation",
            headers=auth_headers_admin,
            json={"action": "Zugriff gesperrt", "details": "Accounts zurückgesetzt"},
        )

        antwort = client.post(
            f"{API}/{kritische_panner}/close",
            headers=auth_headers_admin,
            json={"closure_reason": "Vorfall abgeschlossen", "lessons_learned": "Verschlüsselung einschalten"},
        )

        assert antwort.status_code == 200, antwort.text
        assert antwort.json()["status"] == "CLOSED"
        assert antwort.json()["is_overdue"] is False
        ereignis = [e for e in zeile(kritische_panner)["timeline"] if e["event_type"] == "BREACH_CLOSED"]
        assert ereignis[0]["details"] == {
            "closure_reason": "Vorfall abgeschlossen",
            "lessons_learned": "Verschlüsselung einschalten",
        }
        assert audit_aktionen(kritische_panner)[-1] == "data_breach_closed"

    def test_cannot_close_without_authority(self, client, auth_headers_admin, kritische_panner):
        antwort = client.post(
            f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": "Erledigt"}
        )

        assert antwort.status_code == 409, antwort.text
        assert "AUTHORITY_NOTIFICATION_MISSING" in antwort.json()["detail"]
        assert zeile(kritische_panner)["status"] != "CLOSED"
        assert not [e for e in zeile(kritische_panner)["timeline"] if e["event_type"] == "BREACH_CLOSED"]

    def test_cannot_close_unclassified(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        antwort = client.post(f"{API}/{kennung}/close", headers=auth_headers_admin, json={"closure_reason": "Kein Risiko"})

        assert antwort.status_code == 409, antwort.text
        assert "RISK_NOT_CLASSIFIED" in antwort.json()["detail"]

    def test_close_twice_is_409(self, client, auth_headers_admin, kritische_panner):
        behoerde_melden(client, auth_headers_admin, kritische_panner)
        client.post(
            f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": "Erledigt"}
        )

        antwort = client.post(
            f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": "Erledigt"}
        )

        assert antwort.status_code == 409, antwort.text
        assert "ALREADY_CLOSED" in antwort.json()["detail"]

    def test_closed_breach_accepts_no_further_steps(self, client, auth_headers_admin, kritische_panner):
        """Nach dem Abschluss ist das Register final."""
        behoerde_melden(client, auth_headers_admin, kritische_panner)
        client.post(
            f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": "Erledigt"}
        )

        for route, koerper in (
            ("classify", {}),
            ("notify-authority", {}),
            ("notify-users", {"user_ids": [str(USER_ID)]}),
        ):
            antwort = client.post(f"{API}/{kritische_panner}/{route}", headers=auth_headers_admin, json=koerper)
            assert antwort.status_code == 409, antwort.text
            assert "ALREADY_CLOSED" in antwort.json()["detail"]

    def test_close_low_risk_without_authority(self, client, auth_headers_admin):
        """Ohne Meldepflicht ist die Behoerdenmeldung keine Voraussetzung."""
        kennung = melden(client, auth_headers_admin)["id"]
        klassifizieren(client, auth_headers_admin, kennung)

        antwort = client.post(f"{API}/{kennung}/close", headers=auth_headers_admin, json={"closure_reason": "Geringes Risiko"})

        assert antwort.status_code == 200, antwort.text
        assert zeile(kennung)["status"] == "CLOSED"

    def test_close_validation_is_422(self, client, auth_headers_admin, kritische_panner):
        behoerde_melden(client, auth_headers_admin, kritische_panner)

        for grund in ("x", "x" * 1001):
            antwort = client.post(
                f"{API}/{kritische_panner}/close", headers=auth_headers_admin, json={"closure_reason": grund}
            )
            assert antwort.status_code == 422, antwort.text
        assert zeile(kritische_panner)["status"] != "CLOSED"
