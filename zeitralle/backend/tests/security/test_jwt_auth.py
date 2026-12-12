"""
TimeStamps Backend - JWT Authentication Security Tests
Tests for Finding #1: JWT Authentication vulnerabilities

Test Coverage:
- ✓ Request without token → 401
- ✓ Request with invalid token → 401
- ✓ Request with valid token → 200
- ✓ Token with wrong tenant_id → 403
- ✓ Expired token → 401
- ✓ Token signed with wrong secret → 401
- ✓ Token without tenant_id → 401
- ✓ Malformed Authorization header → 401
"""
import pytest
from fastapi import status
from fastapi.testclient import TestClient


# =============================================================================
# TEST: No Authentication
# =============================================================================


def test_request_without_token_returns_401(client: TestClient):
    """
    SECURITY TEST: Request without token should return 401 Unauthorized

    Validates: Finding #1 - JWT Authentication required
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        json={
            "typ": "kommen",
            "notiz": "Test",
        },
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "authorization" in response.json()["detail"].lower() or \
           "missing" in response.json()["detail"].lower()


def test_request_with_missing_bearer_prefix_returns_401(
    client: TestClient,
    valid_token: str,
):
    """
    SECURITY TEST: Token without 'Bearer ' prefix should be rejected

    Validates: Proper Authorization header format enforcement
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers={"Authorization": valid_token},  # Missing "Bearer "
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# =============================================================================
# TEST: Invalid Tokens
# =============================================================================


def test_request_with_invalid_token_returns_401(
    client: TestClient,
    auth_headers_invalid,
):
    """
    SECURITY TEST: Malformed JWT token should return 401

    Validates: Finding #1 - Token validation
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers_invalid,
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "invalid" in response.json()["detail"].lower() or \
           "token" in response.json()["detail"].lower()


def test_request_with_wrong_secret_returns_401(
    client: TestClient,
    auth_headers_wrong_secret,
):
    """
    SECURITY TEST: Token signed with wrong secret should be rejected

    Validates: Finding #1 - JWT signature verification
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers_wrong_secret,
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_request_with_expired_token_returns_401(
    client: TestClient,
    auth_headers_expired,
):
    """
    SECURITY TEST: Expired token should return 401

    Validates: Finding #1 - Token expiration enforcement
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers_expired,
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "expired" in response.json()["detail"].lower()


# =============================================================================
# TEST: Missing Tenant ID
# =============================================================================


def test_token_without_tenant_claim_unresolvable_identity_is_rejected(
    client: TestClient,
    auth_headers_no_tenant,
    identity_mock,
):
    """
    SECURITY TEST: Token without tenant_id claim needs DB identity

    Validates: Finding #1 - no anonymous pass-through

    Klassifizierung: Veraltete Erwartung. Vor dem Self-Hosting war die
    Annahme "tenant_id-Claim ist Pflicht -> 401". Seit dem Self-Hosting
    (2026-11-19) ist die DB die Autoritaet: der Claim ist nur ein
    Hinweis. Die Security-Eigenschaft bleibt: ohne aufloesbare
    Identitaet (kein Mitarbeiter-Row) gibt es trotzdem 401 — Claims
    allein reichen nie.
    """
    identity_mock.set(None)  # DB kennt den JWT-sub nicht

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers_no_tenant,
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "employee profile" in response.json()["detail"].lower()


def test_token_without_tenant_claim_resolves_via_db(
    client: TestClient,
    auth_headers_no_tenant,
    identity_mock,
    stub_mitarbeiter,
):
    """
    SECURITY TEST: DB-authority auth works without tenant claim

    Validates: Identity resolution (auth_user_id -> mitarbeiter) ersetzt
    den Claim; /auth/me liefert die DB-tenant, nicht den (leeren) Claim.
    """
    identity_mock.set(stub_mitarbeiter)

    response = client.get("/api/v1/auth/me", headers=auth_headers_no_tenant)

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["tenant_id"] == str(stub_mitarbeiter.tenant_id)


# =============================================================================
# TEST: Valid Authentication
# =============================================================================


@pytest.mark.skip(reason="Requires database setup")
def test_request_with_valid_token_returns_200(
    client: TestClient,
    auth_headers,
    valid_clockin_payload,
):
    """
    SECURITY TEST: Valid token should allow access

    Validates: Finding #1 - Successful authentication

    NOTE: This test requires database setup and is skipped by default
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json=valid_clockin_payload,
    )

    assert response.status_code == status.HTTP_200_OK
    assert "id" in response.json()
    assert "timestamp" in response.json()


# =============================================================================
# TEST: Tenant Isolation
# =============================================================================


def test_token_with_wrong_tenant_claim_cannot_change_tenant(
    client: TestClient,
    token_wrong_tenant: str,
    identity_mock,
    stub_mitarbeiter,
):
    """
    SECURITY TEST: A wrong tenant_id claim cannot escalate tenancy

    Validates: Finding #2 - Tenant isolation (DB authority)

    Klassifizierung: Veraltete Erwartung. Früher wurde erwartet, dass
    der Claim-Verstoß zu 403 führt. Seit dem Self-Hosting entscheidet
    die DB: der falsche Claim wird ignoriert, die Identität wird über
    auth_user_id aufgelöst und die TENANT-ID kommt aus dem
    Mitarbeiter-Row — ein Angreifer mit manipuliertem Claim landet
    damit in SEINEM Tenant, nicht im gefälschten.
    """
    identity_mock.set(stub_mitarbeiter)

    headers = {"Authorization": f"Bearer {token_wrong_tenant}"}

    response = client.get("/api/v1/auth/me", headers=headers)

    # Token wird angenommen (Identität ist per DB aufgelöst), aber der
    # Tenant ist der DB-Wert — nicht der gefälschte Claim:
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["tenant_id"] == str(stub_mitarbeiter.tenant_id)
    assert body["tenant_id"] != "22222222-2222-2222-2222-222222222222"


# =============================================================================
# TEST: Public Endpoints
# =============================================================================


def test_public_endpoints_do_not_require_authentication(client: TestClient):
    """
    SECURITY TEST: Public endpoints should be accessible without token

    Validates: Public endpoints are properly configured
    """
    public_endpoints = [
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    ]

    for endpoint in public_endpoints:
        response = client.get(endpoint)
        # Should not return 401 (may return 404 if endpoint doesn't exist)
        assert response.status_code != status.HTTP_401_UNAUTHORIZED, \
            f"Public endpoint {endpoint} should not require authentication"


# =============================================================================
# TEST: Token Extraction from Request
# =============================================================================


@pytest.mark.skip(reason="Requires middleware testing setup")
def test_middleware_sets_user_in_request_state(
    client: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Middleware should set user in request.state

    Validates: Token payload is properly extracted and available in request

    NOTE: This requires custom test setup to inspect request.state
    """
    # This would require a custom endpoint that returns request.state.user
    # or integration testing of the middleware directly
    pass


# =============================================================================
# TEST: Admin Role Enforcement
# =============================================================================


@pytest.mark.skip(reason="Requires database setup and admin endpoints")
def test_admin_endpoints_require_admin_role(
    client: TestClient,
    auth_headers,  # Regular user
    auth_headers_admin,
):
    """
    SECURITY TEST: Admin endpoints should only be accessible to admins

    Validates: Role-based access control (RBAC)
    """
    admin_endpoint = "/api/v1/admin/users"

    # Regular user should get 403
    response = client.get(admin_endpoint, headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN

    # Admin user should get 200
    response = client.get(admin_endpoint, headers=auth_headers_admin)
    assert response.status_code == status.HTTP_200_OK


# =============================================================================
# TEST: Token Audience Validation
# =============================================================================


def test_token_with_wrong_audience_is_rejected(client: TestClient):
    """
    SECURITY TEST: Token with wrong audience claim should be rejected

    Validates: JWT audience validation
    """
    from jose import jwt
    from datetime import datetime, timezone, timedelta
    from app.core.config import settings

    # Create token with wrong audience
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "12345678-1234-1234-1234-123456789012",
        "tenant_id": "87654321-4321-4321-4321-210987654321",
        "email": "test@example.com",
        "role": "authenticated",
        "aud": "wrong_audience",  # Wrong audience
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )

    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=headers,
        json={"typ": "kommen", "notiz": "Test"},
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# =============================================================================
# TEST: Security Headers
# =============================================================================


def test_response_includes_security_headers(client: TestClient):
    """
    SECURITY TEST: Responses should include security headers

    Validates: Security middleware adds proper headers
    """
    response = client.get("/health")

    # Check for security headers
    assert "X-Content-Type-Options" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"

    assert "X-Frame-Options" in response.headers
    assert response.headers["X-Frame-Options"] == "DENY"

    assert "X-XSS-Protection" in response.headers


# =============================================================================
# TEST: Request ID Tracking
# =============================================================================


def test_response_includes_request_id(client: TestClient):
    """
    SECURITY TEST: Responses should include X-Request-ID for tracking

    Validates: Request tracking middleware
    """
    response = client.get("/health")

    assert "X-Request-ID" in response.headers
    # Request ID should be a UUID
    import uuid
    try:
        uuid.UUID(response.headers["X-Request-ID"])
    except ValueError:
        pytest.fail("X-Request-ID should be a valid UUID")
