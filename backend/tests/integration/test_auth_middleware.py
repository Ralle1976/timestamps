"""
Integrationstests der Auth-Middleware.

Contract der App (gelesen aus app/core/auth.py, app/core/identity.py und
app/core/middleware.py):
- Die Identität kommt aus der Datenbank. get_current_user nimmt das JWT-sub,
  sucht die mitarbeiter-Zeile über auth_user_id und liest die Rolle von dort.
  JWT-Rollenclaims werden nicht ausgewertet.
- Die tenant_id im Token ist nur ein Hinweis: fehlt sie oder ist sie falsch,
  gewinnt die DB (resolve_mitarbeiter macht den Mandanten-Scope erst nach dem
  erfolglosen Claim-Versuch).
- Die Token-Fixtures benutzen darum die gefixten Kennungen des Root-Conftests
  (test_user_id / test_tenant_id). Der Integration-Conftest seedet genau
  diese Zeilen in die Test-DB - ein Zufalls-UUID als sub liefe in "No
  employee profile found" (401).

Nicht getestet wird hier der Header-Pfad der 401-Antwort ohne Token: die
Auth-Middleware beantwortet die Anfrage selbst (401), bevor die Middleware
für Security-Header und Request-ID laufen. Siehe
test_full_request_flow_without_token.
"""
import pytest
from datetime import datetime, timedelta, timezone

import jwt

from app.main import app
from app.core.config import settings

# Geschützter Endpunkt, den es wirklich gibt (siehe /api/v1/openapi.json).
PROTECTED_ENDPOINT = "/api/v1/auth/me"

# Sub ohne mitarbeiter-Zeile in der DB -> die App lehnt die Identität ab.
UNKNOWN_SUB = "99999999-9999-9999-9999-999999999999"


def _encode(payload: dict) -> str:
    """JWT mit int-Timestamps signieren (exp/iat als Epoch-Sekunden)."""
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def _payload(sub, tenant_id=None, email="test.user@testbetrieb.de", expires_in=timedelta(hours=1)) -> dict:
    """JWT-Payload mit int-Timestamps.

    expires_in als Dauer: negative Werte ergeben ein abgelaufenes Token.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(sub),
        "email": email,
        "role": "authenticated",  # Rolle kommt aus der DB, nicht aus dem Token
        "aud": "authenticated",
        "exp": int((now + expires_in).timestamp()),
        "iat": int(now.timestamp()),
    }
    if tenant_id is not None:
        payload["tenant_id"] = str(tenant_id)
    return payload


@pytest.fixture
def valid_token(test_user_id, test_tenant_id):
    """Gültiger Token der Test-Identität (mitarbeiter) aus der DB."""
    return _encode(_payload(test_user_id, test_tenant_id))


@pytest.fixture
def expired_token(test_user_id, test_tenant_id):
    """Abgelaufener Token der Test-Identität."""
    return _encode(_payload(test_user_id, test_tenant_id, expires_in=-timedelta(hours=1)))


@pytest.fixture
def invalid_token(test_user_id, test_tenant_id):
    """Token mit falscher Signatur."""
    return jwt.encode(
        _payload(test_user_id, test_tenant_id),
        "wrong_secret",
        algorithm=settings.JWT_ALGORITHM,
    )


@pytest.fixture
def token_without_tenant(test_user_id):
    """Token ohne tenant_id-Claim."""
    return _encode(_payload(test_user_id))


@pytest.fixture
def token_with_wrong_tenant(test_user_id, other_tenant_id):
    """Token mit fremdem tenant_id-Claim."""
    return _encode(_payload(test_user_id, other_tenant_id))


@pytest.fixture
def token_without_profile(test_tenant_id):
    """Token mit gültiger Signatur, aber ohne mitarbeiter-Zeile in der DB."""
    return _encode(_payload(UNKNOWN_SUB, test_tenant_id))


# =============================================================================
# TEST: Public Endpoints (No Auth Required)
# =============================================================================


def test_health_endpoint_no_auth(client):
    """Test that /health works without authentication"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_root_endpoint_no_auth(client):
    """Test that root endpoint works without authentication"""
    response = client.get("/")
    assert response.status_code == 200
    assert "name" in response.json()


def test_docs_endpoint_no_auth(client):
    """Test that /docs works without authentication (if enabled)"""
    response = client.get("/api/v1/docs")
    # Will return 200 in dev/test, 404 in production
    assert response.status_code in [200, 404]


def test_ready_endpoint_no_auth(client):
    """Test that /ready works without authentication"""
    response = client.get("/ready")
    assert response.status_code == 200


# =============================================================================
# TEST: Protected Endpoints (Auth Required)
# =============================================================================


def test_protected_endpoint_with_valid_token(client, valid_token, test_user_id):
    """Test accessing protected endpoint with valid JWT.

    Die Identität löst die App aus der DB auf: die Antwort gehört zum
    Mitarbeiter, dessen Zeile der Integration-Conftest seedet.
    """
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {valid_token}"}
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(test_user_id)


def test_protected_endpoint_without_token(client):
    """Test accessing protected endpoint without JWT token"""
    response = client.get(PROTECTED_ENDPOINT)

    assert response.status_code == 401
    assert "detail" in response.json()
    assert "authorization" in response.json()["detail"].lower()


def test_protected_endpoint_with_malformed_header(client):
    """Test accessing protected endpoint with malformed Authorization header"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": "InvalidFormat"}  # Missing "Bearer "
    )

    assert response.status_code == 401


def test_protected_endpoint_with_empty_bearer(client):
    """Test accessing protected endpoint with empty Bearer token"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": "Bearer "}
    )

    assert response.status_code == 401


# =============================================================================
# TEST: Token Validation
# =============================================================================


def test_expired_token_rejected(client, expired_token):
    """Test that expired tokens are rejected"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {expired_token}"}
    )

    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_invalid_signature_rejected(client, invalid_token):
    """Test that tokens with invalid signatures are rejected"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {invalid_token}"}
    )

    assert response.status_code == 401


def test_token_without_tenant_id_uses_db_tenant(client, token_without_tenant, test_tenant_id):
    """Test that a token without tenant_id claim is accepted.

    Der tenant_id-Claim ist laut app/core/auth.py optional: der Mandant kommt
    aus der mitarbeiter-Zeile. Ein Token ohne Claim wird deshalb nicht
    abgelehnt - der Mandant der DB gilt.
    """
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {token_without_tenant}"}
    )

    assert response.status_code == 200
    assert response.json()["tenant_id"] == str(test_tenant_id)


def test_token_with_wrong_tenant_claim_uses_db_tenant(client, token_with_wrong_tenant, test_tenant_id):
    """Test that the database wins over a wrong tenant_id claim.

    resolve_mitarbeiter probiert den Claim zuerst, fällt dann aber auf die
    unscoped-Suche zurück (Claim-Mismatch wird geloggt).
    """
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {token_with_wrong_tenant}"}
    )

    assert response.status_code == 200
    assert response.json()["tenant_id"] == str(test_tenant_id)


def test_token_without_employee_profile_rejected(client, token_without_profile):
    """Test that a valid token without employee profile is rejected.

    Die DB ist die Identitätsquelle: ohne mitarbeiter-Zeile gibt es keine
    Rolle, also keine Berechtigung.
    """
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {token_without_profile}"}
    )

    assert response.status_code == 401
    assert "No employee profile found" in response.json()["detail"]


def test_completely_invalid_token(client):
    """Test completely malformed JWT token"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": "Bearer not.a.valid.token"}
    )

    assert response.status_code == 401


# =============================================================================
# TEST: Request State (Middleware Sets tenant_id and user_id)
# =============================================================================


def test_middleware_sets_tenant_id_header(client, valid_token, test_tenant_id):
    """Test that middleware sets X-Tenant-ID header in response"""
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {valid_token}"}
    )

    assert response.status_code == 200
    assert response.headers["X-Tenant-ID"] == str(test_tenant_id)


def test_request_id_header_added(client):
    """Test that X-Request-ID header is added to all responses"""
    response = client.get("/health")

    assert "X-Request-ID" in response.headers
    assert len(response.headers["X-Request-ID"]) > 0


# =============================================================================
# TEST: Security Headers
# =============================================================================


def test_security_headers_present(client):
    """Test that security headers are added to responses"""
    response = client.get("/health")

    # Check OWASP recommended headers
    assert "X-Content-Type-Options" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"

    assert "X-Frame-Options" in response.headers
    assert response.headers["X-Frame-Options"] == "DENY"

    assert "X-XSS-Protection" in response.headers

    assert "Strict-Transport-Security" in response.headers
    assert "max-age" in response.headers["Strict-Transport-Security"]

    assert "Referrer-Policy" in response.headers


def test_permissions_policy_header(client):
    """Test that Permissions-Policy header is present"""
    response = client.get("/health")

    assert "Permissions-Policy" in response.headers
    # Should block camera, microphone, etc.
    assert "camera=()" in response.headers["Permissions-Policy"]


# =============================================================================
# TEST: CORS
# =============================================================================


def test_cors_headers_present(client):
    """Test that CORS headers are configured"""
    # Make a request with Origin header
    response = client.get(
        "/health",
        headers={"Origin": "http://localhost:5173"}
    )

    # Should have CORS headers
    assert "access-control-allow-origin" in [h.lower() for h in response.headers.keys()]


def test_cors_headers_on_authenticated_error_responses(client, valid_token, admin_token):
    """Regression #56: 403/404/409/422 auf authentifizierten Routen muessen
    trotz db.rollback()/close() ihren Status und CORS-Header behalten."""
    origin = "http://localhost:5173"
    user_headers = {"Authorization": f"Bearer {valid_token}", "Origin": origin}
    admin_headers = {"Authorization": f"Bearer {admin_token}", "Origin": origin}

    r403 = client.get("/api/v1/settings/mail", headers=user_headers)
    assert r403.status_code == 403, r403.text
    assert r403.headers.get("access-control-allow-origin") == origin

    r404 = client.get(
        "/api/v1/auftraege/00000000-0000-0000-0000-000000000000",
        headers=admin_headers,
    )
    assert r404.status_code == 404, r404.text
    assert r404.headers.get("access-control-allow-origin") == origin

    r_create = client.post(
        "/api/v1/kolonnen",
        json={"name": "CorsConflictTest"},
        headers=admin_headers,
    )
    assert r_create.status_code == 201, r_create.text
    r409 = client.post(
        "/api/v1/kolonnen",
        json={"name": "CorsConflictTest"},
        headers=admin_headers,
    )
    assert r409.status_code == 409, r409.text
    assert r409.headers.get("access-control-allow-origin") == origin

    r422 = client.post("/api/v1/zeiterfassung/clockin", json={}, headers=user_headers)
    assert r422.status_code == 422, r422.text
    assert r422.headers.get("access-control-allow-origin") == origin


# =============================================================================
# TEST: Rate Limiting
# =============================================================================


def test_rate_limit_state_exists(client):
    """Test that rate limiter is configured in app state"""
    assert hasattr(app.state, "limiter")


# =============================================================================
# TEST: Error Handling
# =============================================================================


def test_auth_error_format(client):
    """Test that authentication errors return proper format"""
    response = client.get(PROTECTED_ENDPOINT)

    assert response.status_code == 401
    assert "detail" in response.json()
    assert "WWW-Authenticate" in response.headers
    assert response.headers["WWW-Authenticate"] == "Bearer"


# =============================================================================
# TEST: Different HTTP Methods
# =============================================================================


def test_post_without_auth(client):
    """Test POST request without authentication"""
    response = client.post("/api/v1/zeiterfassung/clockin", json={"typ": "kommen"})

    # Should require authentication
    assert response.status_code == 401


def test_put_without_auth(client):
    """Test PUT request without authentication"""
    response = client.put("/api/v1/arbeitszeitkalender", json={})

    # Should require authentication
    assert response.status_code == 401


def test_delete_without_auth(client):
    """Test DELETE request without authentication"""
    response = client.delete("/api/v1/zeiterfassung/entries/00000000-0000-0000-0000-000000000000")

    # Should require authentication
    assert response.status_code == 401


# =============================================================================
# INTEGRATION TEST: Full Request Flow
# =============================================================================


def test_full_request_flow_with_valid_token(client, valid_token, test_user_id):
    """Test complete request flow with valid authentication"""
    # Decode token to get user_id and tenant_id
    decoded = jwt.decode(
        valid_token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
        audience="authenticated"
    )

    user_id = decoded["sub"]
    tenant_id = decoded["tenant_id"]

    # Make authenticated request
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {valid_token}"}
    )

    # Should not fail with 401
    assert response.status_code != 401

    # The DB resolves the identity, the token only names it
    assert response.json()["id"] == user_id
    assert response.json()["tenant_id"] == tenant_id
    assert user_id == str(test_user_id)

    # Should have security headers
    assert "X-Content-Type-Options" in response.headers

    # Should have request ID
    assert "X-Request-ID" in response.headers


def test_full_request_flow_without_token(client):
    """Test complete request flow without authentication.

    Die Auth-Middleware beantwortet die Anfrage selbst mit 401, bevor die
    Middleware für Security-Header (add_security_headers) und Request-ID
    (log_requests_middleware) durchlaufen. Deshalb hat diese 401-Antwort nur
    den WWW-Authenticate-Header - die Header-Middlewares sehen sie nicht.
    """
    response = client.get(PROTECTED_ENDPOINT)

    # Should fail with 401
    assert response.status_code == 401

    # The auth header is the contract of this response
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert "detail" in response.json()


def test_security_headers_on_unresolved_identity(client, token_without_profile):
    """Test that a 401 from the identity resolution carries the security headers.

    Diese 401 entsteht in der Abhängigkeit (get_current_user), läuft also
    durch die volle Middleware-Kette - anders als die 401 ohne Token.
    """
    response = client.get(
        PROTECTED_ENDPOINT,
        headers={"Authorization": f"Bearer {token_without_profile}"}
    )

    assert response.status_code == 401
    assert "X-Content-Type-Options" in response.headers
    assert "X-Request-ID" in response.headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
