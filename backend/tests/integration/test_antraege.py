"""
TimeStamps Backend - Anträge API Integration Tests
Tests für Urlaubsanträge und krank = Anzeige (§5 EFZG)

Hinweis: pytest.ini ignoriert tests/integration/ im Default-Run; die
Endpoints brauchen eine echte Postgres-DB (AsyncSession via get_db).
"""
import pytest
from datetime import date, datetime, timedelta, timezone

from jose import jwt

from app.core.config import settings
from app.main import app


def _make_token(user_id, tenant_id) -> str:
    """Build a JWT for an arbitrary user (conftest pattern)"""
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "tenant_id": str(tenant_id),
            "email": "other@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def _antrag_payload(typ: str = "urlaub") -> dict:
    """Valid Antrag payload, tomorrow to +2 days"""
    von = date.today() + timedelta(days=1)
    return {
        "typ": typ,
        "von_datum": von.isoformat(),
        "bis_datum": (von + timedelta(days=2)).isoformat(),
        "grund": "Testantrag",
    }


@pytest.mark.integration
class TestCreateAntrag:
    """Test Suite für Antrag-Erstellung"""

    def test_create_urlaub_status_offen(self, client, auth_headers):
        """Test: Urlaubsantrag wird mit Status 'offen' angelegt"""
        response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )

        assert response.status_code == 201
        data = response.json()
        assert data["typ"] == "urlaub"
        assert data["status"] == "offen"
        assert data["genehmigt_am"] is None
        assert data["genehmigt_von"] is None

    def test_create_krank_status_angezeigt(self, client, auth_headers):
        """Test: Krankmeldung wird direkt als 'angezeigt' angelegt (§5 EFZG)"""
        response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("krank")
        )

        assert response.status_code == 201
        data = response.json()
        assert data["typ"] == "krank"
        assert data["status"] == "angezeigt"
        # Anzeige-Zeitpunkt wird direkt gesetzt, kein Genehmiger
        assert data["genehmigt_am"] is not None
        assert data["genehmigt_von"] is None

    def test_create_requires_auth(self, client):
        """Test: Ohne Token kein Antrag"""
        response = client.post("/api/v1/antraege", json=_antrag_payload())
        assert response.status_code in (401, 403)


@pytest.mark.integration
class TestApproveAntrag:
    """Test Suite für Genehmigung (Admin only)"""

    def test_approve_krank_rejected_409(self, client, auth_headers, auth_headers_admin):
        """Test: Krankmeldungen sind Anzeigen und werden nicht genehmigt (409)"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("krank")
        )
        antrag_id = create_response.json()["id"]

        response = client.patch(
            f"/api/v1/antraege/{antrag_id}/approve",
            headers=auth_headers_admin,
            json={"status": "genehmigt"},
        )

        assert response.status_code == 409
        assert "angezeigt" in response.json()["detail"]

    def test_approve_urlaub_genehmigt(self, client, auth_headers, auth_headers_admin):
        """Test: Urlaubsantrag wird vom Admin genehmigt"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )
        antrag_id = create_response.json()["id"]

        response = client.patch(
            f"/api/v1/antraege/{antrag_id}/approve",
            headers=auth_headers_admin,
            json={"status": "genehmigt"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "genehmigt"
        assert data["genehmigt_am"] is not None
        assert data["genehmigt_von"] is not None

    def test_approve_requires_admin(self, client, auth_headers):
        """Test: Nicht-Admin kann nicht genehmigen"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )
        antrag_id = create_response.json()["id"]

        response = client.patch(
            f"/api/v1/antraege/{antrag_id}/approve",
            headers=auth_headers,
            json={"status": "genehmigt"},
        )

        assert response.status_code == 403


@pytest.mark.integration
class TestWithdrawAntrag:
    """Test Suite für Rückzug (Owner only)"""

    def test_withdraw_urlaub_offen(self, client, auth_headers):
        """Test: Offener Urlaubsantrag wird zurückgezogen"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )
        antrag_id = create_response.json()["id"]

        response = client.patch(
            f"/api/v1/antraege/{antrag_id}/withdraw", headers=auth_headers
        )

        assert response.status_code == 200
        assert response.json()["status"] == "zurückgezogen"

    def test_withdraw_krank_rejected_409(self, client, auth_headers):
        """Test: Krankmeldungen können nicht zurückgezogen werden (409)"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("krank")
        )
        antrag_id = create_response.json()["id"]

        response = client.patch(
            f"/api/v1/antraege/{antrag_id}/withdraw", headers=auth_headers
        )

        assert response.status_code == 409


@pytest.mark.integration
class TestListAntraege:
    """Test Suite für Listen und Tenant/User-Isolation"""

    def test_list_shows_only_own_antraege(
        self, client, auth_headers, other_user_id, test_tenant_id
    ):
        """Test: User sieht nur eigene Anträge"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )
        own_id = create_response.json()["id"]

        other_headers = {
            "Authorization": f"Bearer {_make_token(other_user_id, test_tenant_id)}"
        }
        response = client.get("/api/v1/antraege", headers=other_headers)

        assert response.status_code == 200
        ids = [a["id"] for a in response.json()]
        assert own_id not in ids

    def test_list_status_filter_invalid_422(self, client, auth_headers):
        """Test: Ungültiger status_filter wird mit 422 abgelehnt"""
        response = client.get(
            "/api/v1/antraege",
            headers=auth_headers,
            params={"status_filter": "hackerstatus"},
        )

        assert response.status_code == 422

    def test_get_foreign_antrag_404(
        self, client, auth_headers, other_user_id, test_tenant_id
    ):
        """Test: Fremder Antrag liefert 404 (kein Informations-Leak)"""
        create_response = client.post(
            "/api/v1/antraege", headers=auth_headers, json=_antrag_payload("urlaub")
        )
        own_id = create_response.json()["id"]

        other_headers = {
            "Authorization": f"Bearer {_make_token(other_user_id, test_tenant_id)}"
        }
        response = client.get(
            f"/api/v1/antraege/{own_id}", headers=other_headers
        )

        assert response.status_code == 404
