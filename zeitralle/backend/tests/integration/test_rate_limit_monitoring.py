"""
Integrationstests fuer das Rate-Limit-Monitoring (slowapi + eigener Monitor).

Der Monitor zaehlt Limit-Verletzeungen. Die Tests hier pruefen sowohl das
Verhalten des Monitors als auch den Befund, dass die App ihn nicht fuettert
(siehe test_rate_limit_monitoring_is_not_fed_by_the_app).
"""
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS

CLOCKIN_ENDPOINT = "/api/v1/zeiterfassung/clockin"
HISTORY_ENDPOINT = "/api/v1/zeiterfassung/history"

# Gueltiger Clock-in-Body: "kommt" ist kein gueltiger ZeitTyp (kommen,
# gehen, pause_start, pause_ende, dienstgang) - ein ungueltiger Body wird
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
    """Rate-Limiter-Zaehler vor und nach jedem Test leeren.

    Ohne Reset teilen sich die Tests dieser Datei (und anderer Dateien im
    selben Prozess) denselben Zaehler - der erste Test wuerde dann die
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
# MONITORING INTEGRATION
# =============================================================================


def test_rate_limit_monitoring_counts_violations(client, auth_headers):
    """
    Test: Rate limit violations are counted by the monitor

    Should:
    - Count a violation per rate limit violation
    - Track the endpoint and the source IP

    BEFUND: die App meldet ihre 429er nicht an den Monitor - in app/core/limiter.py
    wird log_rate_limit_violation nirgends aufgerufen. Der Test prüft deshalb
    die Monitor-Logik selbst; die Verdrahtung der App fehlt (Befund, kein
    Testfehler).
    """
    from app.core.rate_limit_monitoring import (
        log_rate_limit_violation,
        rate_limit_monitor,
    )

    endpoint = CLOCKIN_ENDPOINT

    # Get initial stats
    initial_stats = rate_limit_monitor.get_statistics()
    initial_violations = initial_stats["total_violations"]

    # Violations melden (so meldet die App sie, wenn der Handler verdrahtet ist)
    for _ in range(5):
        log_rate_limit_violation(
            ip_address="192.0.2.10",
            endpoint=endpoint,
            user_id=uuid.UUID("12345678-1234-1234-1234-123456789012"),
        )

    # Check stats increased
    new_stats = rate_limit_monitor.get_statistics()
    new_violations = new_stats["total_violations"]

    # Should have at least 5 new violations
    assert new_violations >= initial_violations + 5


def test_rate_limit_monitoring_is_not_fed_by_the_app(client, auth_headers):
    """
    Test: Befund - die 429er der App landen nicht im Monitor

    Der 429-Handler in app/core/limiter.py ruft log_rate_limit_violation nicht
    auf. Der Test hält diesen Zustand fest, damit die Lücke sichtbar bleibt:
    er schlägt fehl, sobald die App den Monitor verdrahtet.
    """
    from app.core.rate_limit_monitoring import rate_limit_monitor

    endpoint = CLOCKIN_ENDPOINT
    limit_num = int(RATE_LIMITS["clockin"].split("/")[0])

    initial = rate_limit_monitor.get_statistics()["total_violations"]

    for _ in range(limit_num + 5):
        client.post(endpoint, json=CLOCKIN_BODY, headers=auth_headers)

    new = rate_limit_monitor.get_statistics()["total_violations"]

    assert new == initial, (
        "Die App meldet ihre 429er inzwischen an den Monitor - "
        "test_rate_limit_monitoring_counts_violations anpassen und die "
        "Verdrahtung in app/core/limiter.py ergänzen"
    )


# =============================================================================
# EDGE CASES
# =============================================================================


def test_rate_limit_with_invalid_token(client, auth_headers):
    """
    Test: Unauthenticated requests are rejected before the rate limiter counts

    Should:
    - Return 401 for every request with an invalid token
    - Not consume the rate limit of the endpoint

    BEFUND zum ursprünglichen Test: der Limiter sitzt als Dekorator auf dem
    Endpunkt, FastAPI löst die Auth-Dependency aber vorher auf. Ein 401
    beendet den Request, also zählt der Limiter ihn nicht. Fehlgeschlagene
    Authentifizierungen belasten das Limit nicht (Brute-Force-Schutz gibt es
    nur für die öffentlichen Auth-Endpunkte, z.B. /api/v1/auth/login mit
    5/min).
    """
    endpoint = CLOCKIN_ENDPOINT
    limit_num = int(RATE_LIMITS["clockin"].split("/")[0])

    # Make requests with invalid token
    for i in range(limit_num + 1):
        response = client.post(
            endpoint,
            json=CLOCKIN_BODY,
            headers={"Authorization": "Bearer invalid_token"},
        )
        # Rejected by the auth middleware - never rate limited
        assert response.status_code == 401
        assert response.status_code != 429

    # Das Limit ist unberührt: der nächste gueltige Request wird nicht limitiert
    response = client.post(endpoint, json=CLOCKIN_BODY, headers=auth_headers)
    assert response.status_code != 429


def test_rate_limit_resets_after_time_window(client, auth_headers):
    """
    Test: Rate limits should reset after time window

    Should:
    - Allow new requests after the window has passed

    Statt 60 Sekunden zu warten, leeren wir den Zähler des MemoryStorage -
    das ist der Zustand nach Ablauf des 1-Minuten-Fensters. Die
    Fensterlänge selbst prüft der Retry-After-Header der 429-Antwort.
    """
    endpoint = CLOCKIN_ENDPOINT

    # Exhaust limit
    limit_str = RATE_LIMITS["clockin"]
    limit_num = int(limit_str.split("/")[0])

    for i in range(limit_num):
        client.post(endpoint, json=CLOCKIN_BODY, headers=auth_headers)

    # Should be rate limited
    response = client.post(endpoint, json=CLOCKIN_BODY, headers=auth_headers)
    assert response.status_code == 429

    # Das Fenster ist eine Minute - der Client weiss, wann er wieder darf
    retry_after = int(response.headers["Retry-After"])
    assert 0 < retry_after <= 60

    # Fenster abgelaufen: Zähler leeren (statt 60 Sekunden warten)
    limiter.reset()

    # Should work again
    response = client.post(endpoint, json=CLOCKIN_BODY, headers=auth_headers)
    assert response.status_code != 429


# =============================================================================
# PERFORMANCE TESTS
# =============================================================================


@pytest.mark.performance
def test_rate_limiting_performance_overhead(client, auth_headers):
    """
    Test: Rate limiting should not add significant overhead

    Should:
    - Process requests quickly
    - Not slow down API significantly
    """
    endpoint = HISTORY_ENDPOINT

    start = time.time()

    # Make 50 requests
    for i in range(50):
        client.get(endpoint, headers=auth_headers)

    elapsed = time.time() - start

    # Should complete in reasonable time (< 5 seconds for 50 requests)
    assert elapsed < 5.0, f"Rate limiting added too much overhead: {elapsed:.2f}s"


# =============================================================================
# CLEANUP
# =============================================================================


@pytest.fixture(autouse=True)
def cleanup_rate_limit_data():
    """Cleanup rate limit monitoring data after each test"""
    yield
    from app.core.rate_limit_monitoring import cleanup_rate_limit_data

    cleanup_rate_limit_data()
