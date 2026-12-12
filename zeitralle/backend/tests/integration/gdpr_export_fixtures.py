"""Gemeinsame Fixtures der DSGVO-Export-Tests.

Ausgelagert, weil Export- und Info-Tests dieselben Fixtures brauchen und
eine Datei sonst ueber 500 Zeilen waere. Pytest findet importierte
Fixtures genauso wie eigene.
"""
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.core.limiter import limiter

EXPORT_ENDPOINT = "/api/v1/gdpr/export-my-data"
CUSTOM_EXPORT_ENDPOINT = "/api/v1/gdpr/export-my-data/custom"


def _token(sub, tenant_id) -> str:
    """JWT der Identitaet - mit int-Timestamps (exp/iat als Epoch-Sekunden)."""
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(sub),
            "tenant_id": str(tenant_id),
            "email": "test.user@zeitralle.local",
            "role": "authenticated",  # Rolle kommt aus der DB, nicht aus dem Token
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "iat": int(now.timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Rate-Limiter-Zähler vor und nach jedem Test leeren.

    Der Limiter hängt an app.state und zählt pro IP und Endpunkt. Ohne
    Reset würde der Export (5/min) die Requests aller Tests dieser Datei
    zusammenzählen - der Limit-Test wäre dann von der Testreihenfolge
    abhängig.
    """
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def auth_headers(test_user_id, test_tenant_id):
    """Authorization-Header der Test-Identität (mitarbeiter aus der DB)."""
    return {"Authorization": f"Bearer {_token(test_user_id, test_tenant_id)}"}


@pytest.fixture
def other_auth_headers(other_user_id, test_tenant_id):
    """Authorization-Header der zweiten Test-Identität (für Isolationstests)."""
    return {"Authorization": f"Bearer {_token(other_user_id, test_tenant_id)}"}


# =============================================================================
# GDPR EXPORT ENDPOINT TESTS
# =============================================================================


def test_gdpr_export_json_format(client, auth_headers):
    """
    Test: GDPR Export im JSON-Format

    Should:
    - Return 200 OK
    - Return JSON content
    - Include all required data categories
    - Have correct Content-Disposition header
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={"format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    # Check Content-Type
    assert "application/json" in response.headers.get("content-type", "")

    # Check Content-Disposition header
    assert "attachment" in response.headers.get("content-disposition", "")
    assert "gdpr-export" in response.headers.get("content-disposition", "")

    # Check if response is valid JSON
    try:
        data = json.loads(response.content)
        assert "export_timestamp" in data
        assert "user_id" in data
        assert "tenant_id" in data
    except json.JSONDecodeError:
        pytest.fail("Response is not valid JSON")


def test_gdpr_export_csv_format(client, auth_headers):
    """
    Test: GDPR Export im CSV-Format

    Should:
    - Return 200 OK
    - Return CSV content
    - Have .csv extension in filename
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={"format": "csv"},
        headers=auth_headers,
    )

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    # Check Content-Type
    assert "text/csv" in response.headers.get("content-type", "")

    # Check filename extension
    content_disposition = response.headers.get("content-disposition", "")
    assert ".csv" in content_disposition


def test_gdpr_export_pdf_format(client, auth_headers):
    """
    Test: GDPR Export im PDF-Format

    Should:
    - Return 200 OK
    - Return PDF content
    - Have .pdf extension in filename
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={"format": "pdf"},
        headers=auth_headers,
    )

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    # Check Content-Type
    assert "application/pdf" in response.headers.get("content-type", "")

    # Check filename extension
    content_disposition = response.headers.get("content-disposition", "")
    assert ".pdf" in content_disposition


def test_gdpr_export_invalid_format(client, auth_headers):
    """
    Test: GDPR Export mit ungültigem Format

    Should:
    - Return 422 Unprocessable Entity (validation error)
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={"format": "xml"},  # Invalid format
        headers=auth_headers,
    )

    # Should return 422 Validation Error
    assert response.status_code == 422


def test_gdpr_export_without_authentication(client):
    """
    Test: GDPR Export ohne JWT Token

    Should:
    - Return 401 Unauthorized
    - Not export any data
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(endpoint, params={"format": "json"})

    # Should return 401 Unauthorized
    assert response.status_code == 401


def test_gdpr_export_with_date_filter(client, auth_headers):
    """
    Test: GDPR Export mit Datumsfilter

    Should:
    - Accept date_from and date_to parameters
    - Return 200 OK
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={
            "format": "json",
            "date_from": "2024-01-01T00:00:00Z",
            "date_to": "2024-12-31T23:59:59Z",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"


def test_gdpr_export_custom_categories(client, auth_headers):
    """
    Test: GDPR Export mit selektiven Kategorien

    Should:
    - Accept custom categories
    - Return 200 OK
    """
    endpoint = CUSTOM_EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={
            "format": "json",
            "categories": "stammdaten,zeiterfassung",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"


def test_gdpr_export_custom_invalid_category(client, auth_headers):
    """
    Test: GDPR Export mit ungültiger Kategorie

    Should:
    - Return 400 Bad Request
    """
    endpoint = CUSTOM_EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={
            "format": "json",
            "categories": "invalid_category",
        },
        headers=auth_headers,
    )

    # Should return 400 Bad Request
    assert response.status_code == 400
