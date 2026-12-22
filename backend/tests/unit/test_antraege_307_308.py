"""Regression tests for #307 (concurrent approve 409) and #308 (vorschau-tage span & date.max)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from slowapi.errors import RateLimitExceeded
from sqlalchemy.dialects import postgresql

from app.core.auth import get_current_tenant_id, get_current_user, require_admin
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.schemas import MAX_ABWESENHEIT_TAGE, AntragCreateRequest
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.repositories.antrag_repo import AntragRepo
from app.routers import antraege as antraege_router
from app.services.antrag_service import AntragGegenvorschlagRequest
from app.services.feiertagskalender import arbeitstage_fuer_zeitraum
from app.services.urlaubskonto_engine import arbeitstage_im_zeitraum

TENANT = uuid4()
USER_ID = uuid4()
ADMIN_ID = uuid4()


def _make_user(uid, rolle: str):
    emp = SimpleNamespace(
        id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        name=f"User {rolle}",
        rolle=rolle,
        abteilung="Montage",
        kolonne_id=None,
        is_active=True,
        erfasst_eigene_zeit=True,
        full_name=f"User {rolle}",
    )
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=emp.email,
        role="authenticated",
        mitarbeiter=emp,
    )


class _DummyResult:
    def __init__(self, rows=None, scalar=None):
        self._rows = list(rows or [])
        self._scalar = scalar

    def scalars(self):
        rows = self._rows

        class _View:
            def all(self):
                return rows

        return _View()

    def all(self):
        return list(self._rows)

    def scalar_one_or_none(self):
        return self._scalar


class _RecordingDb:
    def __init__(self, results=None):
        self.results = list(results or [])
        self.statements = []
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    async def execute(self, stmt):
        self.statements.append(stmt)
        return self.results.pop(0) if self.results else _DummyResult()

    def add(self, obj):
        self.added.append(obj)


def _client(user, db):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.include_router(antraege_router.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    app.dependency_overrides[require_admin] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


# =============================================================================
# #307: Concurrent approve / withdraw protection
# =============================================================================


def test_307_approve_conflict_when_conditional_update_matches_no_row():
    admin = _make_user(ADMIN_ID, "admin")
    now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
    antrag = Antrag(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_ID,
        typ="gleitzeit",
        von_datum=date(2026, 8, 10),
        bis_datum=date(2026, 8, 11),
        status="offen",
        grund="Test",
        created_at=now,
        updated_at=now,
    )
    db = _RecordingDb()
    audit_log_mock = AsyncMock()
    history_mock = AsyncMock()

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag)),
        patch("app.routers.antraege.assert_genehmigung_ohne_doppelung", new=AsyncMock()),
        # Employed without limits (#116): this test is about the conditional update.
        patch("app.routers.antraege.assert_antrag_im_beschaeftigungsfenster", new=AsyncMock()),
        patch("app.routers.antraege.AntragRepo.set_status", new=AsyncMock(return_value=None)) as set_mock,
        patch("app.routers.antraege.AuditRepo", return_value=SimpleNamespace(log=audit_log_mock)),
        patch("app.routers.antraege.record_change_history", history_mock),
        _client(admin, db) as client,
    ):
        resp = client.patch(
            f"/api/v1/antraege/{antrag.id}/approve",
            json={"status": "genehmigt"},
        )

    assert resp.status_code == 409, resp.text
    assert "bereits bearbeitet" in resp.json()["detail"].lower()
    assert set_mock.await_args.kwargs["expected_status"] == "offen"
    audit_log_mock.assert_not_awaited()
    history_mock.assert_not_awaited()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited()


def test_307_approve_sequential_already_processed_returns_409():
    admin = _make_user(ADMIN_ID, "admin")
    now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
    antrag = Antrag(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_ID,
        typ="urlaub",
        von_datum=date(2026, 8, 10),
        bis_datum=date(2026, 8, 11),
        status="genehmigt",
        grund="Test",
        created_at=now,
        updated_at=now,
    )
    db = _RecordingDb()

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag)),
        _client(admin, db) as client,
    ):
        resp = client.patch(
            f"/api/v1/antraege/{antrag.id}/approve",
            json={"status": "genehmigt"},
        )

    assert resp.status_code == 409
    assert "bereits bearbeitet" in resp.json()["detail"].lower()


def test_307_withdraw_conflict_when_conditional_update_matches_no_row():
    user = _make_user(USER_ID, "mitarbeiter")
    now = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc)
    antrag = Antrag(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_ID,
        typ="urlaub",
        von_datum=date(2026, 8, 10),
        bis_datum=date(2026, 8, 11),
        status="offen",
        grund="Test",
        created_at=now,
        updated_at=now,
    )
    db = _RecordingDb()
    audit_log_mock = AsyncMock()

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag)),
        patch("app.routers.antraege.AntragRepo.withdraw", new=AsyncMock(return_value=None)) as wd_mock,
        patch("app.routers.antraege.AuditRepo", return_value=SimpleNamespace(log=audit_log_mock)),
        _client(user, db) as client,
    ):
        resp = client.patch(f"/api/v1/antraege/{antrag.id}/withdraw")

    assert resp.status_code == 409
    assert wd_mock.await_args.kwargs["expected_status"] == "offen"
    audit_log_mock.assert_not_awaited()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited()


async def test_307_repo_set_status_compiles_atomic_where_status_and_returning():
    db = _RecordingDb([_DummyResult(scalar=None)])
    repo = AntragRepo(db)

    res = await repo.set_status(
        tenant_id=TENANT,
        antrag_id=uuid4(),
        status="genehmigt",
        genehmigt_von=ADMIN_ID,
        genehmigt_am=datetime.now(timezone.utc),
        expected_status="offen",
    )

    assert res is None
    assert len(db.statements) == 1
    sql = str(db.statements[0].compile(dialect=postgresql.dialect())).lower()
    assert sql.startswith("update antrag set")
    assert "antrag.status =" in sql
    assert "returning antrag.id" in sql


# =============================================================================
# #308: vorschau-tage max span (422) & date.max overflow protection
# =============================================================================


def test_308_vorschau_tage_rejects_excessive_spans_with_422():
    user = _make_user(USER_ID, "mitarbeiter")
    db = _RecordingDb()

    with (
        patch("app.routers.antraege.berechne_abwesenheit", new=AsyncMock()) as calc_mock,
        _client(user, db) as client,
    ):
        for von, bis in (
            ("2026-01-01", "2027-01-02"),  # 367 Tage -> > 366
            ("2026-01-01", "2028-01-01"),  # 2 Jahre
            ("2026-01-01", "2500-12-31"),  # 475 Jahre
            ("2026-01-01", "9999-12-31"),  # 7974 Jahre
        ):
            t0 = time.perf_counter()
            resp = client.get(
                "/api/v1/antraege/vorschau-tage",
                params={"von_datum": von, "bis_datum": bis},
            )
            elapsed = time.perf_counter() - t0
            assert resp.status_code == 422, f"{von}..{bis}: {resp.status_code} {resp.text}"
            assert str(MAX_ABWESENHEIT_TAGE) in resp.json()["detail"]
            assert elapsed < 0.25

        calc_mock.assert_not_awaited()


def test_308_vorschau_tage_handles_max_span_fast_and_year_9999_without_500():
    user = _make_user(USER_ID, "mitarbeiter")
    zm = Zeitmodell(
        id=uuid4(),
        tenant_id=TENANT,
        name="5-Tage 40h",
        typ="woche",
        konfiguration={"soll_wochenstunden": 40.0, "arbeitstage": ["mo", "di", "mi", "do", "fr"]},
        is_active=True,
    )
    mz = MitarbeiterZeitmodell(
        id=uuid4(),
        tenant_id=TENANT,
        mitarbeiter_id=USER_ID,
        zeitmodell_id=zm.id,
        gueltig_von=date(2020, 1, 1),
        gueltig_bis=None,
    )
    kontext = {"arbeitstage_set": frozenset({0, 1, 2, 3, 4}), "feiertage": [], "betriebsferien": []}

    # 366 Tage (Schaltjahr 2024) inkl. Zeitmodell-Tagesschleife muss < 500ms bleiben
    with (
        patch("app.routers.antraege.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)),
        _client(user, _RecordingDb([_DummyResult(rows=[(mz, zm)])])) as client,
    ):
        t0 = time.perf_counter()
        r_leap = client.get(
            "/api/v1/antraege/vorschau-tage",
            params={"von_datum": "2024-01-01", "bis_datum": "2024-12-31"},
        )
        elapsed = time.perf_counter() - t0
        assert r_leap.status_code == 200, r_leap.text
        assert r_leap.json()["kalender_tage"] == 366
        assert elapsed < 0.5, f"Schaltjahr-Vorschau dauerte {elapsed:.3f}s"

    # 9999-12-30 .. 9999-12-31 darf keinen OverflowError / 500 ausloesen
    with (
        patch("app.routers.antraege.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)),
        _client(user, _RecordingDb([_DummyResult(rows=[(mz, zm)])])) as client,
    ):
        r_max = client.get(
            "/api/v1/antraege/vorschau-tage",
            params={"von_datum": "9999-12-30", "bis_datum": "9999-12-31"},
        )
        assert r_max.status_code == 200, r_max.text
        assert r_max.json()["kalender_tage"] == 2


def test_308_date_engines_handle_date_max_without_overflow():
    arbeitstage = frozenset({0, 1, 2, 3, 4})
    d_von = date(9999, 12, 30)  # Thu
    d_bis = date(9999, 12, 31)  # Fri

    assert arbeitstage_fuer_zeitraum(d_von, d_bis, arbeitstage, [], []) == Decimal("2")
    assert arbeitstage_im_zeitraum(
        d_von,
        d_bis,
        {
            "arbeitstage_set": arbeitstage,
            "feiertage": [],
            "betriebsferien": [],
            "zeitmodell_slices": [(date(2020, 1, 1), None, arbeitstage)],
        },
    ) == Decimal("2")


def test_308_create_and_counter_proposal_schemas_bound_span():
    try:
        AntragCreateRequest(
            typ="urlaub",
            von_datum=date(2026, 1, 1),
            bis_datum=date(2028, 1, 1),
        )
        raise AssertionError("Expected ValidationError for > 366 day create span")
    except ValidationError:
        pass

    try:
        AntragGegenvorschlagRequest(
            von_datum=date(2026, 1, 1),
            bis_datum=date(2028, 1, 1),
            grund="Zu lange Spanne testen",
        )
        raise AssertionError("Expected ValidationError for > 366 day counter-proposal span")
    except ValidationError:
        pass
