"""
Unit-Tests fuer den Planungstafel-Router (MS 10) — Router + Service
gemockt (AsyncMock, kein Postgres), Pattern test_schichtplan_router.py.
Deckt ab: Audit+Commit-Atomaritaet, Fehler-Mapping (422/404), Ansichten,
Monitor-Auth (Geraete-Token / JWT / 401 ohne beides), Token-Ausgabe.
"""
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.planungstafel as pf_mod
import app.routers.planungstafel_monitor as pfm_mod
from app.models.planungstafel_schemas import (
    AnsichtRequest, EinsatzRequest, MaschineRequest, MonitorPinRequest,
)
from app.services.planungstafel_service import PlanungstafelFehler

TENANT = uuid4()
ADMIN = SimpleNamespace(user_id=uuid4())


def make_request(method="GET", headers=None):
    hdrs = [(b"user-agent", b"pytest")]
    for k, v in (headers or {}).items():
        hdrs.append((k.lower().encode(), v.encode()))
    scope = {
        "type": "http", "method": method,
        "path": "/api/v1/planungstafel",
        "headers": hdrs,
        "client": ("127.0.0.1", 12345),
        "query_string": b"", "server": ("testserver", 80), "scheme": "http",
    }
    return Request(scope)


class Harness:
    """Mockt Service + AuditRepo in beiden Router-Modulen."""

    def __init__(self, monkeypatch, service=None):
        self.db = AsyncMock()
        self.db.commit = AsyncMock()
        self.db.rollback = AsyncMock()
        self.service = service or AsyncMock()
        self.audit = SimpleNamespace(log=AsyncMock())
        for mod in (pf_mod, pfm_mod):
            monkeypatch.setattr(mod, "PlanungstafelService", lambda session: self.service)
            monkeypatch.setattr(mod, "AuditRepo", lambda session: self.audit)


def make_einsatz_obj():
    return SimpleNamespace(
        id=uuid4(), datum=date(2026, 12, 8), slot="tag", status="geplant",
        mitarbeiter_id=uuid4(), auftrag_id=None, kolonne_id=None,
        maschine_id=None, is_storniert=False,
    )


# === Einsatz-CRUD ===========================================================


@pytest.mark.asyncio
async def test_create_einsatz_audit_und_commit(monkeypatch):
    h = Harness(monkeypatch)
    h.service.create_einsatz = AsyncMock(return_value=make_einsatz_obj())
    data = EinsatzRequest(
        mitarbeiter_id=uuid4(), datum=date(2026, 12, 8), slot="tag",
    )
    result = await pf_mod.create_einsatz(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert result.datum == date(2026, 12, 8)
    h.audit.log.assert_awaited_once()
    assert h.audit.log.call_args.kwargs["aktion"] == "create_einsatz"
    h.db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_einsatz_fehler_mappt_auf_http(monkeypatch):
    h = Harness(monkeypatch)
    h.service.create_einsatz = AsyncMock(
        side_effect=PlanungstafelFehler("Mitarbeiter existiert nicht im Mandanten", 404)
    )
    data = EinsatzRequest(mitarbeiter_id=uuid4(), datum=date(2026, 12, 8))
    with pytest.raises(HTTPException) as exc:
        await pf_mod.create_einsatz(
            make_request("POST"), data, current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 404
    h.db.rollback.assert_awaited_once()
    h.db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_storno_einsatz_audit(monkeypatch):
    h = Harness(monkeypatch)
    obj = make_einsatz_obj()
    h.service.storno_einsatz = AsyncMock(return_value=obj)
    await pf_mod.storno_einsatz(
        make_request("POST"), obj.id, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert h.audit.log.call_args.kwargs["aktion"] == "storno_einsatz"
    h.db.commit.assert_awaited_once()


# === Maschinen + Ansichten ===================================================


@pytest.mark.asyncio
async def test_create_maschine_commit(monkeypatch):
    h = Harness(monkeypatch)
    obj = SimpleNamespace(id=uuid4(), name="Bagger", nummer="BG-1", standort=None)
    h.service.create_maschine = AsyncMock(return_value=obj)
    data = MaschineRequest(name="Bagger", nummer="BG-1")
    result = await pf_mod.create_maschine(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert result.name == "Bagger"
    h.db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_deaktiviere_maschine_404(monkeypatch):
    h = Harness(monkeypatch)
    h.service.deaktiviere_maschine = AsyncMock(
        side_effect=PlanungstafelFehler("Maschine nicht gefunden", 404)
    )
    with pytest.raises(HTTPException) as exc:
        await pf_mod.deaktiviere_maschine(
            make_request("DELETE"), uuid4(), current_user=ADMIN,
            tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_ansichten_crud_ohne_audit_nutzergebunden(monkeypatch):
    h = Harness(monkeypatch)
    obj = SimpleNamespace(id=uuid4(), name="Werkhalle", konfig={"zoom": "tag"})
    h.service.create_ansicht = AsyncMock(return_value=obj)
    data = AnsichtRequest(name="Werkhalle", konfig={"zoom": "tag"})
    result = await pf_mod.create_ansicht(
        make_request("POST"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert result["name"] == "Werkhalle"
    assert result["konfig"] == {"zoom": "tag"}
    h.db.commit.assert_awaited_once()
    h.audit.log.assert_not_awaited()  # eigene Ansicht: kein Audit-Datensatz
    call = h.service.create_ansicht.call_args.kwargs
    assert call["user_id"] == ADMIN.user_id  # Nutzergebunden


# === Monitor-Router (planungstafel_monitor.py) ===============================


@pytest.mark.asyncio
async def test_monitor_tenant_id_via_geraete_token(monkeypatch):
    h = Harness(monkeypatch)
    geraet = SimpleNamespace(id=uuid4(), tenant_id=TENANT)
    h.service.resolve_monitor_token = AsyncMock(return_value=(TENANT, geraet))
    touch = AsyncMock()
    h.service.repo = SimpleNamespace(touch_monitor_geraet=touch)

    req = make_request("GET", headers={"X-Monitor-Token": "a" * 64})
    tenant = await pfm_mod.monitor_tenant_id(req, db=h.db, credentials=None)
    assert tenant == TENANT
    touch.assert_awaited_once()
    h.db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_monitor_tenant_id_ungueltiger_token_401(monkeypatch):
    """Ungueltiges Geraete-Token: der Domain-Fehler des Service wird zu
    HTTP 401 gemappt — nicht zu einem 500er aus der Dependency."""
    h = Harness(monkeypatch)
    h.service.resolve_monitor_token = AsyncMock(
        side_effect=PlanungstafelFehler("Monitor-Token ungueltig", 401)
    )
    req = make_request("GET", headers={"X-Monitor-Token": "x" * 64})
    with pytest.raises(HTTPException) as exc:
        await pfm_mod.monitor_tenant_id(req, db=h.db, credentials=None)
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_monitor_tenant_id_ohne_auth_401(monkeypatch):
    h = Harness(monkeypatch)
    req = make_request("GET")
    with pytest.raises(HTTPException) as exc:
        await pfm_mod.monitor_tenant_id(req, db=h.db, credentials=None)
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_monitor_tenant_id_via_jwt(monkeypatch):
    h = Harness(monkeypatch)
    user = SimpleNamespace(id=uuid4(), tenant_id=TENANT, is_active=True)
    monkeypatch.setattr(pfm_mod, "resolve_mitarbeiter", AsyncMock(return_value=user))
    monkeypatch.setattr(pfm_mod.AuthService, "decode_token", lambda self_token: SimpleNamespace(
        auth_user_id=uuid4(), tenant_id=TENANT,
    ))
    cred = SimpleNamespace(credentials="fake.jwt.token")
    req = make_request("GET")
    tenant = await pfm_mod.monitor_tenant_id(req, db=h.db, credentials=cred)
    assert tenant == TENANT


@pytest.mark.asyncio
async def test_monitor_tenant_id_jwt_deaktivierter_nutzer_401(monkeypatch):
    h = Harness(monkeypatch)
    user = SimpleNamespace(id=uuid4(), tenant_id=TENANT, is_active=False)
    monkeypatch.setattr(pfm_mod, "resolve_mitarbeiter", AsyncMock(return_value=user))
    monkeypatch.setattr(pfm_mod.AuthService, "decode_token", lambda self_token: SimpleNamespace(
        auth_user_id=uuid4(), tenant_id=TENANT,
    ))
    cred = SimpleNamespace(credentials="fake.jwt.token")
    req = make_request("GET")
    with pytest.raises(HTTPException) as exc:
        await pfm_mod.monitor_tenant_id(req, db=h.db, credentials=cred)
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_issue_monitor_token_audit(monkeypatch):
    h = Harness(monkeypatch)
    token = "f" * 64
    geraet = SimpleNamespace(id=uuid4(), token_pruefpraefix="ffffffff", expires_at=None)
    h.service.issue_monitor_token = AsyncMock(return_value=(token, geraet))
    result = await pfm_mod.issue_monitor_token(
        make_request("POST"), name="Werkhalle Monitor",
        current_user=ADMIN, tenant_id=TENANT, db=h.db,
    )
    assert result.token == token  # Klartext nur einmalig in der Antwort
    assert h.audit.log.call_args.kwargs["aktion"] == "issue_monitor_token"
    h.db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_verify_monitor_pin_falsch_401(monkeypatch):
    h = Harness(monkeypatch)
    h.service.verify_monitor_pin = AsyncMock(return_value=False)
    data = MonitorPinRequest(pin="1234")
    with pytest.raises(HTTPException) as exc:
        await pfm_mod.verify_monitor_pin(
            make_request("POST"), data, tenant_id=TENANT, db=h.db,
        )
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_set_monitor_pin_commit(monkeypatch):
    h = Harness(monkeypatch)
    h.service.set_monitor_pin = AsyncMock(return_value=None)
    data = MonitorPinRequest(pin="1234")
    result = await pfm_mod.set_monitor_pin(
        make_request("PUT"), data, current_user=ADMIN,
        tenant_id=TENANT, db=h.db,
    )
    assert result["status"] == "pin gesetzt"
    h.db.commit.assert_awaited_once()
