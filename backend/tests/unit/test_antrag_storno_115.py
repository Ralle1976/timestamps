"""Unit tests for Issue #115: cancelling/revoking an approved leave request (GoBD)."""
from __future__ import annotations

import importlib.util
import re
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.antrag_typen import AntragStatus as DomainAntragStatus
from app.routers import antraege as antraege_router
from app.routers import antraege_storno as antraege_storno_router
from app.schemas.antrag import AntragStatus as SchemaAntragStatus
from app.services.auth_service import build_token_pair

TENANT = uuid4()
VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"


class RecordingDb:
    def __init__(self):
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)


def _user(rolle: str = "mitarbeiter", user_id=None):
    uid = user_id or uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        role=rolle,
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
            rolle=rolle,
            is_active=True,
            kolonne_id=None,
        ),
    )


def _client(user, db):
    limiter.reset()
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(antraege_router.router, prefix="/api/v1")
    app.include_router(antraege_storno_router.router, prefix="/api/v1")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_tenant_id] = lambda: user.tenant_id
    token = build_token_pair(
        SimpleNamespace(
            id=user.user_id,
            tenant_id=user.tenant_id,
            email=user.email,
            rolle=user.mitarbeiter.rolle,
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def _antrag(*, user_id, status="genehmigt", typ="urlaub"):
    now = datetime.now(timezone.utc)
    return Antrag(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=user_id,
        typ=typ,
        von_datum=date(2026, 8, 10),
        bis_datum=date(2026, 8, 14),
        status=status,
        grund="Sommerurlaub",
        genehmigt_von=uuid4() if status == "genehmigt" else None,
        genehmigt_am=now if status == "genehmigt" else None,
        created_at=now,
        updated_at=now,
    )


def test_storniert_status_parity_model_enum_and_migration():
    constraint = next(
        c for c in Antrag.__table__.constraints if getattr(c, "name", None) == "check_status_values"
    )
    allowed = set(re.findall(r"'([^']+)'", str(constraint.sqltext)))
    assert "storniert" in allowed
    assert {s.value for s in DomainAntragStatus} == allowed
    assert SchemaAntragStatus.STORNIERT.value == "storniert"

    mig_path = next(VERSIONS.glob("f3a4b5c6d7e8_*.py"))
    spec = importlib.util.spec_from_file_location(mig_path.stem, mig_path)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    assert mig.down_revision == "f2a3b4c5d6e7"
    assert any("'storniert'" in s and "ADD CONSTRAINT check_status_values" in s for s in mig._UPGRADE_STATEMENTS)


@pytest.mark.parametrize("actor_role", ["mitarbeiter", "admin"])
def test_stornieren_genehmigt_by_owner_or_admin_writes_gobd_audit(actor_role):
    owner_id = uuid4()
    actor = _user(actor_role, user_id=owner_id if actor_role == "mitarbeiter" else uuid4())
    orig = _antrag(user_id=owner_id, status="genehmigt")
    cancelled = _antrag(user_id=owner_id, status="storniert")
    cancelled.id = orig.id
    cancelled.genehmigt_von = orig.genehmigt_von
    cancelled.genehmigt_am = orig.genehmigt_am
    cancelled.storniert_von = actor.user_id
    cancelled.storniert_am = datetime.now(timezone.utc)
    cancelled.storno_grund = "Baustelle verschoben"

    db = RecordingDb()
    audit_mock = AsyncMock()
    with (
        patch("app.routers.antraege_storno.AntragRepo.get", new=AsyncMock(return_value=orig)),
        patch("app.routers.antraege_storno.AntragRepo.stornieren", new=AsyncMock(return_value=cancelled)),
        patch("app.routers.antraege_storno.AuditRepo", return_value=SimpleNamespace(log=audit_mock)),
        _client(actor, db) as client,
    ):
        res = client.patch(
            f"/api/v1/antraege/{orig.id}/stornieren",
            json={"grund": "Baustelle verschoben"},
        )

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "storniert"
    assert body["storno_grund"] == "Baustelle verschoben"
    assert body["genehmigt_von"] == str(orig.genehmigt_von)
    audit_mock.assert_awaited_once()
    assert audit_mock.await_args.kwargs["aktion"] == "storniere_antrag"
    db.commit.assert_awaited_once()

    history = [obj for obj in db.added if getattr(obj, "entity_type", None) == "antrag"]
    assert len(history) == 1
    assert history[0].action == "STORNO"
    assert history[0].reason == "Baustelle verschoben"
    assert history[0].before_json["status"] == "genehmigt"
    assert history[0].after_json["status"] == "storniert"


def test_stornieren_forbids_foreign_non_admin_403():
    owner_id = uuid4()
    other_emp = _user("mitarbeiter")
    orig = _antrag(user_id=owner_id, status="genehmigt")
    db = RecordingDb()
    with (
        patch("app.routers.antraege_storno.AntragRepo.get", new=AsyncMock(return_value=orig)),
        _client(other_emp, db) as client,
    ):
        res = client.patch(
            f"/api/v1/antraege/{orig.id}/stornieren",
            json={"grund": "Fremdzugriff Test"},
        )
    assert res.status_code == 403
    db.commit.assert_not_awaited()


@pytest.mark.parametrize("bad_reason", ["", "kurz", "  <b>hi</b>  "])
def test_stornieren_requires_valid_reason_422(bad_reason):
    actor = _user("admin")
    db = RecordingDb()
    with _client(actor, db) as client:
        res = client.patch(
            f"/api/v1/antraege/{uuid4()}/stornieren",
            json={"grund": bad_reason},
        )
    assert res.status_code == 422


@pytest.mark.parametrize(
    ("status_val", "typ_val", "expected_code"),
    [
        ("offen", "urlaub", 400),
        ("abgelehnt", "urlaub", 400),
        ("zurückgezogen", "urlaub", 400),
        ("storniert", "urlaub", 409),
        ("angezeigt", "krank", 409),
        ("angezeigt", "krank_ohne_lfz", 409),
    ],
)
def test_stornieren_rejects_invalid_status_or_krank(status_val, typ_val, expected_code):
    actor = _user("admin")
    orig = _antrag(user_id=actor.user_id, status=status_val, typ=typ_val)
    db = RecordingDb()
    with (
        patch("app.routers.antraege_storno.AntragRepo.get", new=AsyncMock(return_value=orig)),
        _client(actor, db) as client,
    ):
        res = client.patch(
            f"/api/v1/antraege/{orig.id}/stornieren",
            json={"grund": "Gültiger Stornogrund"},
        )
    assert res.status_code == expected_code
    db.commit.assert_not_awaited()


def test_withdraw_on_genehmigt_hints_stornieren_400():
    actor = _user("mitarbeiter")
    orig = _antrag(user_id=actor.user_id, status="genehmigt")
    db = RecordingDb()
    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=orig)),
        _client(actor, db) as client,
    ):
        res = client.patch(f"/api/v1/antraege/{orig.id}/withdraw")
    assert res.status_code == 400
    assert "/stornieren" in res.json()["detail"]
