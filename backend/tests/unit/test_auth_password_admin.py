"""
change-password + admin/reset-password + security-Token-Utilities + auth_service Query-Formen.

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
import jwt as pyjwt
from starlette.requests import Request

import app.routers.auth as auth_router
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
)
from app.services import auth_service

TENANT = uuid4()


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
        self.monkeypatch = monkeypatch

    def patch(self, name, result):
        mock = AsyncMock(return_value=result)
        self.monkeypatch.setattr(auth_service, name, mock)
        return mock


# === CHANGE-PASSWORD / ADMIN-RESET =========================================


async def test_change_password_ok_bumpt_version_und_audit(monkeypatch):
    m = mitarbeiter_obj(password_hash=OLD_PASSWORD_HASH, token_version=0)
    h = Harness(monkeypatch)

    result = await auth_router.change_password(
        request=make_request(path="/api/v1/auth/change-password"),
        data=ChangePasswordRequest(
            old_password=OLD_PASSWORD, new_password="NewSecret456!"
        ),
        current_user=fake_payload(m),
        db=h.db,
    )

    assert m.token_version == 1  # set_password laeuft echt
    assert m.password_hash != OLD_PASSWORD_HASH
    assert verify_password("NewSecret456!", m.password_hash)
    kwargs = h.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "change_password"
    assert kwargs["entitaet_typ"] == "mitarbeiter"
    h.db.commit.assert_awaited_once()
    # Frisches Paar traegt die neue Version
    refresh = verify_token(result.refresh_token, expected_type="refresh")
    assert refresh["token_version"] == 1


async def test_change_password_altes_falsch_400(monkeypatch):
    m = mitarbeiter_obj(password_hash=OLD_PASSWORD_HASH)
    h = Harness(monkeypatch)

    with pytest.raises(HTTPException) as exc:
        await auth_router.change_password(
            request=make_request(path="/api/v1/auth/change-password"),
            data=ChangePasswordRequest(
                old_password="WrongOld1!", new_password="NewSecret456!"
            ),
            current_user=fake_payload(m),
            db=h.db,
        )
    assert exc.value.status_code == 400
    assert m.token_version == 0
    h.db.commit.assert_not_awaited()


async def test_admin_reset_password_ok_audit_atomar(monkeypatch):
    admin = mitarbeiter_obj(rolle="admin")
    target = mitarbeiter_obj(email="user@demo.local", rolle="mitarbeiter", token_version=0)
    h = Harness(monkeypatch)
    h.patch("get_tenant_scoped", target)

    result = await auth_router.admin_reset_password(
        request=make_request(path="/api/v1/auth/admin/reset-password"),
        data=AdminResetPasswordRequest(user_id=target.id, new_password="ResetPass789!"),
        current_user=fake_payload(admin),
        tenant_id=TENANT,
        db=h.db,
    )

    assert target.token_version == 1  # Zielsessions invalidiert
    assert verify_password("ResetPass789!", target.password_hash)
    kwargs = h.audit.log.await_args.kwargs
    assert kwargs["aktion"] == "reset_password"
    assert kwargs["tenant_id"] == TENANT
    assert kwargs["user_id"] == admin.id
    # Hash wird niemals geloggt
    assert "password_hash" not in str(kwargs["alt_wert"])
    assert kwargs["neuer_wert"]["password_hash"] == "[redacted]"
    h.db.commit.assert_awaited_once()
    assert result.message == "Password has been reset"


async def test_admin_reset_fremder_tenant_404(monkeypatch):
    admin = mitarbeiter_obj()
    h = Harness(monkeypatch)
    h.patch("get_tenant_scoped", None)  # Ziel existiert nicht im eigenen Tenant

    with pytest.raises(HTTPException) as exc:
        await auth_router.admin_reset_password(
            request=make_request(path="/api/v1/auth/admin/reset-password"),
            data=AdminResetPasswordRequest(user_id=uuid4(), new_password="ResetPass789!"),
            current_user=fake_payload(admin),
            tenant_id=TENANT,
            db=h.db,
        )
    assert exc.value.status_code == 404
    h.audit.log.assert_not_awaited()
    h.db.commit.assert_not_awaited()


# === security: verify_password / Token-Utilities ==========================


def test_verify_password_richtig_und_falsch():
    assert verify_password(PASSWORD, PASSWORD_HASH) is True
    assert verify_password("WrongPass1!", PASSWORD_HASH) is False


def test_verify_password_kaputter_hash_raise_statt_false():
    with pytest.raises(PasswordHashError):
        verify_password(PASSWORD, "not-a-bcrypt-hash")


def test_access_token_traegt_aud_iss_type():
    token = create_access_token(data={"sub": str(uuid4()), "tenant_id": str(TENANT)})
    payload = verify_token(token)
    assert payload["type"] == "access"
    assert payload["aud"] == "authenticated"
    assert payload["iss"] == settings.JWT_ISSUER


def test_verify_token_typ_trennung_s7():
    """Access darf nicht als Refresh gelten und umgekehrt."""
    access = create_access_token(data={"sub": str(uuid4())})
    refresh = create_refresh_token(data={"sub": str(uuid4()), "token_version": 0})

    assert verify_token(access) is not None
    assert verify_token(access, expected_type="refresh") is None
    assert verify_token(refresh, expected_type="refresh") is not None
    assert verify_token(refresh) is None  # Refresh als Access: abgelehnt


def test_verify_token_fremder_iss_abgelehnt():
    token = pyjwt.encode(
        {
            "sub": str(uuid4()),
            "exp": 9999999999,
            "aud": "authenticated",
            "type": "access",
            "iss": "evil",
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert verify_token(token) is None


def test_decode_token_fremder_iss_401():
    token = pyjwt.encode(
        {
            "sub": str(uuid4()),
            "exp": 9999999999,
            "aud": "authenticated",
            "iss": "evil",
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(Exception) as exc:
        AuthService.decode_token(token)
    assert exc.value.status_code == 401


# === auth_service: Query-Formen (Tenant-Scoping) ===========================


def mock_result(scalars_all=None, scalar_first=None):
    res = MagicMock()
    res.scalars.return_value.all.return_value = scalars_all or []
    res.scalars.return_value.first.return_value = scalar_first
    return res


async def test_find_by_email_ohne_slug_ohne_tenant_join():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    await auth_service.find_by_email(session, "x@demo.local")

    stmt = str(session.execute.await_args.args[0])
    assert "mitarbeiter" in stmt.lower()
    assert "JOIN tenants" not in stmt


async def test_find_by_email_mit_slug_joint_tenants():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    await auth_service.find_by_email(session, "x@demo.local", tenant_slug="demo")

    stmt = str(session.execute.await_args.args[0])
    assert "JOIN tenants ON mitarbeiter.tenant_id = tenants.id" in stmt
    assert "tenants.slug" in stmt


async def test_get_tenant_scoped_filtert_tenant():
    session = AsyncMock()
    session.execute = AsyncMock(return_value=mock_result())

    await auth_service.get_tenant_scoped(session, TENANT, uuid4())

    stmt = str(session.execute.await_args.args[0])
    assert "mitarbeiter.tenant_id" in stmt
    assert "mitarbeiter.id" in stmt


