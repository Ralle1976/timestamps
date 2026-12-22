"""Unit tests for Antrag approval context (Issue #127: Resturlaub, Austritt, Kollisionen, RBAC)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user, require_admin
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.antrag import Antrag
from app.routers import antraege as antraege_router
from app.services.auth_service import build_token_pair

TENANT = uuid4()


class FakeResult:
    def __init__(self, items):
        self._items = list(items)

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None


class QueuedAsyncDb:
    def __init__(self, execute_results=None):
        self.execute_results = list(execute_results or [])
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    async def execute(self, _stmt):
        if self.execute_results:
            return self.execute_results.pop(0)
        return FakeResult([])


def _user(rolle: str = "admin", user_id=None, kolonne_id=None):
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
            kolonne_id=kolonne_id,
        ),
    )


def _client(konto, db):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(antraege_router.router, prefix="/api/v1")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: konto
    app.dependency_overrides[get_current_tenant_id] = lambda: konto.tenant_id
    app.dependency_overrides[require_admin] = lambda: konto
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


def test_get_antrag_kontext_reports_exited_employee_resturlaub_and_collisions():
    admin = _user("admin")
    emp_id = uuid4()
    antrag_id = uuid4()
    now = datetime.now(timezone.utc)
    antrag_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=emp_id,
        typ="urlaub",
        von_datum=date(2026, 7, 6),
        bis_datum=date(2026, 7, 10),
        status="offen",
        grund="Sommerurlaub",
        created_at=now,
        updated_at=now,
    )
    ma_stub = SimpleNamespace(
        id=emp_id,
        name="Max Ausgeschieden",
        is_active=False,
        eintrittsdatum=date(2020, 1, 1),
        austrittsdatum=date(2026, 6, 30),
    )
    konto_stub = SimpleNamespace(jahr=2026, user_id=emp_id)
    db = QueuedAsyncDb(execute_results=[FakeResult([ma_stub])])
    kontext_cal = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": [],
        "betriebsferien": [],
    }
    kollisionen = [
        {
            "user_id": str(uuid4()),
            "name": "Erika Vertretung",
            "typ": "urlaub",
            "von_datum": date(2026, 7, 8),
            "bis_datum": date(2026, 7, 12),
            "ist_vertreter": True,
        }
    ]

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag_obj)),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.konto_kontext",
            new=AsyncMock(return_value=kontext_cal),
        ),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.konto_holen",
            new=AsyncMock(return_value=konto_stub),
        ),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.konto_stand",
            new=AsyncMock(
                return_value={
                    "jahresanspruch_tage": 15.0,
                    "verbraucht_tage": 12.0,
                    "verbleibend_tage": 3.0,
                }
            ),
        ),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.kollisionen_pruefen",
            new=AsyncMock(return_value=kollisionen),
        ),
        patch(
            "app.services.antrag_kontext_service.ArbeitszeitkalenderRepo.get_kalender",
            new=AsyncMock(return_value=SimpleNamespace(tages_soll=Decimal("8.00"))),
        ),
        _client(admin, db) as client,
    ):
        res = client.get(f"/api/v1/antraege/{antrag_id}/kontext")
        assert res.status_code == 200, res.text
        data = res.json()

    assert data["mitarbeiter_name"] == "Max Ausgeschieden"
    assert data["mitarbeiter_aktiv"] is False
    assert data["austrittsdatum"] == "2026-06-30"
    assert data["ausgeschieden"] is True
    assert data["beschaeftigungsstatus"] == "ausgeschieden"
    assert data["antrag_nach_austritt"] is True
    assert data["urlaubskonto_vorhanden"] is True
    assert data["resturlaub_tage"] == 3.0
    assert data["beantragte_arbeitstage"] == 5.0
    assert data["resturlaub_nach_genehmigung"] == -2.0
    assert data["resturlaub_ueberschritten"] is True
    assert len(data["kollisionen"]) == 1
    assert data["kollisionen"][0]["ist_vertreter"] is True
    assert any("30.06.2026" in w for w in data["warnungen"])
    assert any("Resturlaub" in w for w in data["warnungen"])
    assert any("Vertreter" in w for w in data["warnungen"])


def test_kontext_umgekehrt_wird_warnung():
    """#120: Altdaten mit Bis vor Von bekommen im Pruef-Kontext einen Hinweis statt Fehler 500."""
    admin = _user("admin")
    emp_id = uuid4()
    antrag_id = uuid4()
    now = datetime.now(timezone.utc)
    antrag_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=emp_id,
        typ="urlaub",
        von_datum=date(2026, 12, 22),
        bis_datum=date(2026, 12, 14),
        status="offen",
        grund="Altdaten",
        created_at=now,
        updated_at=now,
    )
    ma_stub = SimpleNamespace(
        id=emp_id,
        name="Max Altdaten",
        is_active=True,
        eintrittsdatum=None,
        austrittsdatum=None,
    )
    db = QueuedAsyncDb(execute_results=[FakeResult([ma_stub])])

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag_obj)),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.konto_kontext",
            new=AsyncMock(return_value={
                "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
                "feiertage": [],
                "betriebsferien": [],
            }),
        ),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.konto_holen",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.services.antrag_kontext_service.urlaubskonto_service.kollisionen_pruefen",
            new=AsyncMock(side_effect=ValueError("bis liegt vor von")),
        ),
        _client(admin, db) as client,
    ):
        res = client.get(f"/api/v1/antraege/{antrag_id}/kontext")

    assert res.status_code == 200, res.text
    data = res.json()
    assert data["kollisionen"] == []
    assert any("umgekehrt" in w for w in data["warnungen"])
    assert not any("Team-Kollision" in w or "Vertreter" in w for w in data["warnungen"])


def test_get_antrag_kontext_forbids_other_employee_and_foreign_kolonne():
    other_emp = _user("mitarbeiter")
    kol_lead = _user("kolonnenführer", kolonne_id=uuid4())
    foreign_emp_id = uuid4()
    antrag_id = uuid4()
    now = datetime.now(timezone.utc)
    antrag_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=foreign_emp_id,
        typ="urlaub",
        von_datum=date(2026, 8, 3),
        bis_datum=date(2026, 8, 4),
        status="offen",
        created_at=now,
        updated_at=now,
    )

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag_obj)),
        _client(other_emp, QueuedAsyncDb()) as client,
    ):
        assert client.get(f"/api/v1/antraege/{antrag_id}/kontext").status_code == 403

    with (
        patch("app.routers.antraege.AntragRepo.get", new=AsyncMock(return_value=antrag_obj)),
        _client(kol_lead, QueuedAsyncDb(execute_results=[FakeResult([uuid4()])])) as client,
    ):
        assert client.get(f"/api/v1/antraege/{antrag_id}/kontext").status_code == 403


def test_list_antraege_alle_includes_mitarbeiter_aktiv_and_austrittsdatum():
    admin = _user("admin")
    emp_id = uuid4()
    antrag_id = uuid4()
    now = datetime.now(timezone.utc)
    antrag_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=emp_id,
        typ="urlaub",
        von_datum=date(2026, 7, 6),
        bis_datum=date(2026, 7, 7),
        status="offen",
        created_at=now,
        updated_at=now,
    )
    db = QueuedAsyncDb(execute_results=[FakeResult([(emp_id, "Max Mustermann", False, date(2026, 6, 30))])])

    with (
        patch("app.routers.antraege.AntragRepo.list_for_tenant", new=AsyncMock(return_value=[antrag_obj])),
        _client(admin, db) as client,
    ):
        res = client.get("/api/v1/antraege", params={"alle": "true", "status_filter": "offen"})
        assert res.status_code == 200, res.text
        items = res.json()

    assert len(items) == 1
    assert items[0]["mitarbeiter_name"] == "Max Mustermann"
    assert items[0]["mitarbeiter_aktiv"] is False
    assert items[0]["mitarbeiter_austrittsdatum"] == "2026-06-30"
