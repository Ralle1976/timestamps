"""TimeStamps v2 (MS 1): Stempel-Flag-Gate + pruefer_readonly-Schreibblock.

DB-los wie test_auth_router.py: Mitarbeiter als SimpleNamespace,
resolve_mitarbeiter und AuthService.decode_token werden gemonkeypatched,
echter starlette.Request fuer get_current_user.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.core.auth as core_auth
from app.core.auth import get_current_user
from app.core.stempel_gate import require_stempel_berechtigung

TENANT = uuid4()


def make_request(method="POST", path="/api/v1/zeiterfassung/clockin"):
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
        email="x@demo.local",
        name="Test User",
        rolle="mitarbeiter",
        is_active=True,
        erfasst_eigene_zeit=False,
        kolonne_id=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.fixture(autouse=True)
def _patch_token_decode(monkeypatch):
    monkeypatch.setattr(
        core_auth.AuthService,
        "decode_token",
        lambda token: SimpleNamespace(auth_user_id=uuid4(), tenant_id=None),
    )


async def test_gate_blockiert_ohne_flag():
    m = mitarbeiter_obj(erfasst_eigene_zeit=False)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    with pytest.raises(HTTPException) as exc:
        await require_stempel_berechtigung(current_user=payload)
    assert exc.value.status_code == 403


async def test_gate_oeffnet_fuer_backoffice_mit_flag():
    """Projektleiter und Sachbearbeiter Lohn duerfen mit Flag stempeln; admin ist strikt gesperrt."""
    for rolle in ("projektleiter", "sachbearbeiter_lohn"):
        m = mitarbeiter_obj(rolle=rolle, erfasst_eigene_zeit=True)
        payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
        assert await require_stempel_berechtigung(current_user=payload) is None

    admin = mitarbeiter_obj(rolle="admin", erfasst_eigene_zeit=True)
    payload_admin = SimpleNamespace(user_id=admin.id, tenant_id=TENANT, mitarbeiter=admin)
    with pytest.raises(HTTPException) as exc:
        await require_stempel_berechtigung(current_user=payload_admin)
    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "ADMIN_KEIN_STEMPEL"


async def test_gate_blockiert_pruefer_readonly_auch_mit_flag():
    """D-R3: pruefer_readonly bleibt auch bei gesetztem Flag strikt gesperrt."""
    m = mitarbeiter_obj(rolle="pruefer_readonly", erfasst_eigene_zeit=True)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    with pytest.raises(HTTPException) as exc:
        await require_stempel_berechtigung(current_user=payload)
    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "SELBST_STEMPELN_NICHT_FREIGEGEBEN"


async def test_gate_blockiert_inaktives_konto():
    """Inaktive Konten duerfen trotz Flag nicht stempeln."""
    m = mitarbeiter_obj(rolle="admin", erfasst_eigene_zeit=True, is_active=False)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    with pytest.raises(HTTPException) as exc:
        await require_stempel_berechtigung(current_user=payload)
    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "STEMPEL_KONTO_INAKTIV"


async def test_gate_blockiert_kolonnenfuehrer_nicht():
    """Kolonnenfuehrer ist Feld-Rolle: mit Flag darf er stempeln."""
    m = mitarbeiter_obj(rolle="kolonnenführer", erfasst_eigene_zeit=True)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    assert await require_stempel_berechtigung(current_user=payload) is None


async def test_gate_oeffnet_mit_flag():
    m = mitarbeiter_obj(erfasst_eigene_zeit=True)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    assert await require_stempel_berechtigung(current_user=payload) is None


async def test_gate_blockiert_bei_fehlender_identity():
    payload = SimpleNamespace(user_id=uuid4(), tenant_id=TENANT, mitarbeiter=None)
    with pytest.raises(HTTPException) as exc:
        await require_stempel_berechtigung(current_user=payload)
    assert exc.value.status_code == 403


async def test_pruefer_post_blockiert(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly")
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("POST")
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert exc.value.status_code == 403


async def test_pruefer_get_erlaubt(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly")
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("GET")
    db = AsyncMock()
    payload = await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert payload.user_id == m.id


async def test_pruefer_allowlist_logout(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly")
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("POST", path="/api/v1/auth/logout")
    db = AsyncMock()
    payload = await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert payload.user_id == m.id


async def test_pruefer_allowlist_change_password(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly")
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("POST", path="/api/v1/auth/change-password")
    db = AsyncMock()
    payload = await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert payload.user_id == m.id


async def test_mitarbeiter_post_erlaubt(monkeypatch):
    m = mitarbeiter_obj(rolle="mitarbeiter", erfasst_eigene_zeit=True)
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("POST")
    db = AsyncMock()
    payload = await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert payload.user_id == m.id


async def test_admin_post_erlaubt(monkeypatch):
    m = mitarbeiter_obj(rolle="admin", erfasst_eigene_zeit=True)
    monkeypatch.setattr(core_auth, "resolve_mitarbeiter", AsyncMock(return_value=m))
    request = make_request("POST")
    db = AsyncMock()
    payload = await get_current_user(request, credentials=SimpleNamespace(credentials="t"), db=db)
    assert payload.user_id == m.id
