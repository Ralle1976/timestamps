"""
Integrationstests fuer den DSGVO-Datenexport (Art. 15 DSGVO).

Contract der App (gelesen aus app/routers/gdpr.py, app/core/auth.py und
app/core/limiter.py):
- Der Export gehoert dem eingeloggten Mitarbeiter. Die Identitaet loest die
  App aus der DB auf (JWT-sub -> mitarbeiter-Zeile), nicht aus dem Token.
  Deshalb benutzen die Fixtures hier die gefixten Kennungen aus dem
  Root-Conftest (test_user_id / test_tenant_id), die der Integration-Conftest
  in die Test-DB seedet.
- /api/v1/gdpr/health ist KEIN oeffentlicher Endpunkt (nicht in
  app/core/public_paths.py) - auch der Health-Check braucht ein Token.
- Das Export-Limit steht in RATE_LIMITS["export"] (app/core/rate_limits.py);
  der Limit-Test liest es von dort. Der Limiter ist ein Prozess-Singleton
  mit MemoryStorage; ohne Reset wuerde der Zaehler die Requests aller
  Tests dieser Datei zusammenzaehlen.
"""
import json

import pytest

from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS

from tests.integration.gdpr_export_fixtures import (  # noqa: F401 — Fixtures
    _token,
    CUSTOM_EXPORT_ENDPOINT,
    EXPORT_ENDPOINT,
    auth_headers,
    other_auth_headers,
    reset_rate_limiter,
)
# =============================================================================
# =============================================================================


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Rate-Limiter-Zähler vor und nach jedem Test leeren.

    Der Limiter hängt an app.state und zählt pro IP und Endpunkt. Ohne
    Reset würde das Export-Limit die Requests aller Tests dieser Datei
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


# =============================================================================
# RATE LIMITING TESTS
# =============================================================================


def test_gdpr_export_rate_limiting(client, auth_headers):
    """
    Test: Rate Limiting für GDPR Export

    Should:
    - Allow as many requests as RATE_LIMITS["export"] permits
    - Block the next request with 429 Too Many Requests
    """
    endpoint = EXPORT_ENDPOINT

    # Grenzwert aus dem Kontrakt lesen - eine feste Zahl hier rottet, sobald
    # app/core/rate_limits.py geaendert wird (5 -> 30 blieb hier unbeachtet).
    limit_str = RATE_LIMITS["export"]
    limit_num = int(limit_str.split("/")[0])

    # Make requests up to limit (should all succeed)
    for i in range(limit_num):
        response = client.get(
            endpoint,
            params={"format": "json"},
            headers=auth_headers,
        )
        # Should NOT be rate limited
        assert response.status_code != 429, f"Request {i+1} was rate limited"

    # Next request should be rate limited
    response = client.get(
        endpoint,
        params={"format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 429


# =============================================================================
# HEALTH CHECK TEST
# =============================================================================


def test_gdpr_health_check(client, auth_headers):
    """
    Test: GDPR Service Health Check

    Should:
    - Return 200 OK
    - Return status "healthy"

    Der Endpunkt ist nicht in app/core/public_paths.py gelistet - die
    Auth-Middleware verlangt also auch für den Health-Check ein Token.
    """
    endpoint = "/api/v1/gdpr/health"

    response = client.get(endpoint, headers=auth_headers)

    assert response.status_code == 200, f"Unexpected status: {response.status_code}"

    data = response.json()
    assert data["status"] == "healthy"
    assert "service" in data
    assert "timestamp" in data


def test_gdpr_health_check_without_auth(client):
    """
    Test: GDPR Service Health Check ohne Token

    Should:
    - Return 401 Unauthorized
    """
    endpoint = "/api/v1/gdpr/health"

    response = client.get(endpoint)

    assert response.status_code == 401


# =============================================================================
# DATA COMPLETENESS TESTS
# =============================================================================


def test_gdpr_export_contains_all_personal_data(client, auth_headers):
    """
    Test: Vollständigkeit des GDPR Exports

    Should:
    - Export ALL personal data categories:
      - Stammdaten (name, email, role)
      - Zeiterfassung (all time entries)
      - Anträge (all leave requests)
      - Arbeitszeitkonto (all monthly accounts)
      - Audit-Log (all user actions)
      - GPS Consents (all consent records)
    """
    endpoint = EXPORT_ENDPOINT

    response = client.get(
        endpoint,
        params={"format": "json"},
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = json.loads(response.content)

    # Check all categories are present
    assert "stammdaten" in data
    assert "zeiterfassung" in data
    assert "antraege" in data
    assert "arbeitszeitkonto" in data
    assert "urlaubskonto" in data
    assert "konto_bewegungen" in data
    assert "audit_log" in data
    assert "gps_consents" in data

    # Check statistics
    assert "total_time_entries" in data
    assert "total_leave_requests" in data
    assert "total_audit_entries" in data

    # Check GDPR information
    assert "data_retention_info" in data
    assert "legal_basis" in data


def test_gdpr_export_custom_urlaubskonto_includes_konto_and_bewegungen(
    client, auth_headers, test_user_id, other_user_id, test_tenant_id
):
    """Regression #101: categories=urlaubskonto liefert nur eigene Urlaubskonten & Bewegungen."""
    import uuid
    from tests.integration.db_support import connect

    conn = connect()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO urlaubskonten
                    (id, tenant_id, user_id, jahr, jahresanspruch_tage, uebertrag_tage, verfallen_am, notiz)
                VALUES
                    (%s, %s, %s, 2026, 30.0, 2.0, '2027-03-31', 'Eigenes Konto'),
                    (%s, %s, %s, 2026, 25.0, 0.0, '2027-03-31', 'Fremdes Konto')
                """,
                (
                    str(uuid.uuid4()), str(test_tenant_id), str(test_user_id),
                    str(uuid.uuid4()), str(test_tenant_id), str(other_user_id),
                ),
            )
            cur.execute(
                """
                INSERT INTO konto_bewegungen
                    (id, tenant_id, user_id, konto_typ, vorgangsart, betrag,
                     periode_jahr, periode_monat, gueltig_am, grund)
                VALUES
                    (%s, %s, %s, 'urlaub', 'uebertrag', 2.00, 2026, 1, '2026-01-01', 'Resturlaub 2025'),
                    (%s, %s, %s, 'ueberstunden', 'korrektur', 5.00, 2026, 1, '2026-01-02', 'Ueberstunden-Korrektur'),
                    (%s, %s, %s, 'urlaub', 'uebertrag', 3.00, 2026, 1, '2026-01-03', 'Fremde Bewegung')
                """,
                (
                    str(uuid.uuid4()), str(test_tenant_id), str(test_user_id),
                    str(uuid.uuid4()), str(test_tenant_id), str(test_user_id),
                    str(uuid.uuid4()), str(test_tenant_id), str(other_user_id),
                ),
            )
    finally:
        conn.close()

    resp = client.get(
        CUSTOM_EXPORT_ENDPOINT,
        params={"format": "json", "categories": "urlaubskonto"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    payload = json.loads(resp.content)
    assert len(payload["urlaubskonto"]) == 1
    assert payload["urlaubskonto"][0]["notiz"] == "Eigenes Konto"
    assert len(payload["konto_bewegungen"]) == 1
    assert payload["konto_bewegungen"][0]["konto_typ"] == "urlaub"
    assert payload["konto_bewegungen"][0]["grund"] == "Resturlaub 2025"

    full = client.get(EXPORT_ENDPOINT, params={"format": "json"}, headers=auth_headers)
    assert full.status_code == 200, full.text
    full_payload = json.loads(full.content)
    assert len(full_payload["urlaubskonto"]) == 1
    assert {b["konto_typ"] for b in full_payload["konto_bewegungen"]} == {"urlaub", "ueberstunden"}


def test_gdpr_export_only_own_data(client, auth_headers, other_auth_headers):
    """
    Test: User kann nur EIGENE Daten exportieren

    Should:
    - NOT export data from other users
    - Respect RLS policies
    - Only include data where user_id = current_user.user_id

    CRITICAL: Sicherheitstest gegen unautorisierten Datenzugriff!
    """
    endpoint = EXPORT_ENDPOINT

    # User 1 export
    response_user1 = client.get(
        endpoint,
        params={"format": "json"},
        headers=auth_headers,
    )

    # User 2 export
    response_user2 = client.get(
        endpoint,
        params={"format": "json"},
        headers=other_auth_headers,
    )

    assert response_user1.status_code == 200
    assert response_user2.status_code == 200

    data_user1 = json.loads(response_user1.content)
    data_user2 = json.loads(response_user2.content)

    # User IDs must be different
    assert data_user1["user_id"] != data_user2["user_id"]

    # Data must be different
    # (In a real test, we would verify that no cross-user data leaks)
    assert data_user1 != data_user2

    # Jeder Export gehört genau dem Mitarbeiter, dessen Token er benutzt
    assert data_user1["stammdaten"]["email"] == "test.user@testbetrieb.de"
    assert data_user2["stammdaten"]["email"] == "test.other@testbetrieb.de"
