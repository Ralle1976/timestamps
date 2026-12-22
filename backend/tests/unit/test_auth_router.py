"""
Unit-Tests fuer den self-hosted Auth-Router (login/refresh/logout/me,
change-password, admin/reset-password) + security-Token-Utilities.

DB-Zugriffe gemockt wie in test_kolonnen_crud.py (AsyncMock, kein
Postgres): auth_service-Suche wird gemonkeypatchet, reine Funktionen
(build_token_pair, set_password, bump_token_version, security.*) laufen
echt. Tokens werden mit dem echten security-Code erzeugt (JWT_SECRET
aus .env.test). slowapi verlangt echte starlette.Requests.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.auth as auth_router
import app.routers.mfa as mfa_module
from app.core.auth import AuthService
from app.core.config import settings
from app.core.security import (
    PasswordHashError,
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)
from app.models.auth_schemas import (
    AdminResetPasswordRequest,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
)
from app.services import auth_service

TENANT = uuid4()
TENANT_OTHER = uuid4()


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """slowapi-Zaehler zuruecksetzen: der Login-Endpoint hat 5/minute,
    die direkten Handler-Aufrufe mehrerer Tests wuerden das sonst
    ueberschreiten (RateLimitExceeded statt des erwarteten Results)."""
    auth_router.limiter.reset()
    yield
    auth_router.limiter.reset()

# bcrypt is expensive — hash once per password, reuse across tests
PASSWORD = "Secret123!"
PASSWORD_HASH = hash_password(PASSWORD)
OLD_PASSWORD = "OldPass123!"
OLD_PASSWORD_HASH = hash_password(OLD_PASSWORD)


def make_request(method="POST", path="/api/v1/auth/login"):
    """ECHTER starlette.Request (slowapi-Decorator prueft den Typ)."""
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def mitarbeiter_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        auth_user_id=None,
        email="admin@demo.local",
        name="Demo Admin",
        vorname="Demo",
        nachname="Admin",
        rolle="admin",
        is_active=True,
        password_hash=PASSWORD_HASH,
        token_version=0,
        kolonne_id=None,
        erfasst_eigene_zeit=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def fake_payload(m):
    """TokenPayload-Ersatz wie nach get_current_user (DB-resolved)."""
    return SimpleNamespace(user_id=m.id, tenant_id=m.tenant_id, mitarbeiter=m)


class Harness:
    """Router-Call mit gemocktem auth_service + AuditRepo, db als AsyncMock."""

    def __init__(self, monkeypatch):
        self.db = AsyncMock()
        self.audit = SimpleNamespace(log=AsyncMock())
        monkeypatch.setattr(auth_router, "AuditRepo", lambda session: self.audit)
        # Pflicht-2FA (MS 7): Login-Gate im Unit-Test deaktiviert
        monkeypatch.setattr(mfa_module, "login_herausforderung",
                            AsyncMock(return_value=None))
        self.monkeypatch = monkeypatch

    def patch(self, name, result):
        mock = AsyncMock(return_value=result)
        self.monkeypatch.setattr(auth_service, name, mock)
        return mock


# === LOGIN ================================================================


async def test_login_ok_liefert_tokenpaar_und_user(monkeypatch):
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    result = await auth_router.login(
        request=make_request(),
        data=LoginRequest(email=m.email, password=PASSWORD),
        db=h.db,
    )

    assert result.token_type == "bearer"
    assert result.user.id == m.id
    assert result.user.rolle == "mitarbeiter"
    assert result.user.tenant_id == TENANT
    # Access-Token bleibt kompatibel zum bestehenden Verify-Pfad
    # (aud="authenticated") und traegt sub=mitarbeiter.id
    payload = AuthService.decode_token(result.access_token)
    assert str(payload.auth_user_id) == str(m.id)
    assert payload.tenant_id == TENANT
    # Refresh-Token: type/token_version eingebettet
    refresh = verify_token(result.refresh_token, expected_type="refresh")
    assert refresh["token_version"] == 0


async def test_login_falsches_passwort_401(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password="WrongPass1!"),
            db=h.db,
        )
    assert exc.value.status_code == 401
    assert "Ungültige Anmeldedaten" in exc.value.detail
    assert "Invalid email" not in exc.value.detail


async def test_login_email_unbekannt_401(monkeypatch):
    h = Harness(monkeypatch)
    h.patch("find_by_email", [])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email="niemand@demo.local", password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 401
    assert "Ungültige Anmeldedaten" in exc.value.detail


async def test_login_fehlermeldung_identisch_gegen_enumeration(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])
    with pytest.raises(HTTPException) as wrong_pw:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password="WrongPass1!"),
            db=h.db,
        )

    h.patch("find_by_email", [])
    with pytest.raises(HTTPException) as unknown_mail:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email="niemand@demo.local", password="WrongPass1!"),
            db=h.db,
        )

    assert wrong_pw.value.status_code == unknown_mail.value.status_code == 401
    assert wrong_pw.value.detail == unknown_mail.value.detail


async def test_login_ohne_password_hash_401(monkeypatch):
    m = mitarbeiter_obj(password_hash=None)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 401


async def test_login_inaktiver_mitarbeiter_403(monkeypatch):
    m = mitarbeiter_obj(is_active=False)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 403


async def test_login_email_mehrdeutig_400(monkeypatch):
    m1 = mitarbeiter_obj()
    m2 = mitarbeiter_obj(tenant_id=TENANT_OTHER)
    h = Harness(monkeypatch)
    find = h.patch("find_by_email", [m1, m2])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m1.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 400
    assert "tenant_slug" in exc.value.detail
    find.assert_awaited_once()


async def test_login_mit_tenant_slug_disambiguiert(monkeypatch):
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    h = Harness(monkeypatch)
    find = h.patch("find_by_email", [m])

    result = await auth_router.login(
        request=make_request(),
        data=LoginRequest(email=m.email, password=PASSWORD, tenant_slug="demo"),
        db=h.db,
    )

    assert result.user.id == m.id
    assert find.await_args.kwargs["tenant_slug"] == "demo"


async def test_login_broken_hash_500_nicht_still_401(monkeypatch):
    """PasswordHashError (kaputtes Hash-Backend) muss 500 sein,
    nicht still als falsches Passwort (401) durchgehen."""
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    def broken_verify(plain, hashed):
        raise PasswordHashError("hash could not be identified")

    monkeypatch.setattr(auth_router, "verify_password", broken_verify)

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 500


async def test_login_lehnt_admin_auf_mitarbeiter_portal_ab(monkeypatch):
    m = mitarbeiter_obj(rolle="admin")
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.login(
            request=make_request(),
            data=LoginRequest(email=m.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "admin_portal_required"


async def test_admin_login_ok_fuer_admin(monkeypatch):
    m = mitarbeiter_obj(rolle="admin")
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    result = await auth_router.admin_login(
        request=make_request(path="/api/v1/auth/admin/login"),
        data=LoginRequest(email=m.email, password=PASSWORD),
        db=h.db,
    )

    assert result.token_type == "bearer"
    assert result.user.rolle == "admin"
    assert result.user.id == m.id


async def test_admin_login_lehnt_mitarbeiter_ab(monkeypatch):
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.admin_login(
            request=make_request(path="/api/v1/auth/admin/login"),
            data=LoginRequest(email=m.email, password=PASSWORD),
            db=h.db,
        )
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "admin_role_required"


async def test_admin_login_falsches_passwort_bleibt_401_keine_enumeration(monkeypatch):
    m = mitarbeiter_obj(rolle="mitarbeiter")
    h = Harness(monkeypatch)
    h.patch("find_by_email", [m])

    with pytest.raises(HTTPException) as exc:
        await auth_router.admin_login(
            request=make_request(path="/api/v1/auth/admin/login"),
            data=LoginRequest(email=m.email, password="WrongPass1!"),
            db=h.db,
        )
    assert exc.value.status_code == 401


# === REFRESH / LOGOUT ======================================================


def _refresh_token(m, token_version=None):
    data = {"sub": str(m.id), "tenant_id": str(m.tenant_id)}
    if token_version is not None:
        data["token_version"] = token_version
    return create_refresh_token(data=data)


async def test_refresh_ok_rotiert_neues_paar(monkeypatch):
    m = mitarbeiter_obj(token_version=3)
    h = Harness(monkeypatch)
    h.patch("load_by_sub", m)

    result = await auth_router.refresh_tokens(
        request=make_request(path="/api/v1/auth/refresh"),
        data=RefreshRequest(refresh_token=_refresh_token(m, token_version=3)),
        db=h.db,
    )

    assert result.user.id == m.id
    refresh = verify_token(result.refresh_token, expected_type="refresh")
    assert refresh["token_version"] == 3  # keine Erhoehung bei normalem Refresh


async def test_refresh_mit_access_token_abgelehnt_s7(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", m)
    access = create_access_token(data={"sub": str(m.id), "tenant_id": str(TENANT)})

    with pytest.raises(HTTPException) as exc:
        await auth_router.refresh_tokens(
            request=make_request(path="/api/v1/auth/refresh"),
            data=RefreshRequest(refresh_token=access),
            db=h.db,
        )
    assert exc.value.status_code == 401
    load.assert_not_awaited()  # Ablehnung passiert VOR jedem DB-Zugriff


async def test_refresh_token_version_mismatch_401(monkeypatch):
    m = mitarbeiter_obj(token_version=5)  # DB weiter als Token (Logout/Reset)
    h = Harness(monkeypatch)
    h.patch("load_by_sub", m)

    with pytest.raises(HTTPException) as exc:
        await auth_router.refresh_tokens(
            request=make_request(path="/api/v1/auth/refresh"),
            data=RefreshRequest(refresh_token=_refresh_token(m, token_version=4)),
            db=h.db,
        )
    assert exc.value.status_code == 401
    assert "revoked" in exc.value.detail


async def test_refresh_ungueltiges_token_401(monkeypatch):
    h = Harness(monkeypatch)
    load = h.patch("load_by_sub", None)

    with pytest.raises(HTTPException) as exc:
        await auth_router.refresh_tokens(
            request=make_request(path="/api/v1/auth/refresh"),
            data=RefreshRequest(refresh_token="not-a-jwt"),
            db=h.db,
        )
    assert exc.value.status_code == 401
    load.assert_not_awaited()


async def test_logout_bumpt_token_version(monkeypatch):
    m = mitarbeiter_obj(token_version=2)
    h = Harness(monkeypatch)

    result = await auth_router.logout(
        request=make_request(path="/api/v1/auth/logout"),
        current_user=fake_payload(m),
        db=h.db,
    )

    assert m.token_version == 3  # echte Service-Funktion, flush auf Mock-DB
    h.db.commit.assert_awaited_once()
    assert result.message == "Logged out"


async def test_me_liefert_db_identitaet(monkeypatch):
    m = mitarbeiter_obj()
    h = Harness(monkeypatch)

    result = await auth_router.get_me(
        request=make_request(method="GET", path="/api/v1/auth/me"),
        current_user=fake_payload(m),
    )
    assert result.id == m.id
    assert result.email == m.email
    assert result.kolonne_id is None
