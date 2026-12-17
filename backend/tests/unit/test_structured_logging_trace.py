"""Unit tests for Pillar 3: Structured logging, middleware order, calc_engine trace, and client error telemetry."""
from __future__ import annotations

import ast
import io
import json
import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_user, require_backoffice, require_tenant_admin
from app.core.client_ip import ForwardedClientIpMiddleware
from app.core.config import settings
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.logging import configure_logging, is_json_logging, resolve_log_level, resolve_log_level_name
from app.core.middleware import (
    add_security_headers,
    log_requests_middleware,
    tenant_context_middleware,
)
from app.db.database import get_db
from app.domain.calc_engine.models import (
    CalculationStageCode,
    ClockEventType,
    ComplianceStatus,
    RawClockEvent,
    RoundingMode,
    RuleSnapshot,
)
from app.domain.calc_engine.pipeline import run_calculation_pipeline
from app.routers import regeln as regeln_router
from app.routers import telemetry as telemetry_router
from app.services import ist_abgleich_bridge
from app.services.auth_service import build_token_pair


@pytest.fixture(autouse=True)
def _restore_logging_after_test():
    yield
    structlog.contextvars.clear_contextvars()
    configure_logging(log_level=settings.LOG_LEVEL, environment=settings.ENVIRONMENT)


def test_log_level_resolution_and_environment_mode():
    assert resolve_log_level_name("debug") == "DEBUG"
    assert resolve_log_level_name("warn") == "WARNING"
    assert resolve_log_level_name("ERROR") == "ERROR"
    assert resolve_log_level_name("not_a_level") == "INFO"
    assert resolve_log_level("DEBUG") == logging.DEBUG
    assert resolve_log_level("ERROR") == logging.ERROR

    assert is_json_logging("production") is True
    assert is_json_logging("staging") is True
    assert is_json_logging("demo") is True
    assert is_json_logging("development") is False


def test_configure_logging_json_filters_levels_and_bridges_stdlib_uvicorn():
    buf = io.StringIO()
    configure_logging(log_level="WARNING", environment="production", stream=buf)

    s_log = structlog.get_logger("tests.logging.struct")
    uv_log = logging.getLogger("uvicorn.error")
    std_log = logging.getLogger("tests.logging.stdlib")

    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id="req-xyz-123", tenant_id="ten-1")
    try:
        s_log.debug("hidden_debug")
        s_log.info("hidden_info")
        s_log.warning("visible_warning", feature="logging")
        uv_log.error("uvicorn_boom")
        try:
            raise RuntimeError("boom_trace")
        except RuntimeError:
            std_log.error("stdlib_failure", exc_info=True)
    finally:
        structlog.contextvars.clear_contextvars()

    lines = [json.loads(line) for line in buf.getvalue().splitlines() if line.strip()]
    events = [entry["event"] for entry in lines]
    assert events == ["visible_warning", "uvicorn_boom", "stdlib_failure"]

    for entry in lines:
        assert entry["request_id"] == "req-xyz-123"
        assert entry["tenant_id"] == "ten-1"
        assert "timestamp" in entry
        assert entry["timestamp"].endswith("Z") or "+" in entry["timestamp"]
    assert lines[0]["level"] == "warning"
    assert lines[1]["logger"] == "uvicorn.error"
    assert "RuntimeError: boom_trace" in lines[2]["exception"]


def test_configure_logging_console_in_development_respects_debug():
    buf = io.StringIO()
    configure_logging(log_level="DEBUG", environment="development", stream=buf)

    s_log = structlog.get_logger("tests.logging.dev")
    s_log.debug("dev_debug_visible", count=42)
    output = buf.getvalue()
    assert "dev_debug_visible" in output
    assert "count=42" in output
    with pytest.raises(json.JSONDecodeError):
        json.loads(output.strip())


def test_main_wires_configure_logging_uvicorn_log_level_and_middleware_order():
    from app import main as app_main

    main_src = Path(app_main.__file__).read_text(encoding="utf-8")
    assert "configure_logging()" in main_src
    assert "log_level=settings.LOG_LEVEL.lower()" in main_src

    mw_chain = []
    for mw in app_main.app.user_middleware:
        func = mw.kwargs.get("dispatch")
        mw_chain.append(func.__name__ if func else mw.cls.__name__)

    assert mw_chain[:4] == [
        "ForwardedClientIpMiddleware",
        "log_requests_middleware",
        "tenant_context_middleware",
        "add_security_headers",
    ]


def test_request_id_and_tenant_context_correlated_without_pii():
    buf = io.StringIO()
    configure_logging(log_level="INFO", environment="production", stream=buf)

    mini = FastAPI()
    mini.middleware("http")(add_security_headers)
    mini.middleware("http")(tenant_context_middleware)
    mini.middleware("http")(log_requests_middleware)

    log = structlog.get_logger("tests.mini")

    @mini.get("/api/v1/protected-ping")
    async def protected_ping(request: Request):
        log.info("inside_route_handler", step="ok")
        return {"request_id": request.state.request_id}

    @mini.get("/api/v1/crash")
    async def crash_route():
        raise ValueError("unexpected crash")

    @mini.exception_handler(Exception)
    async def _err(request: Request, exc: Exception):
        from app.main import global_exception_handler

        return await global_exception_handler(request, exc)

    uid = uuid4()
    tid = uuid4()
    secret_email = "private-person@example.com"
    token = build_token_pair(
        SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email=secret_email,
            rolle="admin",
            token_version=0,
        )
    )["access_token"]

    client = TestClient(mini, raise_server_exceptions=False)

    # 1. Unauthenticated -> 401 still wrapped by log_requests_middleware with X-Request-ID
    r_unauth = client.get("/api/v1/protected-ping")
    assert r_unauth.status_code == 401
    assert "X-Request-ID" in r_unauth.headers

    # 2. Authenticated -> request_id + tenant_id + user_id + role correlated across all log events
    r_ok = client.get("/api/v1/protected-ping", headers={"Authorization": f"Bearer {token}"})
    assert r_ok.status_code == 200
    req_id = r_ok.headers["X-Request-ID"]
    assert r_ok.json()["request_id"] == req_id
    assert structlog.contextvars.get_contextvars() == {}

    # 3. Unhandled exception -> global_exception_handler includes request_id + exc_info traceback
    r_err = client.get("/api/v1/crash", headers={"Authorization": f"Bearer {token}"})
    assert r_err.status_code == 500
    err_req_id = r_err.headers["X-Request-ID"]
    assert r_err.json()["request_id"] == err_req_id

    raw_logs = buf.getvalue()
    assert secret_email not in raw_logs
    assert token not in raw_logs

    records = [json.loads(line) for line in raw_logs.splitlines() if line.strip()]
    ok_records = [r for r in records if r.get("request_id") == req_id]
    assert [r["event"] for r in ok_records] == [
        "request_started",
        "token_decoded",
        "auth_success",
        "inside_route_handler",
        "request_completed",
    ]
    for rec in ok_records[2:]:
        assert rec["tenant_id"] == str(tid)
        assert rec["user_id"] == str(uid)
        assert rec["role"] == "admin"

    crash_records = [r for r in records if r.get("request_id") == err_req_id]
    unhandled = next(r for r in crash_records if r["event"] == "unhandled_exception")
    assert "ValueError: unexpected crash" in unhandled["exception"]


def test_calc_engine_is_pure_and_trace_summary_covers_all_stages():
    calc_dir = Path(run_calculation_pipeline.__code__.co_filename).parent
    for py_file in calc_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
                assert not (names & {"logging", "structlog"}), f"Logger import in pure {py_file.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in {"logging", "structlog"}, f"Logger import in pure {py_file.name}"

    snap = RuleSnapshot(
        rule_model_id="TRACE-TEST",
        rule_snapshot_version=2,
        effective_from=date(2026, 1, 1),
        rounding_mode=RoundingMode.DAILY_NET_SUM,
        rounding_interval_min=5,
        hourly_wage_eur=Decimal("25.00"),
    )
    events = (
        RawClockEvent("e1", "EMP-T", ClockEventType.CLOCK_IN, datetime(2026, 6, 15, 4, 0, tzinfo=timezone.utc)),
        RawClockEvent("e2", "EMP-T", ClockEventType.BREAK_START, datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)),
        RawClockEvent("e3", "EMP-T", ClockEventType.BREAK_END, datetime(2026, 6, 15, 10, 45, tzinfo=timezone.utc)),
        RawClockEvent("e4", "EMP-T", ClockEventType.CLOCK_OUT, datetime(2026, 6, 15, 15, 30, tzinfo=timezone.utc)),  # 10h45m net -> ArbZG RED
    )
    res = run_calculation_pipeline(
        payroll_period_id="2026-06",
        employee_id="EMP-T",
        raw_events=events,
        rule_snapshot=snap,
    )
    summary = res.trace_summary()
    serialized = json.dumps(summary)
    assert "ARBZG_MAX_10H_EXCEEDED" in serialized

    expected_stages = {stage.value for stage in CalculationStageCode}
    assert expected_stages <= set(summary["stages_executed"])
    assert summary["rules_applied"]["rule_model_id"] == "TRACE-TEST"
    assert summary["rules_applied"]["rounding_mode"] == "DAILY_NET_SUM"
    assert summary["break_deductions"]["qualifying_break_min"] == 45
    assert summary["arbzg_decisions"]["compliance_status"] == ComplianceStatus.RED.value
    assert "ARBZG_MAX_10H_EXCEEDED" in summary["arbzg_decisions"]["blocking_codes"]
    assert summary["totals"]["paid_net_min"] == 645


def test_ist_abgleich_bridge_emits_debug_and_info_on_arbzg_warning():
    buf = io.StringIO()
    configure_logging(log_level="DEBUG", environment="production", stream=buf)

    tid = uuid4()
    ts = SimpleNamespace(tenant_id=tid, rundung="keine", pause_automatisch=True)
    tag = date(2026, 6, 15)

    # Normal 8h shift -> GREEN -> DEBUG log
    green_events = [
        SimpleNamespace(typ="kommen", timestamp=datetime(2026, 6, 15, 6, 0, tzinfo=timezone.utc)),
        SimpleNamespace(typ="pause_start", timestamp=datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)),
        SimpleNamespace(typ="pause_ende", timestamp=datetime(2026, 6, 15, 10, 30, tzinfo=timezone.utc)),
        SimpleNamespace(typ="gehen", timestamp=datetime(2026, 6, 15, 14, 30, tzinfo=timezone.utc)),
    ]
    structlog.contextvars.bind_contextvars(request_id="req-bridge-1")
    ist_abgleich_bridge.berechne_tag_10_stufen(
        green_events, tag, soll_minuten=480, tenant_settings=ts, employee_id="EMP-GREEN"
    )

    # >10h shift -> ArbZG RED -> INFO log
    red_events = [
        SimpleNamespace(typ="kommen", timestamp=datetime(2026, 6, 15, 5, 0, tzinfo=timezone.utc)),
        SimpleNamespace(typ="pause_start", timestamp=datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)),
        SimpleNamespace(typ="pause_ende", timestamp=datetime(2026, 6, 15, 10, 45, tzinfo=timezone.utc)),
        SimpleNamespace(typ="gehen", timestamp=datetime(2026, 6, 15, 16, 30, tzinfo=timezone.utc)),
    ]
    ist_abgleich_bridge.berechne_tag_10_stufen(
        red_events, tag, soll_minuten=480, tenant_settings=ts, employee_id="EMP-RED"
    )
    structlog.contextvars.clear_contextvars()

    evals = [
        json.loads(line)
        for line in buf.getvalue().splitlines()
        if line.strip() and json.loads(line).get("event") == "calc_engine_evaluated"
    ]
    assert len(evals) == 2
    assert evals[0]["level"] == "debug"
    assert evals[0]["employee_id"] == "EMP-GREEN"
    assert evals[0]["tenant_id"] == str(tid)
    assert evals[0]["request_id"] == "req-bridge-1"
    assert evals[0]["trace_summary"]["arbzg_decisions"]["compliance_status"] == "GREEN"

    assert evals[1]["level"] == "info"
    assert evals[1]["employee_id"] == "EMP-RED"
    assert "ARBZG_MAX_10H_EXCEEDED" in evals[1]["blocking_codes"]
    assert evals[1]["trace_summary"]["arbzg_decisions"]["compliance_status"] == "RED"


def _regeln_client(rolle: str):
    uid = uuid4()
    tid = uuid4()
    konto = SimpleNamespace(
        user_id=uid,
        tenant_id=tid,
        email=f"{rolle}@example.com",
        role=rolle,
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email=f"{rolle}@example.com",
            rolle=rolle,
            is_active=True,
            preferred_locale="de",
        ),
    )
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(regeln_router.router, prefix="/api/v1")

    async def _db():
        yield AsyncMock()

    app.dependency_overrides[get_db] = _db
    if rolle in ("admin", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"):
        app.dependency_overrides[get_current_user] = lambda: konto
        app.dependency_overrides[require_backoffice] = lambda: konto
    if rolle == "admin":
        app.dependency_overrides[require_tenant_admin] = lambda: konto

    token = build_token_pair(
        SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email=f"{rolle}@example.com",
            rolle=rolle,
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"}), app


def test_regeln_simulate_include_trace_flag_and_auth():
    client, _ = _regeln_client("admin")
    with client:
        r_plain = client.post("/api/v1/regeln/simulate", json={"snapshot": {}})
        assert r_plain.status_code == 200
        assert "trace" not in r_plain.json()

        r_trace = client.post("/api/v1/regeln/simulate?include_trace=1", json={"snapshot": {}})
        assert r_trace.status_code == 200
        body = r_trace.json()
        assert "trace" in body
        assert "stages_executed" in body["trace"]
        assert "break_deductions" in body["trace"]
        assert "arbzg_decisions" in body["trace"]

    # Non-backoffice role ("mitarbeiter") cannot access simulate or trace
    ma_client, ma_app = _regeln_client("mitarbeiter")
    uid = uuid4()
    tid = uuid4()
    ma_konto = SimpleNamespace(
        user_id=uid,
        tenant_id=tid,
        role="mitarbeiter",
        mitarbeiter=SimpleNamespace(id=uid, tenant_id=tid, rolle="mitarbeiter", is_active=True),
    )
    ma_app.dependency_overrides[get_current_user] = lambda: ma_konto
    with ma_client:
        r_forbidden = ma_client.post("/api/v1/regeln/simulate?include_trace=1", json={"snapshot": {}})
        assert r_forbidden.status_code == 403


def _telemetry_client():
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.middleware("http")(log_requests_middleware)
    app.add_middleware(ForwardedClientIpMiddleware)
    app.include_router(telemetry_router.router, prefix="/api/v1")
    return TestClient(app)


def test_telemetry_client_errors_sanitizes_logs_and_validates():
    buf = io.StringIO()
    configure_logging(log_level="INFO", environment="production", stream=buf)

    fake_jwt = "eyJ" + "headerPart123.payloadPart456.sigPart789"
    with _telemetry_client() as client:
        resp = client.post(
            "/api/v1/telemetry/client-errors",
            headers={"X-Forwarded-For": "198.51.100.2, 10.10.0.50"},
            json={
                "kind": "react_error_boundary",
                "name": "TypeError",
                "message": f"Crash for alice@example.com\r\nFAKE_LOG token=secret123 {fake_jwt}",
                "route": "/passwort-reset?token=resetSecret999&email=alice@example.com",
                "request_id": "req-prev-api-9",
                "release": "abc1234",
                "breadcrumbs": [
                    {
                        "ts": "2026-12-16T21:00:00Z",
                        "kind": "route",
                        "target": "/planer?password=mySecretPassword",
                    },
                    {
                        "ts": "2026-12-16T21:00:01Z",
                        "kind": "api_error",
                        "target": "GET /api/v1/mitarbeiter",
                        "status_code": 500,
                        "request_id": "req-prev-api-9",
                        "detail": "Bearer verySecretBearerTokenValue",
                    },
                ],
            },
        )
        assert resp.status_code == 202
        ack = resp.json()
        assert ack["accepted"] is True
        assert ack["request_id"] == resp.headers["X-Request-ID"]

        # Strict validation: empty {} -> 422, extra field -> 422, >50 breadcrumbs -> 422
        assert client.post("/api/v1/telemetry/client-errors", json={}).status_code == 422
        assert (
            client.post(
                "/api/v1/telemetry/client-errors",
                json={"message": "boom", "unexpected_field": 1},
            ).status_code
            == 422
        )
        too_many = [
            {"ts": "2026-12-16T21:00:00Z", "kind": "info", "target": f"step-{i}"}
            for i in range(51)
        ]
        assert (
            client.post(
                "/api/v1/telemetry/client-errors",
                json={"message": "boom", "breadcrumbs": too_many},
            ).status_code
            == 422
        )

    raw = buf.getvalue()
    assert "alice@example.com" not in raw
    assert fake_jwt not in raw
    assert "resetSecret999" not in raw
    assert "mySecretPassword" not in raw
    assert "verySecretBearerTokenValue" not in raw
    assert "FAKE_LOG" in raw  # sanitized on single line, never injected newline

    events = [json.loads(line) for line in raw.splitlines() if line.strip()]
    err_log = next(e for e in events if e["event"] == "frontend_client_error")
    assert err_log["route"] == "/passwort-reset"
    assert "[email]" in err_log["error_message"]
    assert "[jwt]" in err_log["error_message"]
    assert "\n" not in err_log["error_message"]
    assert err_log["breadcrumbs"][0]["target"] == "/planer"
    assert "Bearer [redacted]" in err_log["breadcrumbs"][1]["detail"]


def test_telemetry_client_errors_rate_limited():
    # Isolated remote IP via trusted proxy chain so 127.0.0.1 rate bucket stays untouched
    with _telemetry_client() as client:
        statuses = []
        for idx in range(32):
            r = client.post(
                "/api/v1/telemetry/client-errors",
                headers={"X-Forwarded-For": "198.51.100.1, 203.0.113.77"},
                json={"message": f"err-{idx}"},
            )
            statuses.append(r.status_code)
        assert statuses[:30] == [202] * 30
        assert statuses[30:] == [429, 429]
