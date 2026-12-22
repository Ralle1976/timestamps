"""Datenpannen-Register (DSGVO Art. 33) gegen die echte API.

Frueher stand hier ein fantasierter Vertrag hinter einem Modul-Skip (#256):
Melden, Lesen und Liste antworteten 500, Schreibriffe wurden nie committet
(#250-#253). Jeder Test liest nach dem Schreiben ein zweites Mal - API oder
Datenbank. Fristen und Liste stehen in test_data_breach_fristen, Betroffene,
Massnahmen und Abschluss in test_data_breach_betroffene.
"""
from datetime import timedelta
from uuid import UUID

import pytest

from tests.integration.data_breach_support import (
    API,
    MELDUNG,
    NIL,
    UNBEKANNT,
    audit_aktionen,
    behoerde_melden,
    fremder_admin_headers,  # noqa: F401 — Fixture
    klassifizieren,
    lesen,
    melden,
    pruefer_headers,  # noqa: F401 — Fixture
    rate_limiter_zurueck,  # noqa: F401 — Fixture (autouse)
    zeit,
    zeile,
)
from tests.integration.db_support import ADMIN_ID

pytestmark = [pytest.mark.integration, pytest.mark.dsgvo, pytest.mark.critical]


# --- Meldung (Art. 33) ---


class TestBreachReporting:
    def test_report_breach_success(self, client, auth_headers_admin):
        antwort = melden(client, auth_headers_admin, estimated_affected_users=120)

        assert UUID(antwort["id"]) != NIL
        assert antwort["status"] == "DETECTED"
        assert antwort["risk_level"] is None
        assert antwort["notification_required"] is None
        assert antwort["detected_by"] == str(ADMIN_ID)

        gespeichert = zeile(antwort["id"])
        assert gespeichert["status"] == "DETECTED"
        assert gespeichert["approximate_data_subjects_count"] == 120
        assert [e["event_type"] for e in gespeichert["timeline"]] == [
            "BREACH_DETECTED",
            "COUNTDOWN_STARTED",
        ]
        assert audit_aktionen(antwort["id"]) == ["data_breach_reported"]

    def test_report_breach_starts_72h_countdown(self, client, auth_headers_admin):
        antwort = melden(client, auth_headers_admin)

        frist = zeit(antwort["deadline_72h"]) - zeit(antwort["detection_timestamp"])
        assert abs(frist - timedelta(hours=72)) < timedelta(seconds=1)
        assert 71.9 < antwort["hours_until_deadline"] <= 72
        assert antwort["is_overdue"] is False

    def test_report_breach_second_read(self, client, auth_headers_admin):
        """Der zweite Lesezugriff liefert dieselbe Panne - vorher 500 (#250)."""
        erste = melden(client, auth_headers_admin)

        zweite = lesen(client, auth_headers_admin, erste["id"])

        assert zweite["id"] == erste["id"]
        assert zweite["status"] == "DETECTED"
        assert zweite["description"] == MELDUNG

    def test_report_breach_requires_admin(self, client, auth_headers, pruefer_headers):
        koerper = {"description": MELDUNG, "affected_data": ["email"]}

        for kopf in (auth_headers, pruefer_headers):
            assert client.post(f"{API}/report", headers=kopf, json=koerper).status_code == 403
        assert client.post(f"{API}/report", json=koerper).status_code == 401

    def test_report_breach_validation_is_422(self, client, auth_headers_admin):
        for koerper in (
            {"description": "zu kurz", "affected_data": ["email"]},
            {"description": MELDUNG, "affected_data": []},
            {"description": MELDUNG, "affected_data": ["email"], "estimated_affected_users": -1},
        ):
            antwort = client.post(f"{API}/report", headers=auth_headers_admin, json=koerper)

            assert antwort.status_code == 422, antwort.text
            assert antwort.json()["detail"][0]["loc"][-1] in koerper


# --- Risikoeinstufung ---


class TestRiskClassification:
    def test_classify_risk_low(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, estimated_affected_users=12)["id"]

        antwort = klassifizieren(client, auth_headers_admin, kennung)

        assert antwort["breach_id"] == kennung
        assert antwort["risk_level"] == "LOW"
        assert antwort["notification_required"] is False

    def test_classify_risk_critical(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, affected_data=["health"])["id"]

        antwort = klassifizieren(client, auth_headers_admin, kennung)

        assert antwort["risk_level"] == "CRITICAL"
        assert antwort["notification_required"] is True

    def test_risk_classification_updates_breach(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, affected_data=["financial"])["id"]

        antwort = klassifizieren(
            client, auth_headers_admin, kennung, justification="Bankverbindungen betroffen"
        )

        panne = lesen(client, auth_headers_admin, kennung)
        assert panne["risk_level"] == "CRITICAL"
        assert panne["status"] == "NOTIFICATION_PENDING"
        assert panne["notification_required"] is True
        assert panne["deadline_72h"] == antwort["deadline_72h"]
        gespeichert = zeile(kennung)
        assert gespeichert["risk_classification_rationale"] == "Bankverbindungen betroffen"
        assert [e["event_type"] for e in gespeichert["timeline"]] == [
            "BREACH_DETECTED",
            "COUNTDOWN_STARTED",
            "RISK_CLASSIFIED",
            "NOTIFICATION_CHECK",
        ]

    @pytest.mark.parametrize(
        "personen, risiko",
        [(1500, "HIGH"), (150, "MEDIUM"), (100, "LOW")],
        ids=["hoch", "mittel", "niedrig"],
    )
    def test_classify_counts_affected_persons(self, client, auth_headers_admin, personen, risiko):
        """Die Heuristik zaehlt Personen - vorher zaehlte sie Kategorien, > 1000 war unerreichbar."""
        kennung = melden(client, auth_headers_admin, estimated_affected_users=personen)["id"]

        assert klassifizieren(client, auth_headers_admin, kennung)["risk_level"] == risiko

    def test_classify_unknown_breach_is_404(self, client, auth_headers_admin):
        """Ohne Body aufrufbar; eine unbekannte Kennung ist ein 404, kein 400 (#253)."""
        antwort = client.post(f"{API}/{UNBEKANNT}/classify", headers=auth_headers_admin)

        assert antwort.status_code == 404
        assert antwort.json()["detail"] == "Datenpanne nicht gefunden"

    def test_classify_requires_admin(self, client, auth_headers, pruefer_headers, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        for kopf in (auth_headers, pruefer_headers):
            assert client.post(f"{API}/{kennung}/classify", headers=kopf).status_code == 403
        assert zeile(kennung)["risk_level"] == "unknown"


# --- Behoerdenmeldung (Art. 33) ---


class TestAuthorityNotification:
    def test_notify_authority_success(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        eintrag = behoerde_melden(client, auth_headers_admin, kennung, authority_name="BayLDA")

        assert eintrag["notified_entity"] == "authority"
        assert eintrag["status"] == "SUCCESS"
        assert eintrag["recipient_id"] == "BayLDA"
        assert UUID(eintrag["id"]) != NIL

    def test_notify_authority_updates_status(self, client, auth_headers_admin):
        """Die Kennung der Antwort ist die im Register - vorher Null-UUID im Register."""
        kennung = melden(client, auth_headers_admin)["id"]

        eintrag = behoerde_melden(client, auth_headers_admin, kennung)

        panne = lesen(client, auth_headers_admin, kennung)
        assert panne["status"] == "NOTIFICATION_DONE"
        assert [n["id"] for n in panne["notifications"]] == [eintrag["id"]]
        assert zeile(kennung)["authority_notified_at"] is not None

    def test_notify_authority_logs_timestamp(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin)["id"]

        eintrag = behoerde_melden(client, auth_headers_admin, kennung)

        koerper = client.get(f"{API}/{kennung}/timeline", headers=auth_headers_admin).json()
        ereignisse = [e for e in koerper["events"] if e["event_type"] == "AUTHORITY_NOTIFIED"]
        assert len(ereignisse) == 1
        abweichung = abs((zeit(ereignisse[0]["timestamp"]) - zeit(eintrag["notified_at"])).total_seconds())
        assert abweichung < 5
        assert audit_aktionen(kennung) == ["data_breach_reported", "data_breach_authority_notified"]

    def test_notify_authority_keeps_first_time(self, client, auth_headers_admin):
        """Rechtlich zaehlt die erste Meldung; eine Ergaenzung verschiebt sie nicht."""
        kennung = melden(client, auth_headers_admin)["id"]

        behoerde_melden(client, auth_headers_admin, kennung)
        erste = zeile(kennung)["authority_notified_at"]
        behoerde_melden(client, auth_headers_admin, kennung)

        assert zeile(kennung)["authority_notified_at"] == erste
        assert len(zeile(kennung)["notifications"]) == 2

    def test_authority_404_unbekannt_oder_fremd(self, client, auth_headers_admin, fremder_admin_headers):
        kennung = melden(client, auth_headers_admin)["id"]

        unbekannt = client.post(f"{API}/{UNBEKANNT}/notify-authority", headers=auth_headers_admin, json={})
        fremd = client.post(f"{API}/{kennung}/notify-authority", headers=fremder_admin_headers, json={})

        assert unbekannt.status_code == fremd.status_code == 404
        assert unbekannt.json() == fremd.json()
        assert zeile(kennung)["authority_notified_at"] is None


# --- Zeitachse ---


class TestBreachTimeline:
    def test_get_breach_timeline(self, client, auth_headers_admin):
        """Ab der Meldung lesbar - vorher 404 wegen ``detected`` in Kleinbuchstaben (#253)."""
        kennung = melden(client, auth_headers_admin)["id"]

        koerper = client.get(f"{API}/{kennung}/timeline", headers=auth_headers_admin).json()

        assert koerper["breach_id"] == kennung
        assert koerper["current_status"] == "DETECTED"
        assert koerper["total_events"] == 2
        assert [e["event_type"] for e in koerper["events"]] == ["BREACH_DETECTED", "COUNTDOWN_STARTED"]

    def test_timeline_chronological_order(self, client, auth_headers_admin):
        kennung = melden(client, auth_headers_admin, affected_data=["financial"])["id"]
        klassifizieren(client, auth_headers_admin, kennung)
        behoerde_melden(client, auth_headers_admin, kennung)
        client.post(
            f"{API}/{kennung}/remediation",
            headers=auth_headers_admin,
            json={"action": "Zugriff gesperrt", "details": "Accounts zurückgesetzt"},
        )

        ereignisse = client.get(f"{API}/{kennung}/timeline", headers=auth_headers_admin).json()["events"]

        stempel = [zeit(e["timestamp"]) for e in ereignisse]
        assert stempel == sorted(stempel)
        assert [e["event_type"] for e in ereignisse] == [
            "BREACH_DETECTED",
            "COUNTDOWN_STARTED",
            "RISK_CLASSIFIED",
            "NOTIFICATION_CHECK",
            "AUTHORITY_NOTIFIED",
            "REMEDIATION_LOGGED",
        ]

    def test_timeline_unknown_breach_is_404(self, client, auth_headers_admin):
        antwort = client.get(f"{API}/{UNBEKANNT}/timeline", headers=auth_headers_admin)

        assert antwort.status_code == 404
        assert antwort.json()["detail"] == "Datenpanne nicht gefunden"
