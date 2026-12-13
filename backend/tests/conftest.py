"""
TimeStamps Backend - Pytest Configuration & Fixtures
Provides shared test fixtures for security testing
"""
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
import uuid
from typing import Dict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# VOR dem Import der App: app.core.config braucht DATABASE_URL und
# JWT_SECRET, sonst scheitert schon die Collection.
#
# Wer nichts setzt und keine .env hat, bekommt die lokale Test-DB - der
# Aufbau passiert in scripts/bootstrap_test_db.py. Wer eine .env hat,
# behaelt sie: die Umgebungsvariable hat sonst Vorrang vor der Datei und
# wuerde die Entwicklungsumgebung ueberschreiben.
from scripts.testdb.database import default_url as _default_database_url  # noqa: E402

if not (BACKEND_ROOT / ".env").exists():
    os.environ.setdefault(
        "JWT_SECRET", "test-only-placeholder-not-a-secret-0123456789"
    )
    os.environ.setdefault("DATABASE_URL", _default_database_url())

from app.main import app  # noqa: E402 — muss nach den os.environ-Defaults
from app.core.config import settings  # noqa: E402

from tests.fixtures import jwt_helpers  # noqa: E402


def _sign(claims: Dict) -> str:
    """Signiert einen Payload mit dem Test-Schluessel."""
    return jwt_helpers.encode(claims, settings.JWT_SECRET, settings.JWT_ALGORITHM)


# =============================================================================
# TEST CLIENT FIXTURE
# =============================================================================


@pytest.fixture
def client():
    """FastAPI test client"""
    return TestClient(app)


# =============================================================================
# JWT TOKEN FIXTURES
# =============================================================================


@pytest.fixture
def test_user_id() -> uuid.UUID:
    """Test user ID"""
    return uuid.UUID("12345678-1234-1234-1234-123456789012")


@pytest.fixture
def test_tenant_id() -> uuid.UUID:
    """Test tenant ID"""
    return uuid.UUID("87654321-4321-4321-4321-210987654321")


@pytest.fixture
def other_user_id() -> uuid.UUID:
    """Other user ID for isolation tests"""
    return uuid.UUID("11111111-1111-1111-1111-111111111111")


@pytest.fixture
def other_tenant_id() -> uuid.UUID:
    """Other tenant ID for isolation tests"""
    return uuid.UUID("22222222-2222-2222-2222-222222222222")


@pytest.fixture
def valid_token_payload(test_user_id: uuid.UUID, test_tenant_id: uuid.UUID) -> Dict:
    """Valid JWT token payload"""
    return jwt_helpers.payload(test_user_id, test_tenant_id)


@pytest.fixture
def valid_token(valid_token_payload: Dict) -> str:
    """Generate valid JWT token"""
    return _sign(valid_token_payload)


@pytest.fixture
def expired_token(test_user_id: uuid.UUID, test_tenant_id: uuid.UUID) -> str:
    """Generate expired JWT token"""
    return _sign(jwt_helpers.expired_payload(test_user_id, test_tenant_id))


@pytest.fixture
def token_wrong_tenant(test_user_id: uuid.UUID, other_tenant_id: uuid.UUID) -> str:
    """Generate token with different tenant_id"""
    return _sign(jwt_helpers.payload(test_user_id, other_tenant_id))


@pytest.fixture
def token_no_tenant(test_user_id: uuid.UUID) -> str:
    """Generate token without tenant_id claim"""
    return _sign(jwt_helpers.payload(test_user_id))


@pytest.fixture
def invalid_token() -> str:
    """Invalid JWT token (malformed)"""
    return "invalid.jwt.token"


@pytest.fixture
def token_wrong_secret(test_user_id: uuid.UUID, test_tenant_id: uuid.UUID) -> str:
    """Token signed with wrong secret"""
    return jwt_helpers.encode(
        jwt_helpers.payload(test_user_id, test_tenant_id),
        "wrong_secret_key",  # Wrong secret!
        settings.JWT_ALGORITHM,
    )


@pytest.fixture
def admin_token(test_user_id: uuid.UUID, test_tenant_id: uuid.UUID) -> str:
    """Generate admin JWT token"""
    return _sign(
        jwt_helpers.payload(
            test_user_id, test_tenant_id, email="admin@example.com", role="admin"
        )
    )


# =============================================================================
# AUTHORIZATION HEADER FIXTURES
# =============================================================================


@pytest.fixture
def auth_headers(valid_token: str) -> Dict[str, str]:
    """Valid authorization headers"""
    return {"Authorization": f"Bearer {valid_token}"}


@pytest.fixture
def auth_headers_expired(expired_token: str) -> Dict[str, str]:
    """Authorization headers with expired token"""
    return {"Authorization": f"Bearer {expired_token}"}


@pytest.fixture
def auth_headers_invalid(invalid_token: str) -> Dict[str, str]:
    """Authorization headers with invalid token"""
    return {"Authorization": f"Bearer {invalid_token}"}


@pytest.fixture
def auth_headers_wrong_secret(token_wrong_secret: str) -> Dict[str, str]:
    """Authorization headers with token signed by wrong secret"""
    return {"Authorization": f"Bearer {token_wrong_secret}"}


@pytest.fixture
def auth_headers_no_tenant(token_no_tenant: str) -> Dict[str, str]:
    """Authorization headers with token missing tenant_id"""
    return {"Authorization": f"Bearer {token_no_tenant}"}


@pytest.fixture
def auth_headers_admin(admin_token: str) -> Dict[str, str]:
    """Admin authorization headers"""
    return {"Authorization": f"Bearer {admin_token}"}


# =============================================================================
# PAYLOAD FIXTURES
# =============================================================================


@pytest.fixture
def valid_clockin_payload() -> Dict:
    """Valid clock-in request payload"""
    return {
        "typ": "kommen",
        "notiz": "Test clock-in",
        "auftrag_id": None,
        "kolonne_id": None,
        "gps_lat": None,
        "gps_lng": None,
        "gps_consent": False,
        "gps_zweck": None,
    }


@pytest.fixture
def xss_payload() -> Dict:
    """Clock-in payload with XSS attempt"""
    return {
        "typ": "kommen",
        "notiz": "<script>alert('XSS')</script>",
        "auftrag_id": None,
        "kolonne_id": None,
        "gps_lat": None,
        "gps_lng": None,
        "gps_consent": False,
        "gps_zweck": None,
    }


@pytest.fixture
def sql_injection_payload() -> Dict:
    """Clock-in payload with SQL injection attempt"""
    return {
        "typ": "kommen",
        "notiz": "'; DROP TABLE zeiteintraege; --",
        "auftrag_id": None,
        "kolonne_id": None,
        "gps_lat": None,
        "gps_lng": None,
        "gps_consent": False,
        "gps_zweck": None,
    }


@pytest.fixture
def gps_without_consent_payload() -> Dict:
    """Clock-in with GPS but no consent"""
    return {
        "typ": "kommen",
        "notiz": "Test",
        "auftrag_id": None,
        "kolonne_id": None,
        "gps_lat": 47.3769,
        "gps_lng": 8.5417,
        "gps_consent": False,  # No consent!
        "gps_zweck": None,
    }


# =============================================================================
# MOCK DATABASE FIXTURES
# =============================================================================


@pytest.fixture
def mock_db_session():
    """
    Mock database session
    TODO: Replace with actual test database
    """
    # For now, return None
    # In production, use:
    # - pytest-postgresql for real PostgreSQL test DB
    # - or SQLAlchemy in-memory SQLite for unit tests
    return None
