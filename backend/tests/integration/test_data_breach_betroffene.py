"""Betroffenenbenachrichtigung (DSGVO Art. 34) gegen die echte API.

Frueher meldete notify-users Erfolg ohne Versand (#255). Der Postkasten zeigt,
was wirklich zugestellt wird; die Datenbank zeigt, was im Register steht.
Massnahmen und Abschluss stehen in test_data_breach_abschluss.
"""
from uuid import UUID

import pytest

from app.core.config import settings
from tests.integration import wave11_support as hilfe
from tests.integration.data_breach_support import (
    API,
    MELDUNG,
    NIL,
    UNBEKANNT,
    audit_aktionen,
    klassifizieren,
    kritische_panner,  # noqa: F401 — Fixture
    melden,
    postkasten,  # noqa: F401 — Fixture
    rate_limiter_zurueck,  # noqa: F401 — Fixture (autouse)
    zeile,
)
from tests.integration.db_support import OTHER_USER_ID, USER_ID

pytestmark = [pytest.mark.integration, pytest.mark.dsgvo, pytest.mark.critical]

EIGENE_MAIL = "test.user@testbetrieb.de"
ANDERE_MAIL = "test.other@testbetrieb.de"


def _betroffene(client, headers, kennung, koerper):
    return client.post(f"{API}/{kennung}/notify-users", headers=headers, json=koerper)


class TestUserNotification:
    def test_notify_affected_users(self, client, auth_headers_admin, postkasten, kritische_panner):
        antwort = _betroffene(
            client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID), str(OTHER_USER_ID)]}
        )

        assert antwort.status_code == 200, antwort.text
        eintraege = antwort.json()
        assert [e["status"] for e in eintraege] == ["SUCCESS", "SUCCESS"]
        assert [e["recipient_id"] for e in eintraege] == [str(USER_ID), str(OTHER_USER_ID)]
        assert len({e["id"] for e in eintraege}) == 2
        assert NIL not in {UUID(e["id"]) for e in eintraege}

        gespeichert = zeile(kritische_panner)["notifications"]
        assert [n["id"] for n in gespeichert] == [e["id"] for e in eintraege]

        assert [a[0] for a in postkasten.abgaenge] == [EIGENE_MAIL, ANDERE_MAIL]
        text = postkasten.abgaenge[0][2]
        assert "Datenpanne" in text and MELDUNG in text
        assert "Dear user" not in text
        assert "data_breach_subjects_notified" in audit_aktionen(kritische_panner)

    def test_notify_users_required_for_high_risk(self, client, auth_headers_admin, postkasten):
        kennung = melden(client, auth_headers_admin)["id"]
        klassifizieren(client, auth_headers_admin, kennung)

        antwort = _betroffene(client, auth_headers_admin, kennung, {"user_ids": [str(USER_ID)]})

        assert antwort.status_code == 409, antwort.text
        assert "RISK_TOO_LOW" in antwort.json()["detail"]
        assert zeile(kennung)["notifications"] == []
        assert postkasten.abgaenge == []

    def test_notify_users_unclassified_is_409(self, client, auth_headers_admin, postkasten):
        kennung = melden(client, auth_headers_admin)["id"]

        antwort = _betroffene(client, auth_headers_admin, kennung, {"user_ids": [str(USER_ID)]})

        assert antwort.status_code == 409, antwort.text
        assert "RISK_NOT_CLASSIFIED" in antwort.json()["detail"]
        assert postkasten.abgaenge == []

    def test_notify_users_one_message_per_person(self, client, auth_headers_admin, postkasten, kritische_panner):
        antwort = _betroffene(
            client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID), str(USER_ID)]}
        )

        assert antwort.status_code == 200, antwort.text
        assert len(antwort.json()) == 1
        assert len(postkasten.abgaenge) == 1
        assert len(zeile(kritische_panner)["notifications"]) == 1

    def test_notify_users_needs_mail_server(self, client, auth_headers_admin, monkeypatch, kritische_panner):
        monkeypatch.setattr(settings, "SMTP_HOST", "")

        antwort = _betroffene(client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID)]})

        assert antwort.status_code == 409, antwort.text
        assert "DELIVERY_NOT_CONFIGURED" in antwort.json()["detail"]
        assert zeile(kritische_panner)["notifications"] == []

    def test_notify_users_failed_delivery_is_recorded(
        self, client, auth_headers_admin, postkasten, kritische_panner
    ):
        """Eine abgelehnte Adresse steht als FAILED im Register - nicht als SUCCESS."""
        postkasten.abgelehnt.add(ANDERE_MAIL)

        antwort = _betroffene(
            client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID), str(OTHER_USER_ID)]}
        )

        assert antwort.status_code == 200, antwort.text
        eintraege = antwort.json()
        assert [e["status"] for e in eintraege] == ["SUCCESS", "FAILED"]
        assert eintraege[0]["error"] is None
        assert eintraege[1]["error"] == "Mailserver hat den Empfänger abgelehnt"

        gespeichert = zeile(kritische_panner)
        assert [n["status"] for n in gespeichert["notifications"]] == ["SUCCESS", "FAILED"]
        assert gespeichert["status"] == "NOTIFICATION_PENDING"

    def test_notify_users_all_failed_is_logged(
        self, client, auth_headers_admin, postkasten, kritische_panner
    ):
        postkasten.abgelehnt.update({EIGENE_MAIL, ANDERE_MAIL})

        _betroffene(
            client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID), str(OTHER_USER_ID)]}
        )

        ereignis = zeile(kritische_panner)["timeline"][-1]
        assert ereignis["event_type"] == "USERS_NOTIFICATION_FAILED"
        assert ereignis["details"] == {"count": 2, "success": 0, "failed": 2}

    def test_notify_users_demo_mode_is_simulated(
        self, client, auth_headers_admin, postkasten, monkeypatch, kritische_panner
    ):
        monkeypatch.setattr(settings, "DEMO_MODE", True)

        antwort = _betroffene(client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID)]})

        assert antwort.status_code == 200, antwort.text
        assert [e["status"] for e in antwort.json()] == ["SIMULATED"]
        assert postkasten.abgaenge == []
        assert [n["status"] for n in zeile(kritische_panner)["notifications"]] == ["SIMULATED"]

    def test_notify_users_honours_request_fields(self, client, auth_headers_admin, postkasten, kritische_panner):
        """Die Felder des Requests kommen im Text an - vorher wurden sie still verworfen."""
        client.post(
            f"{API}/{kritische_panner}/remediation",
            headers=auth_headers_admin,
            json={"action": "Zugriff gesperrt", "details": "Accounts zurückgesetzt"},
        )
        koerper = {
            "user_ids": [str(USER_ID)],
            "message_template": "Sehr geehrte Damen und Herren, {beschreibung}",
            "include_remediation_steps": True,
        }

        antwort = _betroffene(client, auth_headers_admin, kritische_panner, koerper)

        assert antwort.status_code == 200, antwort.text
        text = postkasten.abgaenge[0][2]
        assert text.startswith(f"Sehr geehrte Damen und Herren, {MELDUNG}")
        assert "Zugriff gesperrt: Accounts zurückgesetzt" in text

        koerper["include_remediation_steps"] = False
        _betroffene(client, auth_headers_admin, kritische_panner, koerper)

        assert "Zugriff gesperrt" not in postkasten.abgaenge[1][2]

    def test_notify_users_foreign_person_is_404(self, client, auth_headers_admin, postkasten, kritische_panner):
        hilfe.fremde_person_anlegen()

        antwort = _betroffene(
            client, auth_headers_admin, kritische_panner, {"user_ids": [str(USER_ID), str(hilfe.FREMD_PERSON_ID)]}
        )

        assert antwort.status_code == 404
        assert zeile(kritische_panner)["notifications"] == []
        assert postkasten.abgaenge == []

    def test_notify_users_rejects_malformed_id(self, client, auth_headers_admin, postkasten, kritische_panner):
        antwort = _betroffene(client, auth_headers_admin, kritische_panner, {"user_ids": ["keine-kennung"]})

        assert antwort.status_code == 422, antwort.text
        assert postkasten.abgaenge == []

    def test_notify_users_unknown_breach_is_404(self, client, auth_headers_admin, postkasten):
        antwort = _betroffene(client, auth_headers_admin, UNBEKANNT, {"user_ids": [str(USER_ID)]})

        assert antwort.status_code == 404
        assert antwort.json()["detail"] == "Datenpanne nicht gefunden"
        assert postkasten.abgaenge == []
