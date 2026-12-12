"""
Integrationstests fuer die DSGVO-Datenuebersicht (Art. 15 DSGVO).

Neben dem Export liefert die App zwei Auskunft-Endpunkte: den
Datenverbrauch und die Zusammenfassung der eigenen Daten. Beide sind
eigener Gegenstand und stehen deshalb in einer eigenen Datei.
"""
import json
from datetime import datetime, timedelta, timezone

import pytest

from app.core.limiter import limiter

from tests.integration.gdpr_export_fixtures import (  # noqa: F401 — Fixtures
    _token,
    CUSTOM_EXPORT_ENDPOINT,
    EXPORT_ENDPOINT,
    auth_headers,
    other_auth_headers,
    reset_rate_limiter,
)

# =============================================================================
# DATA USAGE INFO ENDPOINT TESTS
# =============================================================================


def test_gdpr_data_usage_info(client, auth_headers):
    """
    Test: Datennutzungsinformationen (Art. 13/14 DSGVO)

    Should:
    - Return 200 OK
    - Return JSON with GDPR information
    - Include categories, retention periods, rights, contact
    """
    endpoint = "/api/v1/gdpr/data-usage-info"

    response = client.get(endpoint, headers=auth_headers)

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    data = response.json()

    # Check required fields
    assert "categories" in data
    assert "retention_periods" in data
    assert "recipients" in data
    assert "rights" in data
    assert "contact" in data
    assert "last_updated" in data

    # Check data types
    assert isinstance(data["categories"], list)
    assert isinstance(data["retention_periods"], dict)
    assert isinstance(data["recipients"], list)
    assert isinstance(data["rights"], list)
    assert isinstance(data["contact"], dict)


def test_gdpr_data_usage_info_without_auth(client):
    """
    Test: Datennutzungsinformationen ohne Authentifizierung

    Should:
    - Return 401 Unauthorized
    """
    endpoint = "/api/v1/gdpr/data-usage-info"

    response = client.get(endpoint)

    # Should return 401 Unauthorized
    assert response.status_code == 401


# =============================================================================
# DATA SUMMARY ENDPOINT TESTS
# =============================================================================


def test_gdpr_my_data_summary(client, auth_headers):
    """
    Test: Datenübersicht (Summary ohne vollständigen Export)

    Should:
    - Return 200 OK
    - Return JSON with statistics
    - Include time entries count, leave requests count, etc.
    """
    endpoint = "/api/v1/gdpr/my-data-summary"

    response = client.get(endpoint, headers=auth_headers)

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    data = response.json()

    # Check required fields
    assert "user_id" in data
    assert "tenant_id" in data
    assert "statistics" in data

    # Check statistics
    stats = data["statistics"]
    assert "total_time_entries" in stats
    assert "total_leave_requests" in stats
    assert "total_audit_entries" in stats


def test_gdpr_my_data_summary_without_auth(client):
    """
    Test: Datenübersicht ohne Authentifizierung

    Should:
    - Return 401 Unauthorized
    """
    endpoint = "/api/v1/gdpr/my-data-summary"

    response = client.get(endpoint)

    # Should return 401 Unauthorized
    assert response.status_code == 401
