"""Wave 2A backend verification: D2 Simulator/Rules, §12.3 Stichtag/Historie, D1 Inbox/§12.2, §12.1 VAPID Push & §12.5 Locale."""
from __future__ import annotations

import base64
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from slowapi.errors import RateLimitExceeded

from app.core.auth import (
    get_current_tenant_id,
    get_current_user,
    require_backoffice,
    require_tenant_admin,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.audit_change_history import AuditChangeHistory, TarifRateSliceModel
from app.models.wave2a import AutoPauseKonflikt, NachbearbeitungAntrag
from app.routers import inbox as inbox_router
from app.routers import notifications as notif_router
from app.routers import regeln as regeln_router
from app.routers import tarif_slices as tarif_router
from app.services.auth_service import build_token_pair
from app.services.webpush_service import (
    build_vapid_authorization,
    compute_live_alerts,
    dispatch_alert_with_fallback,
    encrypt_aes128gcm_payload,
)

TENANT = uuid4()


def _konto(rolle: str, user_id=None):
    uid = user_id or uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
            rolle=rolle,
            is_active=True,
            erfasst_eigene_zeit=(rolle in ("mitarbeiter", "kolonnenführer")),
            preferred_locale="de",
            notify_target_reached=False,
            notify_arbzg_warning=True,
            notify_forgot_clockout=True,
            notify_forgot_clockout_hours=11,
            full_name=f"Test {rolle}",
        ),
    )


def _client(router, konto, db_session):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(router, prefix="/api/v1")

    async def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: konto
    app.dependency_overrides[get_current_tenant_id] = lambda: konto.tenant_id
    app.dependency_overrides[require_backoffice] = lambda: konto
    app.dependency_overrides[require_tenant_admin] = lambda: konto
    token = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=konto.tenant_id,
            email=konto.email,
            rolle=konto.mitarbeiter.rolle,
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def test_regeln_templates_and_live_simulator_g01_and_g02():
    admin = _konto("admin")
    db = AsyncMock()
    with _client(regeln_router.router, admin, db) as client:
        r_tpl = client.get("/api/v1/regeln/templates")
        assert r_tpl.status_code == 200
        body_tpl = r_tpl.json()
        assert len(body_tpl["templates"]) == 7
        assert body_tpl["matrix_pairs_count"] == 45

        # G01: double rounding -> HTTP 422 RULE_CONFLICT
        r_g01 = client.post(
            "/api/v1/regeln/simulate",
            json={
                "snapshot": {
                    "rounding_mode": "PER_PUNCH",
                    "requested_rounding_modes": ["PER_PUNCH", "DAILY_NET_SUM"],
                }
            },
        )
        assert r_g01.status_code == 422
        assert r_g01.json()["detail"]["code"] == "RULE_CONFLICT"

        # G02: karenz_pinned skips PER_PUNCH rounding -> 485m
        r_g02 = client.post(
            "/api/v1/regeln/simulate",
            json={
                "snapshot": {
                    "rounding_mode": "PER_PUNCH",
                    "rounding_interval_min": 15,
                    "rounding_direction": "EMPLOYER_FAVORABLE",
                    "karenz_before_min": 20,
                    "acknowledged_risks": ["EMPLOYER_ROUNDING_PER_PUNCH_RISK", "EMPLOYER_FAVORABLE_ROUNDING_RISK", "KARENZ_PINNED_SKIP_PER_PUNCH_REQUIRED"],
                },
                "work_date": "2026-03-16",
                "sched_start": "07:10",
                "sched_end": "15:45",
                "punch_in": "06:55",
                "punch_out": "15:45",
                "break_start": "12:00",
                "break_end": "12:30",
            },
        )
        assert r_g02.status_code == 200
        sim = r_g02.json()
        assert sim["timeline"]["bewertet"]["karenz_pinned"] is True
        assert sim["day_summary"]["paid_net_min"] == 485
        assert len(sim["steps"]) >= 4


@pytest.mark.asyncio
async def test_tarif_slices_valid_from_future_and_audit_history():
    admin = _konto("admin")
    qual_id = uuid4()
    row_2026 = TarifRateSliceModel(
        id=uuid4(),
        tenant_id=TENANT,
        entity_type="tarif_rate",
        entity_id=qual_id,
        code="MEISTER",
        label="Meister",
        hourly_rate_eur=Decimal("50.00"),
        valid_from=date(2026, 1, 1),
        reason="Start 2026",
        is_active=True,
        created_at_utc=datetime.now(timezone.utc),
    )
    row_2027 = TarifRateSliceModel(
        id=uuid4(),
        tenant_id=TENANT,
        entity_type="tarif_rate",
        entity_id=qual_id,
        code="MEISTER",
        label="Meister",
        hourly_rate_eur=Decimal("56.00"),
        valid_from=date(2027, 1, 1),
        reason="Tarif 2027",
        is_active=True,
        created_at_utc=datetime.now(timezone.utc),
    )

    res_list = MagicMock()
    res_list.scalars.return_value.all.return_value = [row_2026, row_2027]
    db = AsyncMock()
    db.execute = AsyncMock(return_value=res_list)

    with _client(tarif_router.router, admin, db) as client:
        r_get = client.get("/api/v1/tarif-slices?reference_date=2026-12-12")
        assert r_get.status_code == 200
        payload = r_get.json()
        assert payload["current"][0]["hourly_rate_eur"] == "50.00"
        assert payload["scheduled"][0]["hourly_rate_eur"] == "56.00"

        # Test scheduling a new slice writes TarifRateSliceModel + AuditChangeHistory
        added = []
        db.add = MagicMock(side_effect=lambda obj: added.append(obj))
        res_prev = MagicMock()
        res_prev.scalars.return_value.all.return_value = [row_2026]
        db.execute = AsyncMock(return_value=res_prev)

        r_post = client.post(
            "/api/v1/tarif-slices",
            json={
                "entity_type": "tarif_rate",
                "entity_id": str(qual_id),
                "code": "MEISTER",
                "label": "Meister",
                "hourly_rate_eur": "56.00",
                "valid_from": "2027-01-01",
                "reason": "Tarifvertrag 2027 Anpassung",
            },
        )
        assert r_post.status_code == 201
        assert any(isinstance(o, TarifRateSliceModel) for o in added)
        hist = [o for o in added if isinstance(o, AuditChangeHistory)]
        assert len(hist) == 1
        assert "hourly_rate_eur" in hist[0].changed_fields


def test_d1_auto_pause_3_actions_and_m4_nachbearbeitung_gate():
    admin = _konto("admin")
    emp = _konto("mitarbeiter")
    konflikt_id = uuid4()
    konflikt = AutoPauseKonflikt(
        id=konflikt_id,
        tenant_id=TENANT,
        user_id=emp.user_id,
        work_date=date(2026, 12, 10),
        raw_gross_min=510,
        recorded_break_min=0,
        auto_break_min=30,
        raw_order_min=510,
        effective_order_min=510,
        state="AUTO_BREAK_UNREVIEWED",
        reminded_count=0,
    )

    def _make_exec(row_obj):
        r = MagicMock()
        r.scalar_one_or_none.return_value = row_obj
        r.scalars.return_value.first.return_value = None  # period not closed
        return r

    db = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()

    # 1. Button 1 < 15m -> 422 MIN_BREAK_UNDER_15M
    db.execute = AsyncMock(side_effect=[_make_exec(konflikt), _make_exec(None)])
    with _client(inbox_router.router, admin, db) as client:
        r_short = client.post(
            f"/api/v1/inbox/auto-pause/{konflikt_id}/resolve-break",
            json={
                "break_start_utc": "2026-12-10T11:00:00Z",
                "break_end_utc": "2026-12-10T11:10:00Z",
                "reason": "Kurze Pause nachtragen",
            },
        )
        assert r_short.status_code == 422
        assert r_short.json()["detail"]["code"] == "MIN_BREAK_UNDER_15M"

    # 2. Button 1 >= 15m -> 200 RESOLVED_REAL_BREAK & synced effective_order_min = 510 - 30 = 480
    db.execute = AsyncMock(side_effect=[_make_exec(konflikt), _make_exec(None)])
    with _client(inbox_router.router, admin, db) as client:
        r_ok = client.post(
            f"/api/v1/inbox/auto-pause/{konflikt_id}/resolve-break",
            json={
                "break_start_utc": "2026-12-10T11:00:00Z",
                "break_end_utc": "2026-12-10T11:30:00Z",
                "reason": "Echte Mittagspause nachtragen",
            },
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["state"] == "RESOLVED_REAL_BREAK"
        assert r_ok.json()["effective_order_min"] == 480

    # 3. Button 3 BAG 5 AZR 51/24 override keeps raw_order_min = 510
    konflikt.state = "AUTO_BREAK_UNREVIEWED"
    konflikt.effective_order_min = 510
    db.execute = AsyncMock(side_effect=[_make_exec(konflikt), _make_exec(None)])
    with _client(inbox_router.router, admin, db) as client:
        r_ovr = client.post(
            f"/api/v1/inbox/auto-pause/{konflikt_id}/override",
            json={"override_reason_code": "BETONAGE", "reason": "Durchlaufende Betonage vor Ort"},
        )
        assert r_ovr.status_code == 200
        assert r_ovr.json()["state"] == "OVERRIDDEN_WORKED_THROUGH"
        assert r_ovr.json()["effective_order_min"] == 510

    # 4. §12.2 M4 Nachbearbeitung blocks admin (2-account rule) & allows employee -> PENDING_APPROVAL
    with _client(inbox_router.router, admin, db) as client_adm:
        r_adm = client_adm.post(
            "/api/v1/inbox/nachbearbeitungen",
            json={
                "work_date": "2026-12-11",
                "edit_kind": "MISSING_BREAK",
                "after_json": {"break": "12:00-12:30"},
                "reason": "Mittagspause nachzutragen",
            },
        )
        assert r_adm.status_code == 403

    with _client(inbox_router.router, emp, db) as client_emp:
        r_emp = client_emp.post(
            "/api/v1/inbox/nachbearbeitungen",
            json={
                "work_date": "2026-12-11",
                "edit_kind": "MISSING_BREAK",
                "before_json": {"break": None},
                "after_json": {"break": "12:00-12:30"},
                "reason": "Mittagspause vergessen zu stempeln",
            },
        )
        assert r_emp.status_code == 201
        assert r_emp.json()["status"] == "PENDING_APPROVAL"


@pytest.mark.asyncio
async def test_vapid_push_crypto_live_alerts_and_demo_email_suppression(monkeypatch):
    # Real ECDSA P-256 VAPID & RFC 8291 aes128gcm payload check
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_raw = priv.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    priv_raw = priv.private_numbers().private_value.to_bytes(32, "big")
    priv_b64 = base64.urlsafe_b64encode(priv_raw).rstrip(b"=").decode()
    pub_b64 = base64.urlsafe_b64encode(pub_raw).rstrip(b"=").decode()

    auth_hdr = build_vapid_authorization(
        endpoint="https://updates.push.services.mozilla.com/wpush/v2/test",
        private_key_str=priv_b64,
        public_key_b64=pub_b64,
        subject="mailto:test@timestamps.local",
    )
    assert auth_hdr.startswith("vapid t=")
    assert f", k={pub_b64}" in auth_hdr

    ua_priv = ec.generate_private_key(ec.SECP256R1())
    ua_pub = base64.urlsafe_b64encode(
        ua_priv.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    ).rstrip(b"=").decode()
    ua_auth = base64.urlsafe_b64encode(b"1234567890abcdef").rstrip(b"=").decode()
    cipher = encrypt_aes128gcm_payload(
        payload_bytes=b'{"code":"ARBZG_9H30_WARN"}',
        subscriber_p256dh_b64=ua_pub,
        subscriber_auth_b64=ua_auth,
    )
    assert len(cipher) > 86

    # Alerts check: opt-in TARGET_REACHED, 9:30h warn, 9:45h urgent, 11h forgot clockout
    alerts = compute_live_alerts(
        worked_today_min=590,
        target_today_min=480,
        open_punch_elapsed_min=670,
        notify_target_reached=True,
        notify_arbzg_warning=True,
        notify_forgot_clockout=True,
        notify_forgot_clockout_hours=11,
    )
    codes = {a.code for a in alerts}
    assert {"TARGET_REACHED", "ARBZG_9H45_URGENT", "FORGOT_CLOCKOUT"} <= codes

    # DEMO_MODE must strictly suppress external fallback mail
    from app.services import webpush_service

    monkeypatch.setattr(webpush_service.settings, "DEMO_MODE", True)
    res_demo = await dispatch_alert_with_fallback(
        subscriptions=[],
        user_email="user@example.com",
        alert_code="ARBZG_9H30_WARN",
        title="ArbZG",
        body="9:30h",
    )
    assert res_demo["suppressed_in_demo"] is True
    assert res_demo["email_sent"] is False
