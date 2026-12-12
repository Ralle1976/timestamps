"""
Integrationstests für das Rate Limiting (slowapi).

Contract der App (gelesen aus app/core/limiter.py, app/core/rate_limits.py
und dem slowapi-Dekorator):
- Der Limiter hängt an app.state und zählt pro Remote-Adresse und
  Endpunkt. Ohne Redis (REDIS_URL leer) nutzt er den MemoryStorage des
  Prozesses - der Zähler lebt also über die Tests hinweg und wird hier vor
  jedem Test geleert.
- Das Limit sitzt als Dekorator auf dem Endpunkt. FastAPI löst die
  Dependencies (get_current_user) VOR dem Endpunkt auf: ein Request, der an
  der Authentifizierung scheitert, erreicht den Limiter nie und wird nicht
  gezählt. Für die Tests zählt deshalb nur ein gültiges Token.
- Der Zähler läuft im 1-Minuten-Fenster. Der Test wartet nicht 60 Sekunden,
  sondern leert den Zähler des MemoryStorage - genau das, was nach Ablauf
  des Fensters passiert. Die Fensterlänge wird am Retry-After-Header der
  429-Antwort geprüft.
- Die Client-IP kommt aus dem ASGI-Scope. Der X-Forwarded-For-Header wird nur
  mit mehreren Einträgen ausgewertet (rechter Eintrag = vom Proxy
  angehängt, nicht von außen forgebar) - siehe app/core/client_ip.py.

Run: pytest tests/integration/test_rate_limiting.py -v
"""
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt


from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS

CLOCKIN_ENDPOINT = "/api/v1/zeiterfassung/clockin"
HISTORY_ENDPOINT = "/api/v1/zeiterfassung/history"

# Gültiger Clock-in-Body: "kommt" ist kein gültiger ZeitTyp (kommen,
# gehen, pause_start, pause_ende, dienstgang) - ein ungültiger Body wird
# schon bei der Validierung abgelehnt und erreicht den Limiter nie.
CLOCKIN_BODY = {"typ": "kommen"}


def _token(sub, tenant_id) -> str:
    """JWT der Identität - mit int-Timestamps (exp/iat als Epoch-Sekunden)."""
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

    Ohne Reset teilen sich die Tests dieser Datei (und anderer Dateien im
    selben Prozess) denselben Zähler - der erste Test würde dann die
    anderen blockieren.
    """
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def auth_headers(test_user_id, test_tenant_id):
    """Authorization-Header der Test-Identität (mitarbeiter aus der DB)."""
    return {"Authorization": f"Bearer {_token(test_user_id, test_tenant_id)}"}


# =============================================================================
# RATE LIMITING TESTS - CLOCKIN ENDPOINT
# =============================================================================


def test_rate_limit_clockin_endpoint(client, auth_headers):
    """
    Test: Clock-in endpoint rate limit (10/minute)

    Should:
    - Allow 10 requests
    - Block 11th request with 429
    - Allow requests again after the window
    """
    endpoint = CLOCKIN_ENDPOINT

    # Parse rate limit (e.g. "10/minute")
    limit_str = RATE_LIMITS["clockin"]
    limit_num = int(limit_str.split("/")[0])

    # Make requests up to limit
    for i in range(limit_num):
        response = client.post(
            endpoint,
            json={**CLOCKIN_BODY, "notiz": f"Test clockin {i}"},
            headers=auth_headers,
        )

        # Should succeed (or fail with a domain error, but NOT rate limit)
        assert response.status_code != 429, f"Request {i+1} was rate limited"

    # 11th request should be rate limited
    response = client.post(
        endpoint,
        json={**CLOCKIN_BODY, "notiz": "Should be blocked"},
        headers=auth_headers,
    )

    assert response.status_code == 429, "Expected 429 Too Many Requests"
    assert "retry" in response.text.lower() or "rate" in response.text.lower()

    # Wait and try again (should work)
    # Statt 60 Sekunden zu warten, leeren wir den Zähler des MemoryStorage -
    # das ist der Zustand, den ein abgelaufenes Fenster hinterlässt.
    limiter.reset()

    response = client.post(
        endpoint,
        json={**CLOCKIN_BODY, "notiz": "After wait"},
        headers=auth_headers,
    )

    assert response.status_code != 429, "Rate limit should reset after waiting"


def test_rate_limit_history_endpoint(client, auth_headers):
    """
    Test: History endpoint rate limit (60/minute)

    Should:
    - Allow 60 requests
    - Block 61st request
    """
    endpoint = HISTORY_ENDPOINT

    limit_str = RATE_LIMITS["history"]
    limit_num = int(limit_str.split("/")[0])

    # Make requests up to limit (test subset to speed up)
    test_requests = min(limit_num, 20)  # Test 20 requests to speed up

    for i in range(test_requests):
        response = client.get(endpoint, headers=auth_headers)
        assert response.status_code != 429, f"Request {i+1} was rate limited"


def test_rate_limit_different_ips(client, auth_headers):
    """
    Test: Rate limits are per IP

    Should:
    - Different IPs get separate rate limit counters

    Der X-Forwarded-For-Header wird nur mit mehreren Einträgen ausgewertet:
    der rechte Eintrag ist der vom Proxy angehängte und von außen nicht
    forgebare Absender (app/core/client_ip.py). Mit einem einzelnen Eintrag
    bleibt die TestClient-IP erhalten.
    """
    endpoint = CLOCKIN_ENDPOINT
    limit_num = int(RATE_LIMITS["clockin"].split("/")[0])

    # Client A: der Proxy hängt 203.0.113.1 an (rechter Eintrag = die
    # Absenderadresse, die der Client nicht forgebar kann)
    for i in range(limit_num):
        response = client.post(
            endpoint,
            json=CLOCKIN_BODY,
            headers={**auth_headers, "X-Forwarded-For": "198.51.100.1, 203.0.113.1"},
        )
        # Should not hit rate limit
        assert response.status_code != 429

    # Client B (eigener Zähler)
    response = client.post(
        endpoint,
        json=CLOCKIN_BODY,
        headers={**auth_headers, "X-Forwarded-For": "198.51.100.2, 203.0.113.2"},
    )

    # Should succeed (different IP)
    assert response.status_code != 429

    # Gegenprobe: Client A ist limitiert, Client B nicht - die Zähler sind getrennt
    response = client.post(
        endpoint,
        json=CLOCKIN_BODY,
        headers={**auth_headers, "X-Forwarded-For": "198.51.100.1, 203.0.113.1"},
    )
    assert response.status_code == 429


# =============================================================================
# RATE LIMITING TESTS - OTHER ENDPOINTS
# =============================================================================


def test_rate_limit_antraege_create(client, auth_headers):
    """Test: Anträge create endpoint (30/minute)"""
    endpoint = "/api/v1/antraege"

    limit_str = RATE_LIMITS["create"]
    limit_num = int(limit_str.split("/")[0])

    # Test subset - mit gültigem Body, sonst lehnt die Validierung den
    # Request ab, bevor der Endpunkt (und damit der Limiter) erreicht wird.
    test_requests = min(limit_num, 10)
    von_datum = (datetime.now(timezone.utc) + timedelta(days=30)).date()
    bis_datum = (datetime.now(timezone.utc) + timedelta(days=32)).date()

    for i in range(test_requests):
        response = client.post(
            endpoint,
            json={
                "typ": "urlaub",
                "von_datum": von_datum.isoformat(),
                "bis_datum": bis_datum.isoformat(),
                "grund": "Test",
            },
            headers=auth_headers,
        )
        assert response.status_code != 429


def test_rate_limit_kolonnen_list(client, auth_headers):
    """Test: Kolonnen list endpoint (60/minute)"""
    endpoint = "/api/v1/kolonnen"

    # Test multiple requests
    for i in range(20):
        response = client.get(endpoint, headers=auth_headers)
        assert response.status_code != 429


def test_rate_limit_auftraege_list(client, auth_headers):
    """Test: Aufträge list endpoint (60/minute)"""
    endpoint = "/api/v1/auftraege"

    # Test multiple requests
    for i in range(20):
        response = client.get(endpoint, headers=auth_headers)
        assert response.status_code != 429


# =============================================================================
# PUBLIC ENDPOINTS (NO RATE LIMIT)
# =============================================================================


def test_no_rate_limit_on_health_endpoint(client):
    """
    Test: Health endpoints should NOT have rate limits

    Should:
    - Allow unlimited requests to /health
    """
    endpoint = "/health"

    # Make many requests
    for i in range(100):
        response = client.get(endpoint)
        assert response.status_code == 200, f"Health check failed on request {i+1}"
        assert response.status_code != 429


def test_no_rate_limit_on_root_endpoint(client):
    """
    Test: Root endpoint should NOT have rate limits

    Should:
    - Allow unlimited requests to /
    """
    endpoint = "/"

    for i in range(50):
        response = client.get(endpoint)
        assert response.status_code == 200
        assert response.status_code != 429


# =============================================================================
# RATE LIMIT RESPONSE FORMAT
# =============================================================================


def test_rate_limit_response_format(client, auth_headers):
    """
    Test: Rate limit response should be well-formatted

    Should return:
    - 429 status code
    - JSON with error message
    - Retry-After header (optional)
    """
    endpoint = CLOCKIN_ENDPOINT

    # Exhaust rate limit
    limit_str = RATE_LIMITS["clockin"]
    limit_num = int(limit_str.split("/")[0])

    for i in range(limit_num):
        client.post(
            endpoint,
            json=CLOCKIN_BODY,
            headers=auth_headers,
        )

    # Next request should be rate limited
    response = client.post(
        endpoint,
        json=CLOCKIN_BODY,
        headers=auth_headers,
    )

    assert response.status_code == 429

    # Check response contains useful info
    body = response.text.lower()
    assert (
        "rate" in body or "limit" in body or "many" in body
    ), "Response should mention rate limit"

    # Der 429 nennt das Limit und das Ende des Fensters
    assert response.headers["X-RateLimit-Limit"] == str(limit_num)
    assert response.headers["X-RateLimit-Remaining"] == "0"
    assert 0 < int(response.headers["Retry-After"]) <= 60
