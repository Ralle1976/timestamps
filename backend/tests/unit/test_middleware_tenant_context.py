"""
TimeStamps Backend - Tenant Context Middleware Tests
Split from test_middleware.py (file-size governance >500 lines)
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import uuid4

import jwt
import pytest
from fastapi import Request, Response
from starlette.datastructures import Headers

from app.core.config import settings
from app.core.middleware import tenant_context_middleware


def _make_jwt(
    *,
    sub: str | None = None,
    tenant_id: str | None = None,
    role: str = "authenticated",
    token_type: str = "access",
    secret: str | None = None,
    exp_delta: timedelta = timedelta(hours=1),
    iss: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, object] = {
        "sub": sub or str(uuid4()),
        "email": "tenant-test@example.invalid",
        "role": role,
        "aud": "authenticated",
        "type": token_type,
        "iss": iss if iss is not None else settings.JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + exp_delta).timestamp()),
    }
    if tenant_id is not None:
        payload["tenant_id"] = tenant_id
    return jwt.encode(
        payload,
        secret if secret is not None else settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


def _mock_request(
    path: str = "/api/v1/zeiterfassung",
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
) -> Mock:
    req = Mock(spec=Request)
    req.method = method
    req.url = Mock()
    req.url.path = path
    req.headers = Headers(headers or {})
    req.state = Mock()
    req.client = Mock()
    req.client.host = "127.0.0.1"
    return req


@pytest.mark.unit
@pytest.mark.asyncio
@pytest.mark.multi_tenant
class TestTenantContextMiddleware:
    """Test Suite für Tenant Context Middleware"""

    async def test_public_path_sets_anonymous_state(self):
        """Test: Öffentliche Pfade passieren anonym ohne Authorization-Header"""
        mock_request = _mock_request("/health")
        mock_response = Response(status_code=200)

        async def mock_call_next(request):
            return mock_response

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert result.status_code == 200
        assert mock_request.state.tenant_id is None
        assert mock_request.state.user_id is None
        assert "X-Tenant-ID" not in result.headers

    async def test_rejects_missing_auth_header_on_protected_path(self):
        """Test: Geschützte Pfade ohne Bearer-Token oder X-API-Key erhalten 401"""
        mock_request = _mock_request("/api/v1/zeiterfassung")
        called = False

        async def mock_call_next(request):
            nonlocal called
            called = True
            return Response(status_code=200)

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert called is False
        assert result.status_code == 401
        assert result.headers.get("www-authenticate") == "Bearer"

    async def test_adds_tenant_id_to_response_header_when_present(self):
        """Test: Tenant-ID aus gültigem JWT wird in state und X-Tenant-ID gesetzt"""
        tenant_id = uuid4()
        user_id = uuid4()
        token = _make_jwt(sub=str(user_id), tenant_id=str(tenant_id))
        mock_request = _mock_request(headers={"Authorization": f"Bearer {token}"})
        mock_response = Response(status_code=200)

        async def mock_call_next(request):
            return mock_response

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert result.status_code == 200
        assert mock_request.state.tenant_id == tenant_id
        assert mock_request.state.user_id == user_id
        assert result.headers["X-Tenant-ID"] == str(tenant_id)

    async def test_no_tenant_header_when_tenant_id_is_none(self):
        """Test: Gültiges JWT ohne tenant_id-Claim setzt tenant_id=None und keinen Header"""
        user_id = uuid4()
        token = _make_jwt(sub=str(user_id), tenant_id=None)
        mock_request = _mock_request(headers={"Authorization": f"Bearer {token}"})
        mock_response = Response(status_code=200)

        async def mock_call_next(request):
            return mock_response

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert result.status_code == 200
        assert mock_request.state.user_id == user_id
        assert mock_request.state.tenant_id is None
        assert "X-Tenant-ID" not in result.headers

    async def test_extracts_tenant_from_jwt(self):
        """Test: Tenant-ID, User-ID und Rolle werden aus dem JWT-Payload extrahiert"""
        tenant_id = uuid4()
        user_id = uuid4()
        token = _make_jwt(sub=str(user_id), tenant_id=str(tenant_id), role="admin")
        mock_request = _mock_request(
            "/api/v1/kolonnen", headers={"Authorization": f"Bearer {token}"}
        )
        observed: dict[str, object] = {}

        async def mock_call_next(request):
            observed["tenant_id"] = request.state.tenant_id
            observed["user_id"] = request.state.user_id
            observed["role"] = request.state.role
            return Response(status_code=200)

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert result.status_code == 200
        assert observed == {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "role": "admin",
        }

    @pytest.mark.parametrize(
        "bad_token",
        [
            "not-a-jwt",
            _make_jwt(secret="wrong-secret-012345678901234567890123456789"),
            _make_jwt(exp_delta=timedelta(minutes=-5)),
            _make_jwt(token_type="refresh"),
            _make_jwt(iss="untrusted-issuer"),
        ],
        ids=["malformed", "wrong-secret", "expired", "refresh-token", "foreign-issuer"],
    )
    async def test_rejects_invalid_jwt(self, bad_token: str):
        """Test: Ungültige, abgelaufene, falsche oder fremde JWTs werden mit 401 abgelehnt"""
        mock_request = _mock_request(headers={"Authorization": f"Bearer {bad_token}"})
        called = False

        async def mock_call_next(request):
            nonlocal called
            called = True
            return Response(status_code=200)

        result = await tenant_context_middleware(mock_request, mock_call_next)

        assert called is False
        assert result.status_code == 401
        assert result.headers.get("www-authenticate") == "Bearer"

    async def test_options_preflight_passes_without_auth_header(self):
        """Test: OPTIONS-Preflight (ohne Authorization) wird nicht mit 401 blockiert.

        Der Browser sendet CORS-Preflights ohne Bearer-Header; blockiert die
        Middleware sie, meldet der Browser einen CORS-Fehler (Antwort ohne
        Access-Control-Allow-Origin) fuer jeden geschuetzten Cross-Origin-Call.
        """
        mock_request = Mock(spec=Request)
        mock_request.method = "OPTIONS"
        mock_request.url = Mock()
        mock_request.url.path = "/api/v1/saetze/qualifikationen"
        mock_request.state = Mock()
        mock_request.headers = Mock()
        mock_request.headers.get = Mock(return_value=None)

        mock_response = Mock(spec=Response)
        mock_response.headers = {}

        passed_downstream = False

        async def mock_call_next(request):
            nonlocal passed_downstream
            passed_downstream = True
            return mock_response

        await tenant_context_middleware(mock_request, mock_call_next)

        assert passed_downstream, (
            "OPTIONS ohne Authorization darf nicht 401 liefern - "
            "es muss zur CORSMiddleware durchgereicht werden"
        )
        # state wird neutral gesetzt (kein gecachter Tenant aus anderen Requests)
        assert mock_request.state.tenant_id is None
        assert mock_request.state.user_id is None
