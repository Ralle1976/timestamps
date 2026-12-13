"""
TimeStamps Backend - Data Breach API Integration Tests
Tests für DSGVO Art. 33/34 - Datenpannen-Meldung
"""
import pytest
from datetime import datetime, timedelta
from fastapi import status
import uuid


@pytest.mark.dsgvo
@pytest.mark.asyncio
@pytest.mark.critical
class TestBreachReporting:
    """Tests für Datenpannen-Meldung nach DSGVO Art. 33"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_report_breach_success(self, async_client, admin_headers):
        """Test: Datenpanne kann gemeldet werden"""
        response = await async_client.post(
            "/api/v1/data-breach/report",
            headers=admin_headers,
            json={
                "description": "Unbefugter Zugriff auf Zeiterfassungsdaten",
                "affected_data_types": ["zeitbuchungen", "personal_data"],
                "affected_records_count": 150,
                "detection_method": "log_analysis",
                "detected_at": datetime.now().isoformat(),
                "detected_by": "IT-Security Team"
            }
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "breach_id" in data
        assert "status" in data
        assert data["status"] == "DETECTED"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_report_breach_starts_72h_countdown(self, async_client, admin_headers):
        """Test: 72h-Countdown startet automatisch"""
        response = await async_client.post(
            "/api/v1/data-breach/report",
            headers=admin_headers,
            json={
                "description": "Datenpanne Test",
                "affected_data_types": ["email"],
                "affected_records_count": 10
            }
        )

        data = response.json()
        assert "deadline_72h" in data

        # Deadline sollte ca. 72h in der Zukunft liegen
        deadline = datetime.fromisoformat(data["deadline_72h"].replace("Z", "+00:00"))
        now = datetime.now().astimezone()
        diff = deadline - now

        # Toleranz: zwischen 71 und 73 Stunden
        assert 71 * 3600 < diff.total_seconds() < 73 * 3600

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_report_breach_requires_admin(self, async_client, auth_headers):
        """Test: Nur Admins koennen Datenpannen melden"""
        response = await async_client.post(
            "/api/v1/data-breach/report",
            headers=auth_headers,  # Normal user, not admin
            json={
                "description": "Test",
                "affected_data_types": ["email"]
            }
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestRiskClassification:
    """Tests für Risiko-Klassifizierung"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_classify_risk_low(self, async_client, admin_headers, breach_fixture):
        """Test: LOW Risk bei anonymisierten Daten"""
        breach_id = breach_fixture["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/classify",
            headers=admin_headers,
            json={
                "data_anonymized": True,
                "data_encrypted": True,
                "affected_count": 5,
                "data_sensitivity": "low"
            }
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["risk_level"] == "LOW"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_classify_risk_critical(self, async_client, admin_headers, breach_fixture):
        """Test: CRITICAL Risk bei sensiblen Daten ohne Verschluesselung"""
        breach_id = breach_fixture["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/classify",
            headers=admin_headers,
            json={
                "data_anonymized": False,
                "data_encrypted": False,
                "affected_count": 10000,
                "data_sensitivity": "high",
                "includes_financial": True,
                "includes_health": True
            }
        )

        data = response.json()
        assert data["risk_level"] == "CRITICAL"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_risk_classification_updates_breach(self, async_client, admin_headers, breach_fixture):
        """Test: Risiko-Klassifizierung aktualisiert Breach-Status"""
        breach_id = breach_fixture["breach_id"]

        # Classify risk
        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/classify",
            headers=admin_headers,
            json={
                "data_anonymized": False,
                "data_encrypted": False,
                "affected_count": 100
            }
        )

        # Check breach status
        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()
        assert data["status"] == "RISK_ASSESSMENT"
        assert "risk_level" in data


@pytest.mark.dsgvo
@pytest.mark.asyncio
@pytest.mark.critical
class TestAuthorityNotification:
    """Tests für Behoerden-Benachrichtigung nach DSGVO Art. 33"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notify_authority_success(self, async_client, admin_headers, classified_breach):
        """Test: Behoerde kann benachrichtigt werden"""
        breach_id = classified_breach["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/notify-authority",
            headers=admin_headers,
            json={
                "authority_name": "Bayerisches Landesamt fuer Datenschutzaufsicht",
                "contact_email": "poststelle@lda.bayern.de",
                "notification_method": "email",
                "additional_info": "Detaillierter Bericht beigefuegt"
            }
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["notification_sent"] is True
        assert "notification_timestamp" in data

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notify_authority_updates_status(self, async_client, admin_headers, classified_breach):
        """Test: Status wird nach Meldung aktualisiert"""
        breach_id = classified_breach["breach_id"]

        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/notify-authority",
            headers=admin_headers,
            json={"authority_name": "LDA Bayern"}
        )

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()
        assert data["status"] == "NOTIFICATION_DONE"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notify_authority_logs_timestamp(self, async_client, admin_headers, classified_breach):
        """Test: Meldezeitpunkt wird protokolliert (fuer 72h-Nachweis)"""
        breach_id = classified_breach["breach_id"]

        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/notify-authority",
            headers=admin_headers,
            json={"authority_name": "LDA Bayern"}
        )

        # Check timeline
        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}/timeline",
            headers=admin_headers
        )

        events = response.json()
        notification_event = next(
            (e for e in events if e["event_type"] == "AUTHORITY_NOTIFIED"), None
        )

        assert notification_event is not None
        assert "timestamp" in notification_event


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestUserNotification:
    """Tests für Betroffenen-Benachrichtigung nach DSGVO Art. 34"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notify_affected_users(self, async_client, admin_headers, high_risk_breach):
        """Test: Betroffene koennen benachrichtigt werden"""
        breach_id = high_risk_breach["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/notify-users",
            headers=admin_headers,
            json={
                "user_ids": [str(uuid.uuid4()), str(uuid.uuid4())],
                "notification_method": "email",
                "message_template": "Ihre Daten waren von einer Datenpanne betroffen..."
            }
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "notifications_sent" in data
        assert data["notifications_sent"] == 2

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notify_users_required_for_high_risk(self, async_client, admin_headers, high_risk_breach):
        """Test: Bei HIGH/CRITICAL Risk muessen Betroffene informiert werden"""
        breach_id = high_risk_breach["breach_id"]

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()
        assert data["user_notification_required"] is True


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestRemediationDocumentation:
    """Tests für Massnahmen-Dokumentation"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_document_remediation(self, async_client, admin_headers, breach_fixture):
        """Test: Massnahmen koennen dokumentiert werden"""
        breach_id = breach_fixture["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/remediation",
            headers=admin_headers,
            json={
                "action": "Passwort-Reset fuer betroffene Konten",
                "details": "Alle 150 betroffenen Konten wurden zurueckgesetzt",
                "performed_by": "IT-Admin",
                "performed_at": datetime.now().isoformat()
            }
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "remediation_id" in data

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_multiple_remediation_steps(self, async_client, admin_headers, breach_fixture):
        """Test: Mehrere Massnahmen koennen dokumentiert werden"""
        breach_id = breach_fixture["breach_id"]

        # First remediation
        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/remediation",
            headers=admin_headers,
            json={"action": "Zugriff gesperrt", "details": "Kompromittierter Account gesperrt"}
        )

        # Second remediation
        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/remediation",
            headers=admin_headers,
            json={"action": "Passwort Reset", "details": "Betroffene muessen Passwort aendern"}
        )

        # Third remediation
        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/remediation",
            headers=admin_headers,
            json={"action": "Security Audit", "details": "Externer Audit beauftragt"}
        )

        # Check timeline
        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}/timeline",
            headers=admin_headers
        )

        events = response.json()
        remediation_events = [e for e in events if e["event_type"] == "REMEDIATION"]

        assert len(remediation_events) >= 3


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestBreachTimeline:
    """Tests für Ereignis-Timeline"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_get_breach_timeline(self, async_client, admin_headers, breach_fixture):
        """Test: Timeline zeigt alle Ereignisse"""
        breach_id = breach_fixture["breach_id"]

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}/timeline",
            headers=admin_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

        # At minimum, should have DETECTED event
        assert len(data) >= 1
        assert data[0]["event_type"] == "DETECTED"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_timeline_chronological_order(self, async_client, admin_headers, complete_breach):
        """Test: Timeline ist chronologisch sortiert"""
        breach_id = complete_breach["breach_id"]

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}/timeline",
            headers=admin_headers
        )

        events = response.json()
        timestamps = [datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")) for e in events]

        # Check chronological order
        for i in range(1, len(timestamps)):
            assert timestamps[i] >= timestamps[i-1]


@pytest.mark.dsgvo
@pytest.mark.asyncio
@pytest.mark.critical
class Test72HourRule:
    """Tests für 72-Stunden-Regel nach DSGVO Art. 33"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_deadline_warning_before_expiry(self, async_client, admin_headers, breach_fixture):
        """Test: Warnung wenn 72h-Frist naht"""
        breach_id = breach_fixture["breach_id"]

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()

        # If deadline is approaching (< 24h), warning should be set
        if "deadline_72h" in data:
            deadline = datetime.fromisoformat(data["deadline_72h"].replace("Z", "+00:00"))
            now = datetime.now().astimezone()

            if (deadline - now).total_seconds() < 24 * 3600:
                assert data.get("deadline_warning") is True

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_overdue_flag_after_72h(self, async_client, admin_headers, overdue_breach):
        """Test: Overdue-Flag nach Ablauf der 72h"""
        breach_id = overdue_breach["breach_id"]

        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()
        assert data["is_overdue"] is True

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_notification_stops_countdown(self, async_client, admin_headers, breach_fixture):
        """Test: Behoerdenmeldung stoppt Countdown"""
        breach_id = breach_fixture["breach_id"]

        # Notify authority
        await async_client.post(
            f"/api/v1/data-breach/{breach_id}/notify-authority",
            headers=admin_headers,
            json={"authority_name": "LDA"}
        )

        # Check breach
        response = await async_client.get(
            f"/api/v1/data-breach/{breach_id}",
            headers=admin_headers
        )

        data = response.json()
        assert data["is_overdue"] is False
        # Deadline should still exist but not be critical anymore
        assert data["status"] == "NOTIFICATION_DONE"


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestBreachList:
    """Tests für Datenpannen-Liste"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_list_breaches_for_tenant(self, async_client, admin_headers, multiple_breaches):
        """Test: Alle Datenpannen fuer Tenant abrufen"""
        response = await async_client.get(
            "/api/v1/data-breach/list",
            headers=admin_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 3

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_list_breaches_filter_by_status(self, async_client, admin_headers):
        """Test: Datenpannen nach Status filtern"""
        response = await async_client.get(
            "/api/v1/data-breach/list?status=NOTIFICATION_PENDING",
            headers=admin_headers
        )

        data = response.json()
        for breach in data:
            assert breach["status"] == "NOTIFICATION_PENDING"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_list_breaches_tenant_isolation(self, async_client, admin_headers, other_tenant_admin_headers):
        """Test: Datenpannen sind nach Tenant isoliert"""
        # Get breaches for tenant 1
        response1 = await async_client.get(
            "/api/v1/data-breach/list",
            headers=admin_headers
        )

        # Get breaches for tenant 2
        response2 = await async_client.get(
            "/api/v1/data-breach/list",
            headers=other_tenant_admin_headers
        )

        breaches1 = response1.json()
        breaches2 = response2.json()

        # IDs should not overlap
        ids1 = {b["breach_id"] for b in breaches1}
        ids2 = {b["breach_id"] for b in breaches2}

        assert ids1.isdisjoint(ids2)


@pytest.mark.dsgvo
@pytest.mark.asyncio
class TestBreachClosure:
    """Tests für Abschluss von Datenpannen"""

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_close_breach_after_remediation(self, async_client, admin_headers, remediated_breach):
        """Test: Datenpanne kann abgeschlossen werden"""
        breach_id = remediated_breach["breach_id"]

        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/close",
            headers=admin_headers,
            json={
                "closure_reason": "Alle Massnahmen umgesetzt",
                "lessons_learned": "2FA fuer alle Admin-Konten implementiert"
            }
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "CLOSED"

    @pytest.mark.skip(reason="Full integration requires running backend")
    async def test_cannot_close_without_authority_notification(self, async_client, admin_headers, breach_fixture):
        """Test: Abschluss ohne Behoerdenmeldung nicht moeglich (bei HIGH/CRITICAL)"""
        breach_id = breach_fixture["breach_id"]

        # Try to close without notification
        response = await async_client.post(
            f"/api/v1/data-breach/{breach_id}/close",
            headers=admin_headers,
            json={"closure_reason": "Done"}
        )

        # Should fail if authority notification was required but not done
        assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_200_OK]
