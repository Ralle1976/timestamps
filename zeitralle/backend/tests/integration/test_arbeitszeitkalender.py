"""
TimeStamps Backend - Arbeitszeitkalender API Integration Tests
Tests für den Soll-Arbeitszeitkalender pro Tenant und die Feiertagsverwaltung

Hinweis: pytest.ini ignoriert tests/integration/ im Default-Run; die
Endpoints brauchen eine echte Postgres-DB (AsyncSession via get_db,
require_admin liest die Rolle aus der mitarbeiter-Tabelle).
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


def _kalender_payload() -> dict:
    """Valid calendar payload (Mo–Fr, 40h)"""
    return {
        "arbeitstage": ["mo", "di", "mi", "do", "fr"],
        "soll_wochenstunden": "40.00",
    }


@pytest.mark.integration
class TestGetKalender:
    """Test Suite für das Lesen des aktiven Kalenders"""

    def test_get_requires_auth(self, client):
        """Test: Ohne Token kein Zugriff"""
        response = client.get("/api/v1/arbeitszeitkalender")
        assert response.status_code in (401, 403)

    def test_get_kalender_404_ohne_kalender(self, client, auth_headers):
        """Test: Ohne konfigurierten Kalender → 404"""
        response = client.get("/api/v1/arbeitszeitkalender", headers=auth_headers)
        assert response.status_code == 404

    def test_get_kalender_mit_feiertagen(self, client, auth_headers, auth_headers_admin):
        """Test: Nach PUT liefert GET Kalender + Feiertagsliste"""
        put = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers_admin,
            json=_kalender_payload(),
        )
        assert put.status_code == 200

        feiertag = client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers_admin,
            json={"datum": "2026-12-25", "bezeichnung": "1. Weihnachtstag"},
        )
        assert feiertag.status_code == 201

        response = client.get("/api/v1/arbeitszeitkalender", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["kalender"]["arbeitstage"] == ["mo", "di", "mi", "do", "fr"]
        assert data["kalender"]["tages_soll"] == "8.00"
        assert len(data["feiertage"]) == 1
        assert data["feiertage"][0]["datum"] == "2026-12-25"


@pytest.mark.integration
class TestPutKalender:
    """Test Suite für das Setzen des Kalenders (Admin only)"""

    def test_put_kalender_upsert(self, client, auth_headers_admin):
        """Test: PUT legt an und aktualisiert (Upsert)"""
        first = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers_admin,
            json=_kalender_payload(),
        )
        assert first.status_code == 200
        assert first.json()["soll_wochenstunden"] == "40.00"

        second = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers_admin,
            json={
                "arbeitstage": ["mo", "di", "mi", "do", "fr", "sa"],
                "soll_wochenstunden": "42.00",
            },
        )
        assert second.status_code == 200
        assert second.json()["tages_soll"] == "7.00"

    def test_put_requires_admin(self, client, auth_headers):
        """Test: Nicht-Admin kann den Kalender nicht setzen"""
        response = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers,
            json=_kalender_payload(),
        )
        assert response.status_code == 403

    def test_put_ungueltige_wochenstunden_422(self, client, auth_headers_admin):
        """Test: 0 oder > 60 Wochenstunden werden abgewiesen"""
        for soll in ("0", "60.01"):
            response = client.put(
                "/api/v1/arbeitszeitkalender",
                headers=auth_headers_admin,
                json={"arbeitstage": ["mo"], "soll_wochenstunden": soll},
            )
            assert response.status_code == 422

    def test_put_leere_arbeitstage_422(self, client, auth_headers_admin):
        """Test: Mindestens ein Arbeitstag ist Pflicht"""
        response = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers_admin,
            json={"arbeitstage": [], "soll_wochenstunden": "40.00"},
        )
        assert response.status_code == 422


@pytest.mark.integration
class TestFeiertage:
    """Test Suite für die Feiertagsverwaltung (Admin only)"""

    def test_feiertag_konflikt_409(self, client, auth_headers_admin):
        """Test: Doppelter (tenant, datum)-Eintrag → 409"""
        payload = {"datum": "2026-05-01", "bezeichnung": "Tag der Arbeit"}
        first = client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers_admin,
            json=payload,
        )
        assert first.status_code == 201

        second = client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers_admin,
            json=payload,
        )
        assert second.status_code == 409

    def test_feiertag_requires_admin(self, client, auth_headers):
        """Test: Nicht-Admin kann keinen Feiertag anlegen"""
        response = client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers,
            json={"datum": "2026-05-01"},
        )
        assert response.status_code == 403

    def test_feiertag_loeschen(self, client, auth_headers_admin):
        """Test: Vorhandener Feiertag wird gelöscht (204), dann 404"""
        create = client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers_admin,
            json={"datum": "2026-10-03", "bezeichnung": "Tag der Deutschen Einheit"},
        )
        assert create.status_code == 201

        delete = client.delete(
            "/api/v1/arbeitszeitkalender/feiertage/2026-10-03",
            headers=auth_headers_admin,
        )
        assert delete.status_code == 204

        delete_again = client.delete(
            "/api/v1/arbeitszeitkalender/feiertage/2026-10-03",
            headers=auth_headers_admin,
        )
        assert delete_again.status_code == 404

    def test_feiertag_loeschen_requires_admin(self, client, auth_headers, auth_headers_admin):
        """Test: Nicht-Admin kann keinen Feiertag löschen"""
        client.post(
            "/api/v1/arbeitszeitkalender/feiertage",
            headers=auth_headers_admin,
            json={"datum": "2026-10-03"},
        )
        response = client.delete(
            "/api/v1/arbeitszeitkalender/feiertage/2026-10-03",
            headers=auth_headers,
        )
        assert response.status_code == 403


@pytest.mark.integration
class TestSollBerechnungFassade:
    """Test Suite für die Service-Fassade (Soll-Berechnung über die DB)"""

    def test_soll_fuer_zeitraum_ueber_endpoint_rechnung(
        self, client, auth_headers_admin, test_tenant_id
    ):
        """Test: tages_soll im Response deckt die Soll-Rechnungs-Basis ab
        (direkter Endpoint für die Soll-Zeitraum-Rechnung ist Folgetask
        Ist-Abgleich; hier wird die Fassade über das Modell verifiziert)"""
        put = client.put(
            "/api/v1/arbeitszeitkalender",
            headers=auth_headers_admin,
            json=_kalender_payload(),
        )
        assert put.status_code == 200
        assert put.json()["tages_soll"] == "8.00"
        assert date.fromisoformat(put.json()["gueltig_ab"]) <= date.today()
