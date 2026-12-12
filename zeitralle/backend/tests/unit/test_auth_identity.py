"""
Unit-Tests fuer das zentrale Identity-Mapping
(app/core/identity.py + app/core/auth.py get_current_user).

Kernvertrag: JWT-sub ist die Supabase auth_user_id; die Datenbank ist die
Autoritaet fuer mitarbeiter.id und tenant_id (FK-sichere Schreibpfade).
Der tenant_id-Claim ist optional (Supabase-Hook nicht konfiguriert) —
bei Abweichung gewinnt die DB.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from jose import jwt

from app.core.auth import (
    AuthError,
    TokenPayload,
    get_current_user,
    require_admin,
)
from app.core.config import settings
from app.core.middleware import tenant_context_middleware

TENANT_A = uuid4()
TENANT_B = uuid4()
FUTURE_EXP = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())


def make_token(sub, tenant_id=None, expired=False):
    """JWT wie Supabase ihn ausstellt (aud=authenticated, tenant optional)."""
    delta = timedelta(hours=-1) if expired else timedelta(hours=1)
    payload = {
        "sub": str(sub),
        "email": "test@example.com",
        "role": "authenticated",
        "aud": "authenticated",
        "exp": int((datetime.now(timezone.utc) + delta).timestamp()),
    }
    if tenant_id is not None:
        payload["tenant_id"] = str(tenant_id)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def mitarbeiter_row(
    mid=None, tenant_id=None, auth_user_id=None, rolle="mitarbeiter", is_active=True
):
    return SimpleNamespace(
        id=mid or uuid4(),
        tenant_id=tenant_id or TENANT_A,
        auth_user_id=auth_user_id,
        rolle=rolle,
        is_active=is_active,
    )


def fake_db(query_results):
    """AsyncSession-Mock: execute() liefert je Query ein scalars().first()-Ergebnis."""
    results = iter(query_results)
    session = MagicMock()

    async def execute(_stmt):
        value = next(results, None)
        result = MagicMock()
        result.scalars.return_value.first.return_value = value
        return result

    session.execute = AsyncMock(side_effect=execute)
    return session


def fake_request(path="/api/v1/zeiterfassung/clock-in"):
    request = MagicMock(spec=Request)
    request.url.path = path
    request.state = SimpleNamespace()
    request.client = None
    return request


async def run_get_current_user(token, query_results):
    db = fake_db(query_results)
    request = fake_request()
    payload = await get_current_user(
        request=request,
        credentials=SimpleNamespace(credentials=token),
        db=db,
    )
    return payload, request


# === get_current_user: Identitaetsaufloesung ===


@pytest.mark.unit
@pytest.mark.asyncio
class TestGetCurrentUserResolution:

    async def test_auth_user_id_wird_auf_mitarbeiter_id_aufgeloest(self):
        """auth_user_id != mitarbeiter.id: FK-Schreibpfade sehen mitarbeiter.id."""
        auth_uid, mid = uuid4(), uuid4()
        m = mitarbeiter_row(mid=mid, tenant_id=TENANT_A, auth_user_id=auth_uid)
        payload, request = await run_get_current_user(make_token(auth_uid), [m])

        assert payload.auth_user_id == auth_uid
        assert payload.user_id == mid
        assert payload.tenant_id == TENANT_A
        assert payload.mitarbeiter is m
        # request.state konsistent mit der aufgeloesten Identitaet
        assert request.state.user_id == mid
        assert request.state.tenant_id == TENANT_A
        assert request.state.user is payload

    async def test_fehlender_tenant_claim_kein_401(self):
        """Ohne tenant_id-Claim (Supabase-Hook nicht konfiguriert) muss
        die Aufloesung klappen — bisher flog hier validate() mit 401."""
        auth_uid = uuid4()
        m = mitarbeiter_row(auth_user_id=auth_uid)
        payload, _ = await run_get_current_user(make_token(auth_uid), [m])

        assert payload.user_id == m.id
        assert payload.tenant_id == TENANT_A

    async def test_tenant_aus_db_gewinnt_gegen_abweichenden_claim(self):
        """Claim nennt Tenant B, Mitarbeiter liegt in Tenant A:
        DB gewinnt (Stufe-3-Lookup), payload.tenant_id = DB-Tenant."""
        auth_uid = uuid4()
        m = mitarbeiter_row(tenant_id=TENANT_A, auth_user_id=auth_uid)
        payload, _ = await run_get_current_user(
            make_token(auth_uid, tenant_id=TENANT_B), [None, None, m]
        )

        assert payload.tenant_id == TENANT_A
        assert payload.user_id == m.id

    async def test_korrekter_claim_laeuft_scoped(self):
        """Claim == DB-Tenant: erster (scoped) Lookup trifft, 1 Query."""
        auth_uid = uuid4()
        m = mitarbeiter_row(tenant_id=TENANT_A, auth_user_id=auth_uid)
        payload, _ = await run_get_current_user(
            make_token(auth_uid, tenant_id=TENANT_A), [m]
        )

        assert payload.user_id == m.id
        assert payload.tenant_id == TENANT_A

    async def test_legacy_zeilen_sub_gleicht_mitarbeiter_id(self):
        """Bestandszeilen ohne auth_user_id: Fallback ueber mitarbeiter.id."""
        mid = uuid4()
        m = mitarbeiter_row(mid=mid, auth_user_id=None)
        payload, _ = await run_get_current_user(make_token(mid), [None, m])

        assert payload.user_id == mid
        assert payload.auth_user_id == mid

    async def test_mitarbeiter_nicht_gefunden_401(self):
        """Unbekannte JWT-sub: 401 mit klarer Meldung, kein stiller Durchlass."""
        with pytest.raises(AuthError) as exc_info:
            await run_get_current_user(make_token(uuid4()), [None, None])

        assert exc_info.value.status_code == 401
        assert "employee profile" in exc_info.value.detail.lower()

    async def test_inaktiver_mitarbeiter_401(self):
        m = mitarbeiter_row(is_active=False)
        with pytest.raises(AuthError) as exc_info:
            await run_get_current_user(make_token(m.auth_user_id or uuid4()), [m])

        assert exc_info.value.status_code == 401


# === TokenPayload.validate (tenant-Claim nicht mehr Pflicht) ===


@pytest.mark.unit
class TestTokenPayloadValidate:

    def test_validate_ohne_tenant_claim_ok(self):
        payload = TokenPayload({"sub": str(uuid4()), "exp": FUTURE_EXP})
        payload.validate()  # no raise

    def test_mit_tenant_claim_ok(self):
        payload = TokenPayload(
            {"sub": str(uuid4()), "tenant_id": str(TENANT_A), "exp": FUTURE_EXP}
        )
        payload.validate()
        assert payload.tenant_id == TENANT_A

    def test_fehlendes_sub_401(self):
        with pytest.raises(AuthError):
            TokenPayload({"exp": FUTURE_EXP})

    def test_ungueltiges_sub_401(self):
        with pytest.raises(AuthError):
            TokenPayload({"sub": "keine-uuid", "exp": FUTURE_EXP})

    def test_abgelaufenes_token_401(self):
        payload = TokenPayload(
            {
                "sub": str(uuid4()),
                "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
            }
        )
        with pytest.raises(AuthError):
            payload.validate()


# === require_admin (Rolle aus DB, ADMIN_ROLES nur noch admin) ===


@pytest.mark.unit
@pytest.mark.asyncio
class TestRequireAdmin:

    async def _payload_with(self, m):
        payload = TokenPayload({"sub": str(uuid4()), "exp": FUTURE_EXP})
        payload.mitarbeiter = m
        return payload

    async def test_admin_ok(self):
        payload = await self._payload_with(mitarbeiter_row(rolle="admin"))
        assert await require_admin(current_user=payload) is payload

    async def test_kolonnenfuehrer_403(self):
        payload = await self._payload_with(mitarbeiter_row(rolle="kolonnenführer"))
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(current_user=payload)
        assert exc_info.value.status_code == 403

    async def test_mitarbeiter_403(self):
        payload = await self._payload_with(mitarbeiter_row(rolle="mitarbeiter"))
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(current_user=payload)
        assert exc_info.value.status_code == 403

    async def test_inaktiver_admin_403(self):
        payload = await self._payload_with(
            mitarbeiter_row(rolle="admin", is_active=False)
        )
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(current_user=payload)
        assert exc_info.value.status_code == 403

    async def test_ohne_aufgeloestes_mitarbeiter_objekt_403(self):
        payload = TokenPayload({"sub": str(uuid4()), "exp": FUTURE_EXP})
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(current_user=payload)
        assert exc_info.value.status_code == 403

    async def test_kette_get_current_user_admin(self):
        """require_admin ueber die echte Kette: DB loest auf, Rolle entscheidet."""
        auth_uid = uuid4()
        m = mitarbeiter_row(auth_user_id=auth_uid, rolle="admin")
        payload, _ = await run_get_current_user(make_token(auth_uid), [m])
        assert await require_admin(current_user=payload) is payload

    async def test_kette_get_current_user_nicht_admin_403(self):
        auth_uid = uuid4()
        m = mitarbeiter_row(auth_user_id=auth_uid, rolle="mitarbeiter")
        payload, _ = await run_get_current_user(make_token(auth_uid), [m])

        with pytest.raises(HTTPException) as exc_info:
            await require_admin(current_user=payload)
        assert exc_info.value.status_code == 403


# === tenant_context_middleware: Decode-only, keine Claim-Pflicht ===


@pytest.mark.unit
@pytest.mark.asyncio
class TestTenantContextMiddleware:

    def _request(self, token=None):
        request = MagicMock(spec=Request)
        request.url.path = "/api/v1/zeiterfassung/clock-in"
        request.headers = (
            {"Authorization": f"Bearer {token}"} if token else {}
        )
        request.state = SimpleNamespace()
        request.client = None
        return request

    async def _response(self):
        response = MagicMock()
        response.headers = {}
        return response

    async def test_token_ohne_tenant_claim_kein_401(self):
        """Regression: fehlender Claim fuehrte vorher zu 401 (validate-Pflicht)."""
        token = make_token(uuid4())
        request = self._request(token)
        response = await self._response()

        async def call_next(req):
            assert req.state.user is not None
            return response

        result = await tenant_context_middleware(request, call_next)

        assert result is response  # kein 401-JSONResponse
        assert request.state.tenant_id is None
        assert request.state.user.auth_user_id is not None

    async def test_token_mit_claim_setzt_state_und_header(self):
        token = make_token(uuid4(), tenant_id=TENANT_A)
        request = self._request(token)
        response = await self._response()

        async def call_next(req):
            return response

        result = await tenant_context_middleware(request, call_next)

        assert result is response
        assert request.state.tenant_id == TENANT_A
        assert response.headers["X-Tenant-ID"] == str(TENANT_A)

    async def test_ungueltiges_token_401(self):
        request = self._request("not-a-jwt")
        response = await self._response()

        async def call_next(req):
            return response

        result = await tenant_context_middleware(request, call_next)

        assert isinstance(result, JSONResponse)
        assert result.status_code == 401

    async def test_fehlender_auth_header_401(self):
        request = self._request()
        response = await self._response()

        async def call_next(req):
            return response

        result = await tenant_context_middleware(request, call_next)

        assert isinstance(result, JSONResponse)
        assert result.status_code == 401

    async def test_public_path_ohne_token(self):
        request = self._request()
        request.url.path = "/health"
        response = await self._response()

        async def call_next(req):
            return response

        result = await tenant_context_middleware(request, call_next)

        assert result is response
        assert request.state.user is None

    async def test_auth_login_und_refresh_sind_public(self):
        """Regression: Middleware blockierte /auth/login (401 vor dem Router)."""
        for path in ("/api/v1/auth/login", "/api/v1/auth/refresh"):
            request = self._request()
            request.url.path = path
            response = await self._response()

            async def call_next(req):
                return response

            result = await tenant_context_middleware(request, call_next)

            assert result is response, f"{path} muss ohne Token durchgehen"
