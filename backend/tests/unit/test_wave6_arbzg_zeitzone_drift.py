"""
Wave 6: konfigurierbare ArbZG-Zeitzone + Clock-Drift-Policy.

Gedeckt: die Policy-Entscheidung (bewerte_clock_drift), die Loader-
Resolverkette (Auftrag > Mandant > Default), DST-Grenztage (Fall-back
25.10.2026 / Spring-forward 29.03.2026), die Drift-Gates im Stempel-Pfad
(Block = atomares Audit + 422, Warn = Audit in derselben TX + additives
Response-Feld) und die Admin-Endpoints /settings/arbzg + /settings/clock-drift.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from zoneinfo import ZoneInfo

import app.services.clockin_service as clockin_service
from app.core.auth import get_current_tenant_id, require_tenant_admin
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.models.schemas import ClockInRequest
from app.models.tenant import TenantSettings
from app.routers import settings_arbzg
from app.services.arbzg_kontext import (
    DEFAULT_ARBZG_ZEITZONE,
    DEFAULT_DRIFT_BLOCK_SEC,
    DEFAULT_DRIFT_WARN_SEC,
    ClockDriftPolicy,
    bewerte_clock_drift,
    drift_warnung_text,
    lade_arbzg_zeitzone,
    lade_clock_drift_policy,
)
from app.services.arbzg_service import ArbZGService
from app.services.auth_service import build_token_pair
from app.utils.schichtpaarung import LOKALE_ZEITZONE, resolve_zeitzone

TENANT = uuid4()
USER = uuid4()
AUFTRAG = uuid4()
NOW = datetime(2026, 10, 20, 7, 30, tzinfo=timezone.utc)


def _req(path="/api/v1/zeiterfassung/clockin", method="POST"):
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest-wave6")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


class _QueueDb:
    """Fake-AsyncSession mit Zeilen-Queue für die Loader (Reihenfolge:
    Auftrag-Zeile zuerst, dann Mandant-Zeile)."""

    def __init__(self, rows):
        self._rows = list(rows)
        self.commit = AsyncMock()
        self.rollback = AsyncMock()

    async def execute(self, stmt):
        row = self._rows.pop(0) if self._rows else None
        return SimpleNamespace(scalar_one_or_none=lambda: row)


# =============================================================================
# bewerte_clock_drift (reine Policy-Entscheidung)
# =============================================================================

@pytest.mark.parametrize(
    "warn,block,drift,erwartet",
    [
        (120, 600, 599, "warn"),
        (120, 600, 600, "block"),
        (120, 600, 700, "block"),
        (120, 600, -700, "block"),
        (120, 600, 120, "warn"),
        (120, 600, 119, None),
        (120, 600, -200, "warn"),
        (None, 600, 100, None),
        (120, None, 10000, "warn"),
        (None, None, 999999, None),
    ],
)
def test_bewerte_clock_drift_stufen(warn, block, drift, erwartet):
    policy = ClockDriftPolicy(warn_sec=warn, block_sec=block)
    assert bewerte_clock_drift(policy, drift) == erwartet


def test_bewerte_clock_drift_defaults_gegen():
    policy = ClockDriftPolicy(warn_sec=DEFAULT_DRIFT_WARN_SEC, block_sec=DEFAULT_DRIFT_BLOCK_SEC)
    assert bewerte_clock_drift(policy, 121) == "warn"
    assert bewerte_clock_drift(policy, 600) == "block"
    assert bewerte_clock_drift(policy, 60) is None


# =============================================================================
# drift_warnung_text
# =============================================================================

def test_drift_warnung_text_format():
    policy = ClockDriftPolicy(warn_sec=120, block_sec=600)
    text = drift_warnung_text(200, policy)
    assert "3:20" in text and "vor" in text and "Toleranz 2 min" in text
    assert "synchronisieren" in text
    nach = drift_warnung_text(-90, policy)
    assert "1:30" in nach and "nach" in nach


# =============================================================================
# lade_arbzg_zeitzone (Auftrag > Mandant > Default)
# =============================================================================

async def test_lade_zeitzone_ohne_zeilen_gibt_default():
    db = _QueueDb([])
    tz = await lade_arbzg_zeitzone(db, TENANT)
    assert tz == DEFAULT_ARBZG_ZEITZONE


async def test_lade_zeitzone_mandant_gewinnt_ohne_auftrag():
    db = _QueueDb(["Europe/London"])
    tz = await lade_arbzg_zeitzone(db, TENANT, auftrag_id=None)
    assert tz == "Europe/London"


async def test_lade_zeitzone_auftrag_ueber_mandant():
    db = _QueueDb(["Europe/London", "Europe/Berlin"])
    tz = await lade_arbzg_zeitzone(db, TENANT, auftrag_id=AUFTRAG)
    assert tz == "Europe/London"


async def test_lade_zeitzone_auftrag_null_faellt_auf_mandant():
    db = _QueueDb([None, "Europe/London"])
    tz = await lade_arbzg_zeitzone(db, TENANT, auftrag_id=AUFTRAG)
    assert tz == "Europe/London"


async def test_lade_zeitzone_gibt_rohen_string_zurueck():
    # Tolerant by design: der Loader validiert nicht, er liefert nur den
    # Namen — ein kaputter Wert darf das Stempeln nicht blockieren.
    db = _QueueDb(["Mars/Olympus"])
    tz = await lade_arbzg_zeitzone(db, TENANT, auftrag_id=None)
    assert tz == "Mars/Olympus"


# =============================================================================
# lade_clock_drift_policy (Defaults bei fehlender Zeile/NULL)
# =============================================================================

def _drift_db(first_result):
    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.execute = AsyncMock(return_value=SimpleNamespace(first=lambda: first_result))
    return db


async def test_lade_drift_policy_ohne_zeile_gibt_defaults():
    policy = await lade_clock_drift_policy(_drift_db(None), TENANT)
    assert policy.warn_sec == DEFAULT_DRIFT_WARN_SEC
    assert policy.block_sec == DEFAULT_DRIFT_BLOCK_SEC


async def test_lade_drift_policy_liest_zeile():
    policy = await lade_clock_drift_policy(_drift_db((300, 900)), TENANT)
    assert (policy.warn_sec, policy.block_sec) == (300, 900)


async def test_lade_drift_policy_nulls_werden_defaults():
    policy = await lade_clock_drift_policy(_drift_db((None, None)), TENANT)
    assert (policy.warn_sec, policy.block_sec) == (DEFAULT_DRIFT_WARN_SEC, DEFAULT_DRIFT_BLOCK_SEC)


async def test_lade_drift_policy_gemischt():
    policy = await lade_clock_drift_policy(_drift_db((300, None)), TENANT)
    assert (policy.warn_sec, policy.block_sec) == (300, DEFAULT_DRIFT_BLOCK_SEC)


# =============================================================================
# normalisiere_ereigniszeiten (event_timezone + Drift-Berechnung)
# =============================================================================

def test_normalisiere_invalid_tz_schema_422():
    # Die IANA-Validierung sitzt am ClockInRequest-Schema: der Dienst
    # bekommt nur noch gueltige Zonen zu sehen.
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ClockInRequest(typ="kommen", event_timezone="Mars/Olympus")


def test_normalisiere_leere_tz_schema_422():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ClockInRequest(typ="kommen", event_timezone="   ")


def test_normalisiere_drift_aus_sent_utc():
    data = ClockInRequest(
        typ="kommen",
        occurred_at_utc=NOW - timedelta(seconds=60),
        client_sent_at_utc=NOW + timedelta(seconds=120),
    )
    zeiten = clockin_service.normalisiere_ereigniszeiten(data, NOW)
    assert zeiten.client_drift_sec == 120
    assert zeiten.occ_utc == NOW - timedelta(seconds=60)
    assert zeiten.sent_utc == NOW + timedelta(seconds=120)


def test_normalisiere_naive_zeiten_werden_utc():
    naive = NOW.replace(tzinfo=None)
    data = ClockInRequest(typ="kommen", occurred_at_utc=naive)
    zeiten = clockin_service.normalisiere_ereigniszeiten(data, NOW)
    assert zeiten.occ_utc.tzinfo is not None


# =============================================================================
# Zeitzone + DST-Grenztage
# =============================================================================

def test_resolve_zeitzone_fallbacks():
    assert resolve_zeitzone(None) == ZoneInfo("Europe/Berlin")
    assert resolve_zeitzone("") == ZoneInfo("Europe/Berlin")
    assert resolve_zeitzone("Europe/London") == ZoneInfo("Europe/London")
    with pytest.raises(Exception):
        resolve_zeitzone("Mars/Olympus")
    assert resolve_zeitzone("Mars/Olympus", fallback_on_invalid=True) == ZoneInfo("Europe/Berlin")


def test_tagesbeginn_fall_back_2026():
    # 25.10.2026: 03:00 CEST -> 02:00 CET. Lokale Mitternacht = 22:00Z Vortag.
    ref = datetime(2026, 10, 25, 12, 0, tzinfo=ZoneInfo("Europe/Berlin"))
    start = ArbZGService._lokaler_tagesbeginn(ref)
    assert start == datetime(2026, 10, 24, 22, 0, tzinfo=timezone.utc)


def test_tagesbeginn_spring_forward_2026():
    # 29.03.2026: 02:00 -> 03:00. Lokale Mitternacht = 23:00Z Vortag.
    ref = datetime(2026, 3, 29, 12, 0, tzinfo=ZoneInfo("Europe/Belgium".replace("Belgium", "Berlin")))
    start = ArbZGService._lokaler_tagesbeginn(ref)
    assert start == datetime(2026, 3, 28, 23, 0, tzinfo=timezone.utc)


def test_tagesbeginn_london_fall_back():
    # London dreht am 25.10.2026 um 02:00 BST -> 01:00 GMT: lokale Mitternacht
    # liegt eine Stunde spaeter als in Berlin (23:00Z).
    ref = datetime(2026, 10, 25, 12, 0, tzinfo=ZoneInfo("Europe/London"))
    start = ArbZGService._lokaler_tagesbeginn(ref, tz=ZoneInfo("Europe/London"))
    assert start == datetime(2026, 10, 24, 23, 0, tzinfo=timezone.utc)


# =============================================================================
# Drift-Gates im Stempel-Pfad (fuehre_clockin_aus)
# =============================================================================

def _clockin_fixtures(monkeypatch, *, policy):
    entry = SimpleNamespace(id=uuid4())
    ze_repo = SimpleNamespace(create=AsyncMock(return_value=entry))
    audit_log = AsyncMock()
    monkeypatch.setattr(clockin_service, "lade_mandanten_rundung", AsyncMock(return_value="keine"))
    monkeypatch.setattr(clockin_service, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    monkeypatch.setattr(clockin_service, "lade_clock_drift_policy", AsyncMock(return_value=policy))
    monkeypatch.setattr(clockin_service, "_assert_tenant_reference", AsyncMock())
    monkeypatch.setattr(
        clockin_service,
        "rundung_service",
        SimpleNamespace(runde_zeit=lambda timestamp, rundung, richtung="mathematisch": NOW),
    )
    monkeypatch.setattr(clockin_service, "ZeiteintragRepo", MagicMock(return_value=ze_repo))
    monkeypatch.setattr(
        clockin_service,
        "ArbZGService",
        MagicMock(return_value=SimpleNamespace(validate_clock_in=AsyncMock(return_value=[]))),
    )
    monkeypatch.setattr(clockin_service, "AuditRepo", MagicMock(return_value=SimpleNamespace(log=audit_log)))
    monkeypatch.setattr(
        clockin_service, "GPSConsentRepo", MagicMock(return_value=SimpleNamespace(record_consent=AsyncMock()))
    )
    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    return SimpleNamespace(db=db, audit_log=audit_log, ze_repo=ze_repo, entry=entry)


async def test_drift_block_422_mit_atomarem_audit(monkeypatch):
    fx = _clockin_fixtures(monkeypatch, policy=ClockDriftPolicy(warn_sec=120, block_sec=600))
    data = ClockInRequest(
        typ="kommen",
        auftrag_id=AUFTRAG,
        client_sent_at_utc=NOW + timedelta(seconds=700),
    )
    with pytest.raises(HTTPException) as exc:
        await clockin_service.fuehre_clockin_aus(
            fx.db, _req(), data, tenant_id=TENANT, user_id=USER, server_time=NOW
        )
    assert exc.value.status_code == 422
    assert exc.value.detail["regel"] == "Clock_Drift_Block"
    fx.audit_log.assert_awaited_once()
    assert fx.audit_log.call_args.kwargs["aktion"] == "clock_drift_block"
    # Block = Audit-only-Commit: kein Stempel, kein Rollback.
    fx.db.commit.assert_awaited_once()
    fx.db.rollback.assert_not_awaited()
    fx.ze_repo.create.assert_not_awaited()


async def test_drift_warn_audit_in_gleicher_tx_und_response_feld(monkeypatch):
    fx = _clockin_fixtures(monkeypatch, policy=ClockDriftPolicy(warn_sec=120, block_sec=600))
    data = ClockInRequest(
        typ="kommen",
        auftrag_id=AUFTRAG,
        client_sent_at_utc=NOW + timedelta(seconds=200),
    )
    resp = await clockin_service.fuehre_clockin_aus(
        fx.db, _req(), data, tenant_id=TENANT, user_id=USER, server_time=NOW
    )
    assert "synchronisieren" in resp.clock_drift_warnung
    aktionen = [c.kwargs["aktion"] for c in fx.audit_log.await_args_list]
    assert "clock_drift_warnung" in aktionen
    # Warn-Audit läuft in derselben TX wie der Stempel: genau ein Commit.
    assert fx.db.commit.await_count == 1
    fx.ze_repo.create.assert_awaited_once()


async def test_ohne_drift_keine_warnung_kein_drift_audit(monkeypatch):
    fx = _clockin_fixtures(monkeypatch, policy=ClockDriftPolicy(warn_sec=120, block_sec=600))
    data = ClockInRequest(typ="kommen", auftrag_id=AUFTRAG)
    resp = await clockin_service.fuehre_clockin_aus(
        fx.db, _req(), data, tenant_id=TENANT, user_id=USER, server_time=NOW
    )
    assert resp.clock_drift_warnung is None
    aktionen = [c.kwargs["aktion"] for c in fx.audit_log.await_args_list]
    assert not [a for a in aktionen if a.startswith("clock_drift")]
    fx.ze_repo.create.assert_awaited_once()


# =============================================================================
# Admin-Endpoints /settings/arbzg + /settings/clock-drift
# =============================================================================

@pytest.fixture
def admin_client(monkeypatch):
    admin = SimpleNamespace(
        user_id=uuid4(),
        email="admin@demo.local",
        mitarbeiter=SimpleNamespace(email="admin@demo.local"),
    )
    token = build_token_pair(
        SimpleNamespace(
            id=admin.user_id,
            tenant_id=TENANT,
            email="admin@demo.local",
            rolle="admin",
            token_version=0,
        )
    )["access_token"]
    session = AsyncMock()
    session.added = []
    session.add = lambda obj: session.added.append(obj)

    @asynccontextmanager
    async def _begin_nested():
        yield

    session.begin_nested = _begin_nested
    limiter.reset()
    app.dependency_overrides[require_tenant_admin] = lambda: admin
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT

    def _db():
        yield session

    app.dependency_overrides[get_db] = _db
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client:
        yield SimpleNamespace(client=client, session=session)
    app.dependency_overrides.clear()
    limiter.reset()


def _audit_mock(monkeypatch):
    audit_log = AsyncMock()
    monkeypatch.setattr(settings_arbzg.AuditRepo, "log", audit_log)
    return audit_log


def test_arbzg_zeitzone_lesen(admin_client):
    row = TenantSettings(tenant_id=TENANT, arbzg_zeitzone="Europe/London")
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: row)
    )
    r = admin_client.client.get("/api/v1/settings/arbzg")
    assert r.status_code == 200
    assert r.json()["arbzg_zeitzone"] == "Europe/London"


def test_arbzg_zeitzone_lesen_fehlt_autocreate_default(admin_client):
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
    )
    r = admin_client.client.get("/api/v1/settings/arbzg")
    assert r.status_code == 200
    assert r.json()["arbzg_zeitzone"] == "Europe/Berlin"


def test_arbzg_zeitzone_speichern_audit_und_commit(admin_client, monkeypatch):
    audit_log = _audit_mock(monkeypatch)
    row = SimpleNamespace(arbzg_zeitzone="Europe/Berlin")
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: row)
    )
    r = admin_client.client.put(
        "/api/v1/settings/arbzg", json={"arbzg_zeitzone": "Europe/London"}
    )
    assert r.status_code == 200
    assert row.arbzg_zeitzone == "Europe/London"
    assert audit_log.call_args.kwargs["aktion"] == "arbzg_zeitzone_aktualisiert"
    assert audit_log.call_args.kwargs["alt_wert"] == {"arbzg_zeitzone": "Europe/Berlin"}
    assert audit_log.call_args.kwargs["neuer_wert"] == {"arbzg_zeitzone": "Europe/London"}
    admin_client.session.commit.assert_awaited_once()


def test_arbzg_zeitzone_put_ungueltig_422(admin_client):
    r = admin_client.client.put(
        "/api/v1/settings/arbzg", json={"arbzg_zeitzone": "Mars/Olympus"}
    )
    assert r.status_code == 422


def test_clock_drift_lesen(admin_client):
    row = TenantSettings(tenant_id=TENANT, clock_drift_warn_sec=300, clock_drift_block_sec=900)
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: row)
    )
    r = admin_client.client.get("/api/v1/settings/clock-drift")
    assert r.status_code == 200
    assert r.json() == {"clock_drift_warn_sec": 300, "clock_drift_block_sec": 900}


def test_clock_drift_lesen_fehlt_autocreate_default(admin_client):
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: None)
    )
    r = admin_client.client.get("/api/v1/settings/clock-drift")
    assert r.status_code == 200
    assert r.json() == {"clock_drift_warn_sec": 120, "clock_drift_block_sec": 600}


def test_clock_drift_speichern_audit_und_commit(admin_client, monkeypatch):
    audit_log = _audit_mock(monkeypatch)
    row = SimpleNamespace(clock_drift_warn_sec=120, clock_drift_block_sec=600)
    admin_client.session.execute = AsyncMock(
        return_value=SimpleNamespace(scalar_one_or_none=lambda: row)
    )
    r = admin_client.client.put(
        "/api/v1/settings/clock-drift",
        json={"clock_drift_warn_sec": 300, "clock_drift_block_sec": 900},
    )
    assert r.status_code == 200
    assert r.json() == {"clock_drift_warn_sec": 300, "clock_drift_block_sec": 900}
    assert row.clock_drift_warn_sec == 300 and row.clock_drift_block_sec == 900
    assert audit_log.call_args.kwargs["aktion"] == "clock_drift_policy_aktualisiert"
    assert audit_log.call_args.kwargs["alt_wert"] == {
        "clock_drift_warn_sec": 120,
        "clock_drift_block_sec": 600,
    }
    admin_client.session.commit.assert_awaited_once()


def test_clock_drift_put_validierung(admin_client):
    # warn >= block -> 422; untere Schranken (ge=10 / ge=30) -> 422.
    for payload in (
        {"clock_drift_warn_sec": 900, "clock_drift_block_sec": 300},
        {"clock_drift_warn_sec": 300, "clock_drift_block_sec": 300},
        {"clock_drift_warn_sec": 5, "clock_drift_block_sec": 600},
        {"clock_drift_warn_sec": 120, "clock_drift_block_sec": 10},
    ):
        r = admin_client.client.put("/api/v1/settings/clock-drift", json=payload)
        assert r.status_code == 422, payload


# =============================================================================
# Auftrag.arbzg_zeitzone (Schema-Validator + Repo-Flag)
# =============================================================================

def test_auftrag_arbzg_zeitzone_validator():
    from pydantic import ValidationError
    from app.models.schemas import AuftragCreateRequest

    with pytest.raises(ValidationError):
        AuftragCreateRequest(name="X", arbzg_zeitzone="Mars/Olympus")
    req = AuftragCreateRequest(name="X", arbzg_zeitzone=" Europe/London ")
    assert req.arbzg_zeitzone == "Europe/London"
    lang = "a" * 65
    with pytest.raises(ValidationError):
        AuftragCreateRequest(name="X", arbzg_zeitzone=lang)
