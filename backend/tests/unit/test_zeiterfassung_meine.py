"""Unit-Tests fuer /zeiterfassung/meine/* (D-R1/K-3/K-6)."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app.routers.zeiterfassung_meine as meine_mod
from app.routers.zeiterfassung_meine import MeineStempelEinstellungenRequest

TENANT = uuid4()


def make_request(method="GET", path="/api/v1/zeiterfassung/meine/status"):
    return Request({
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    })


def mitarbeiter_obj(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        rolle="admin",
        erfasst_eigene_zeit=False,
        is_active=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.mark.asyncio
async def test_meine_status_liefert_laufenden_stempel(monkeypatch):
    m = mitarbeiter_obj(rolle="projektleiter", erfasst_eigene_zeit=True)
    ts = datetime(2026, 12, 11, 7, 30, tzinfo=timezone.utc)
    eintrag = SimpleNamespace(typ="kommen", timestamp=ts)
    monkeypatch.setattr(
        meine_mod,
        "ZeiteintragRepo",
        lambda db: SimpleNamespace(list_for_user=AsyncMock(return_value=[eintrag])),
    )
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_zeit_status(
        make_request("GET"), current_user=payload, tenant_id=TENANT, db=AsyncMock()
    )
    assert res.darf_stempeln is True
    assert res.status == "laeuft"
    assert res.letzter_eintrag_typ == "kommen"
    assert res.heute_eintraege == 1


@pytest.mark.asyncio
async def test_meine_einstellungen_blockiert_admin_und_aktiviert_fuer_projektleiter(monkeypatch):
    admin = mitarbeiter_obj(rolle="admin", erfasst_eigene_zeit=False)
    payload_admin = SimpleNamespace(user_id=admin.id, tenant_id=TENANT, mitarbeiter=admin)
    db_admin = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await meine_mod.meine_stempel_einstellungen_setzen(
            make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
            MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
            current_user=payload_admin,
            tenant_id=TENANT,
            db=db_admin,
        )
    assert exc.value.status_code == 403
    db_admin.commit.assert_not_awaited()

    m = mitarbeiter_obj(rolle="projektleiter", erfasst_eigene_zeit=False)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: m))
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(meine_mod, "AuditRepo", lambda session: audit)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)

    res = await meine_mod.meine_stempel_einstellungen_setzen(
        make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
        MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
        current_user=payload,
        tenant_id=TENANT,
        db=db,
    )
    assert res.erfasst_eigene_zeit is True
    assert res.darf_stempeln is True
    assert m.erfasst_eigene_zeit is True
    audit.log.assert_awaited_once()
    assert audit.log.call_args.kwargs["aktion"] == "stempel_recht_geaendert"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_meine_einstellungen_blockiert_pruefer_readonly(monkeypatch):
    m = mitarbeiter_obj(rolle="pruefer_readonly", erfasst_eigene_zeit=False)
    payload = SimpleNamespace(user_id=m.id, tenant_id=TENANT, mitarbeiter=m)
    db = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await meine_mod.meine_stempel_einstellungen_setzen(
            make_request("PUT", "/api/v1/zeiterfassung/meine/einstellungen"),
            MeineStempelEinstellungenRequest(erfasst_eigene_zeit=True),
            current_user=payload,
            tenant_id=TENANT,
            db=db,
        )
    assert exc.value.status_code == 403
    assert exc.value.detail["fehler_code"] == "SELBST_STEMPELN_NICHT_FREIGEGEBEN"
    db.commit.assert_not_awaited()
