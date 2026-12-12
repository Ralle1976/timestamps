"""
TimeStamps Backend - Middleware Unit Tests
Tests für Custom Middleware (Logging, Security, Tenant Context)
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
from fastapi import Request, Response
from starlette.datastructures import Headers
import structlog
import time

from app.core.middleware import (
    log_requests_middleware,
    add_security_headers,
    tenant_context_middleware,
)


@pytest.mark.unit
@pytest.mark.asyncio
class TestLogRequestsMiddleware:
    """Test Suite für Request Logging Middleware"""

    @pytest.mark.skip(reason="caplog doesn't capture structlog properly")
    async def test_logs_request_started(self, caplog):
        """Test: Request Start wird geloggt"""
        # Mock request
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/zeiterfassung"
        mock_request.client.host = "127.0.0.1"

        # Mock call_next
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        # Execute middleware
        with caplog.at_level("INFO"):
            result = await log_requests_middleware(mock_request, mock_call_next)

        # Verify logging
        assert "request_started" in caplog.text or "GET" in caplog.text
        assert result == mock_response

    @pytest.mark.skip(reason="caplog doesn't capture structlog properly")
    async def test_logs_request_completed(self, caplog):
        """Test: Request Completion wird geloggt"""
        mock_request = Mock(spec=Request)
        mock_request.method = "POST"
        mock_request.url.path = "/api/v1/auth/login"
        mock_request.client.host = "198.51.100.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 201
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        with caplog.at_level("INFO"):
            result = await log_requests_middleware(mock_request, mock_call_next)

        assert "request_completed" in caplog.text or "201" in caplog.text

    async def test_adds_request_id_to_response(self):
        """Test: Request-ID wird zum Response-Header hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/health"
        mock_request.client.host = "127.0.0.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await log_requests_middleware(mock_request, mock_call_next)

        # Check if X-Request-ID was added
        assert "X-Request-ID" in mock_response.headers

    @pytest.mark.skip(reason="caplog doesn't capture structlog properly")
    async def test_measures_request_duration(self, caplog):
        """Test: Request-Dauer wird gemessen"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/kolonnen"
        mock_request.client.host = "127.0.0.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            # Simulate slow processing
            await asyncio.sleep(0.1)
            return mock_response

        import asyncio
        with caplog.at_level("INFO"):
            result = await log_requests_middleware(mock_request, mock_call_next)

        # Duration should be logged
        assert "duration_ms" in caplog.text or "ms" in caplog.text

    async def test_handles_missing_client_gracefully(self):
        """Test: Fehlender Client wird gracefully gehandled"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/test"
        mock_request.client = None  # No client info

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        # Should not raise exception
        result = await log_requests_middleware(mock_request, mock_call_next)
        assert result == mock_response


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.security
class TestSecurityHeadersMiddleware:
    """Test Suite für Security Headers Middleware"""

    async def test_adds_x_content_type_options(self):
        """Test: X-Content-Type-Options Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert mock_response.headers["X-Content-Type-Options"] == "nosniff"

    async def test_adds_x_frame_options(self):
        """Test: X-Frame-Options Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert mock_response.headers["X-Frame-Options"] == "DENY"

    async def test_adds_x_xss_protection(self):
        """Test: X-XSS-Protection Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert mock_response.headers["X-XSS-Protection"] == "1; mode=block"

    async def test_adds_hsts_header(self):
        """Test: Strict-Transport-Security Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert "Strict-Transport-Security" in mock_response.headers
        assert "max-age=31536000" in mock_response.headers["Strict-Transport-Security"]

    async def test_adds_referrer_policy(self):
        """Test: Referrer-Policy Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert mock_response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    async def test_adds_permissions_policy(self):
        """Test: Permissions-Policy Header wird hinzugefügt"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        assert "Permissions-Policy" in mock_response.headers

    async def test_all_security_headers_present(self):
        """Test: Alle wichtigen Security Headers sind vorhanden"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await add_security_headers(mock_request, mock_call_next)

        required_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection",
            "Strict-Transport-Security",
            "Referrer-Policy",
            "Permissions-Policy"
        ]

        for header in required_headers:
            assert header in mock_response.headers, f"Missing header: {header}"


@pytest.mark.unit
@pytest.mark.integration
class TestMiddlewareIntegration:
    """Integration Tests für Middleware-Stack"""

    @pytest.mark.skip(reason="Requires full app setup")
    async def test_middleware_order(self):
        """Test: Middleware wird in korrekter Reihenfolge ausgeführt"""
        # TODO: Test dass Middleware in richtiger Reihenfolge läuft:
        # 1. CORS
        # 2. GZip
        # 3. Logging
        # 4. Security Headers
        # 5. Tenant Context
        pass

    @pytest.mark.skip(reason="Requires full app setup")
    async def test_middleware_error_handling(self):
        """Test: Middleware behandelt Fehler korrekt"""
        # TODO: Test dass Fehler in einem Middleware andere nicht blockiert
        pass


@pytest.mark.unit
class TestMiddlewarePerformance:
    """Performance Tests für Middleware"""

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_logging_middleware_performance(self):
        """Test: Logging Middleware Performance

        Median ueber mehrere Laeufe: der alte Single-Shot-Assert (<1ms)
        flakte abhaengig von Maschinenlast (gemessen p90 ~1.5ms, max ~4ms
        bei Median 0.46ms — reiner Konsolen-/Scheduler-Jitter).
        """
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/test"
        mock_request.client.host = "127.0.0.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        durations = []
        for _ in range(20):
            start = time.perf_counter()
            await log_requests_middleware(mock_request, mock_call_next)
            durations.append(time.perf_counter() - start)

        durations.sort()
        median = durations[len(durations) // 2]

        # Median muss deutlich unter typischen Request-Budgets bleiben
        assert median < 0.002, f"Middleware too slow: {median * 1000}ms"

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_security_headers_middleware_performance(self):
        """Test: Security Headers Middleware Performance"""
        mock_request = Mock(spec=Request)
        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        start = time.perf_counter()
        await add_security_headers(mock_request, mock_call_next)
        duration = time.perf_counter() - start

        # Should add headers almost instantly
        assert duration < 0.001, f"Security headers too slow: {duration * 1000}ms"


@pytest.mark.unit
class TestMiddlewareEdgeCases:
    """Edge Case Tests für Middleware"""

    @pytest.mark.asyncio
    async def test_handles_very_long_url(self):
        """Test: Sehr lange URLs werden korrekt geloggt"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/test/" + "a" * 2000  # Very long path
        mock_request.client.host = "127.0.0.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        # Should not crash
        result = await log_requests_middleware(mock_request, mock_call_next)
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_handles_special_characters_in_path(self):
        """Test: Spezialzeichen im Path werden korrekt gehandled"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/api/v1/test/äöü?param=🚀"
        mock_request.client.host = "127.0.0.1"

        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.headers = {}

        async def mock_call_next(request):
            return mock_response

        result = await log_requests_middleware(mock_request, mock_call_next)
        assert result == mock_response

    @pytest.mark.asyncio
    async def test_handles_exception_in_next_middleware(self):
        """Test: Exception in nachfolgendem Middleware wird korrekt behandelt"""
        mock_request = Mock(spec=Request)
        mock_request.method = "GET"
        mock_request.url.path = "/test"
        mock_request.client.host = "127.0.0.1"

        async def mock_call_next_with_error(request):
            raise ValueError("Test error")

        # Should propagate exception
        with pytest.raises(ValueError, match="Test error"):
            await log_requests_middleware(mock_request, mock_call_next_with_error)

@pytest.mark.unit
@pytest.mark.asyncio
class TestCorsPreflight:
    """CORS-Preflight (OPTIONS) trägt per Spec nie einen Authorization-Header.
    Die tenant_context_middleware sitzt AUSSERHALB von CORSMiddleware —
    beantwortet sie OPTIONS selbst, geht ein 401 ohne CORS-Header raus und
    der Browser blockt jeden Preflight (jede Cross-Origin-Dev-Setup)."""

    def _options_request(self, path: str) -> Mock:
        mock_request = Mock(spec=Request)
        mock_request.method = "OPTIONS"
        mock_request.url = Mock()
        mock_request.url.path = path
        mock_request.state = Mock()
        mock_request.headers = {
            "Authorization": None,
            "access-control-request-method": "GET",
        }
        return mock_request

    async def test_preflight_passes_through_without_auth(self):
        aufgerufen = []

        async def mock_call_next(request):
            aufgerufen.append(request)
            return Response(status_code=200)

        result = await tenant_context_middleware(self._options_request("/api/v1/zeiterfassung/history"), mock_call_next)

        assert result.status_code == 200
        assert len(aufgerufen) == 1

    async def test_preflight_sets_anonymous_state(self):
        captured = {}

        async def mock_call_next(request):
            captured["state"] = request.state
            return Response(status_code=200)

        await tenant_context_middleware(self._options_request("/api/v1/kolonnen"), mock_call_next)

        assert captured["state"].tenant_id is None
        assert captured["state"].user_id is None
        assert captured["state"].user is None


@pytest.mark.unit
@pytest.mark.asyncio
class TestCORSPrueflichtDurchreichen:
    """CORS-Preflights muessen die Tenant-Middleware unauthentifiziert passieren."""

    async def test_preflight_options_wird_durchgereicht(self):
        req = Mock(spec=Request)
        req.method = "OPTIONS"
        req.url = Mock()
        req.url.path = "/api/v1/auth/me"
        req.headers = Headers({"access-control-request-method": "GET"})
        req.state = Mock()
        req.client = None

        marker = {"called": False}
        async def call_next(_):
            marker["called"] = True
            return Mock(spec=Response)

        result = await tenant_context_middleware(req, call_next)
        assert marker["called"] is True
        assert not hasattr(result, "status_code") or getattr(result, "status_code", 200) != 401
