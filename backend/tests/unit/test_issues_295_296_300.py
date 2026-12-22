"""Regression tests for #295 (naive datetime.now), #296 (audit neuer_wert UTC), and #300 (seeded OpenAPI path)."""
from __future__ import annotations

import importlib.util
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import TokenPayload, require_audit_leser
from app.core.security import create_access_token
from app.db import database as db_mod
from app.db.database import get_db
from app.main import app
from app.utils.zeitfenster import normalize_audit_json_utc


# ---------------------------------------------------------------------------
# #295 — No naive datetime.now() on health endpoints or GDPR export headers
# ---------------------------------------------------------------------------


def test_api_health_timestamp_is_utc_aware():
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    ts = resp.json()["timestamp"]
    assert ts.endswith("Z"), f"expected UTC 'Z' timestamp, got {ts!r}"
    parsed = datetime.fromisoformat(ts)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def test_gdpr_health_timestamp_is_utc_aware():
    client = TestClient(app)
    token = create_access_token(
        {"sub": str(uuid.uuid4()), "tenant_id": str(uuid.uuid4()), "role": "mitarbeiter"}
    )
    with patch("app.routers.gdpr.check_db_connection", new=AsyncMock(return_value=True)):
        resp = client.get(
            "/api/v1/gdpr/health",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 200
    ts = resp.json()["timestamp"]
    assert ts.endswith("Z"), f"expected UTC 'Z' timestamp, got {ts!r}"
    parsed = datetime.fromisoformat(ts)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == timezone.utc.utcoffset(parsed)


# ---------------------------------------------------------------------------
# #296 — Audit neuer_wert / alt_wert timestamps normalized to UTC 'Z'
# ---------------------------------------------------------------------------


def test_normalize_audit_json_utc_converts_offsets_and_preserves_non_timestamps():
    payload = {
        "timestamp": "2026-12-19T07:16:19.123456+01:00",
        "timestamp_gerundet": "2026-12-19T12:00:00+05:45",
        "occurred_at_utc": "2026-12-19T06:16:19+00:00",
        "server_received_at_utc": "2026-12-19T06:16:19.5Z",
        "short_offset": "2026-12-19 07:16:19+01",
        "neg_offset": "2026-12-19T02:46:19-03:30",
        "aware_dt": datetime(2026, 12, 19, 8, 0, 0, tzinfo=timezone.utc),
        "naive_date": "2026-12-19",
        "naive_datetime": "2026-12-19T07:16:19",
        "text": "Notiz ohne Zeitstempel",
        "count": 42,
        "flag": True,
        "empty": None,
        "nested": [
            {"inner_ts": "2026-12-19T07:16:19+01:00"},
            "2026-12-19T08:30:00+02:00",
        ],
    }

    result = normalize_audit_json_utc(payload)

    assert result["timestamp"] == "2026-12-19T06:16:19.123456Z"
    assert result["timestamp_gerundet"] == "2026-12-19T06:15:00Z"
    assert result["occurred_at_utc"] == "2026-12-19T06:16:19Z"
    assert result["server_received_at_utc"] == "2026-12-19T06:16:19.500000Z"
    assert result["short_offset"] == "2026-12-19T06:16:19Z"
    assert result["neg_offset"] == "2026-12-19T06:16:19Z"
    assert result["aware_dt"] == "2026-12-19T08:00:00Z"
    assert result["naive_date"] == "2026-12-19"
    assert result["naive_datetime"] == "2026-12-19T07:16:19"
    assert result["text"] == "Notiz ohne Zeitstempel"
    assert result["count"] == 42
    assert result["flag"] is True
    assert result["empty"] is None
    assert result["nested"] == [
        {"inner_ts": "2026-12-19T06:16:19Z"},
        "2026-12-19T06:30:00Z",
    ]


def _make_fake_audit_session(rows_a, rows_h=None):
    calls = 0

    async def _execute(_stmt, _params=None):
        nonlocal calls
        calls += 1
        res = MagicMock()
        if rows_h is not None and calls == 2:
            res.mappings.return_value.all.return_value = rows_h
        else:
            res.mappings.return_value.all.return_value = rows_a
            res.mappings.return_value.first.return_value = rows_a[0] if rows_a else None
        return res

    session = MagicMock()
    session.execute = AsyncMock(side_effect=_execute)
    return session


def _fake_audit_user(tenant_id: uuid.UUID):
    return TokenPayload(
        {
            "sub": str(uuid.uuid4()),
            "tenant_id": str(tenant_id),
            "role": "admin",
            "exp": 9999999999,
        }
    )


def test_audit_chain_entry_and_suche_return_utc_z_in_neuer_wert():
    tenant_id = uuid.uuid4()
    entry_id = uuid.uuid4()
    user_id = uuid.uuid4()
    entity_id = uuid.uuid4()
    base_ts = datetime(2026, 12, 19, 6, 16, 19, tzinfo=timezone.utc)
    mixed_payload = {
        "timestamp": "2026-12-19T07:16:19+01:00",
        "timestamp_gerundet": "2026-12-19T12:00:00+05:45",
        "occurred_at_utc": "2026-12-19T06:16:19+00:00",
        "server_received_at_utc": "2026-12-19T07:16:19+01:00",
    }

    fake_user = _fake_audit_user(tenant_id)
    token = create_access_token(
        {"sub": str(fake_user.user_id), "tenant_id": str(tenant_id), "role": "admin"}
    )
    headers = {"Authorization": f"Bearer {token}"}

    chain_row = {
        "id": entry_id,
        "tenant_id": tenant_id,
        "sequence_number": 1,
        "aktion": "clockin",
        "entitaet_typ": "zeiteintrag",
        "entitaet_id": entity_id,
        "user_id": user_id,
        "user_name": "Test User",
        "timestamp": base_ts,
        "previous_hash": "GENESIS",
        "current_hash": "abc123",
        "block_type": "GENESIS_BLOCK",
        "neuer_wert": mixed_payload,
    }
    suche_row = {
        "id": entry_id,
        "sequence_number": 1,
        "zeitpunkt": base_ts,
        "entitaet_typ": "zeiteintrag",
        "entitaet_id": str(entity_id),
        "aktion": "clockin",
        "user_id": user_id,
        "user_name": "Test User",
        "alt_wert": {"timestamp": "2026-12-19T07:15:00+01:00"},
        "neuer_wert": mixed_payload,
    }

    async def _override_db_chain():
        yield _make_fake_audit_session([chain_row])

    async def _override_db_suche():
        yield _make_fake_audit_session([suche_row], rows_h=[])

    app.dependency_overrides[require_audit_leser] = lambda: fake_user
    try:
        client = TestClient(app)

        app.dependency_overrides[get_db] = _override_db_chain
        chain = client.get("/api/v1/audit/chain", headers=headers)
        assert chain.status_code == 200
        nw = chain.json()[0]["neuer_wert"]
        assert nw["timestamp"] == "2026-12-19T06:16:19Z"
        assert nw["timestamp_gerundet"] == "2026-12-19T06:15:00Z"
        assert nw["occurred_at_utc"] == "2026-12-19T06:16:19Z"
        assert nw["server_received_at_utc"] == "2026-12-19T06:16:19Z"

        app.dependency_overrides[get_db] = _override_db_chain
        entry = client.get(f"/api/v1/audit/entry/{entry_id}", headers=headers)
        assert entry.status_code == 200
        assert entry.json()["neuer_wert"]["timestamp"] == "2026-12-19T06:16:19Z"

        app.dependency_overrides[get_db] = _override_db_suche
        suche = client.get("/api/v1/audit/suche", headers=headers)
        assert suche.status_code == 200
        item = suche.json()["items"][0]
        assert item["alt_wert"]["timestamp"] == "2026-12-19T06:15:00Z"
        assert item["neuer_wert"]["timestamp_gerundet"] == "2026-12-19T06:15:00Z"
    finally:
        app.dependency_overrides.pop(require_audit_leser, None)
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_init_db_sets_utc_session_timezone():
    captured_kwargs = {}

    def _fake_create_engine(_url, **kwargs):
        captured_kwargs.update(kwargs)
        return SimpleNamespace(dispose=AsyncMock())

    with patch.object(db_mod, "create_async_engine", side_effect=_fake_create_engine):
        with patch.object(db_mod, "async_sessionmaker", return_value=MagicMock()):
            await db_mod.init_db()
    assert captured_kwargs.get("connect_args") == {"server_settings": {"timezone": "UTC"}}


# ---------------------------------------------------------------------------
# #300 — scripts/seeded_openapi_sweep.py uses /api/v1/openapi.json
# ---------------------------------------------------------------------------


def _load_sweep_module(monkeypatch, env_override: str | None = None):
    script_path = Path(__file__).resolve().parents[3] / "scripts" / "seeded_openapi_sweep.py"
    if env_override is None:
        monkeypatch.delenv("SWEEP_OPENAPI_PATH", raising=False)
    else:
        monkeypatch.setenv("SWEEP_OPENAPI_PATH", env_override)
    monkeypatch.setenv("DEMO_SEED_PASSWORD", "test-only-pw")
    spec = importlib.util.spec_from_file_location("seeded_openapi_sweep_test", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_seeded_openapi_sweep_default_path_matches_app(monkeypatch, capsys):
    mod = _load_sweep_module(monkeypatch)
    assert mod.OPENAPI_PATH == "/api/v1/openapi.json"
    assert mod.OPENAPI_PATH == app.openapi_url

    requested_paths: list[str] = []

    def _fake_http(method, path, body=None, token=None):
        requested_paths.append(path)
        return 404, {"detail": "Not Found"}

    monkeypatch.setattr(mod, "http_call", _fake_http)
    assert mod.main() == 2
    assert requested_paths == ["/api/v1/openapi.json"]
    err = capsys.readouterr().err
    assert "/api/v1/openapi.json" in err


def test_seeded_openapi_sweep_respects_env_override(monkeypatch, capsys):
    mod = _load_sweep_module(monkeypatch, env_override="custom/openapi.json")
    assert mod.OPENAPI_PATH == "/custom/openapi.json"
    monkeypatch.setattr(mod, "http_call", lambda *args, **kwargs: (404, {}))
    assert mod.main() == 2
    assert "/custom/openapi.json" in capsys.readouterr().err
