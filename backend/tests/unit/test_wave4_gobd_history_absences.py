"""Wave 4 Track 2 Slice 2A: GoBD Complete Change History & Holiday/Absence Auto-Day Calculation."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from slowapi.errors import RateLimitExceeded

from app.core.auth import (
    get_current_tenant_id,
    get_current_user,
    require_admin,
    require_tenant_admin,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.audit_change_history import AuditChangeHistory
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.routers import abwesenheiten as abwesenheiten_router
from app.routers import antraege as antraege_router
from app.routers import planung_qualifikationen as planung_qual_router
from app.routers import saetze as saetze_router
from app.routers import zeitmodelle as zeitmodelle_router
from app.services.audit_history_helper import actor_role_for, record_change_history
from app.services.auth_service import build_token_pair
from app.services.feiertagskalender import feiertage_fuer_jahr

TENANT = uuid4()


def _konto(rolle: str = "admin", user_id=None):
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
            erfasst_eigene_zeit=(rolle in ("mitarbeiter", "kolonnenführer")),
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
    app.dependency_overrides[require_admin] = lambda: konto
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


class FakeScalarResult:
    def __init__(self, items):
        self._items = list(items)

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def first(self):
        return self._items[0] if self._items else None

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalar(self):
        return self._items[0] if self._items else None


class RecordingAsyncDb:
    """Minimal AsyncSession mock with synchronous db.add() and queued scalar/execute results."""

    def __init__(self, execute_results=None, scalar_results=None):
        self.added = []
        self.deleted = []
        self.execute_results = list(execute_results or [])
        self.scalar_results = list(scalar_results or [])
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)

    async def delete(self, obj):
        self.deleted.append(obj)

    async def execute(self, _stmt):
        if self.execute_results:
            return self.execute_results.pop(0)
        return FakeScalarResult([])

    async def scalar(self, _stmt):
        if self.scalar_results:
            return self.scalar_results.pop(0)
        return None


def _history_entries(db) -> list[AuditChangeHistory]:
    return [obj for obj in db.added if isinstance(obj, AuditChangeHistory)]


# =============================================================================
# 1. audit_history_helper serialization & record building
# =============================================================================


@pytest.mark.asyncio
async def test_audit_history_helper_serializes_types_and_changed_fields():
    db = RecordingAsyncDb()
    entity_id = uuid4()
    actor_id = uuid4()
    ref_uuid = uuid4()

    row = await record_change_history(
        db,
        tenant_id=TENANT,
        entity_type="mitarbeiter_stundensatz",
        entity_id=entity_id,
        action="UPDATE",
        actor_user_id=actor_id,
        actor_role="admin",
        valid_from_date=date(2026, 7, 1),
        reason="Tarifanpassung",
        before_dict={
            "mitarbeiter_id": ref_uuid,
            "lohnsatz_eur": Decimal("21.50"),
            "gueltig_von": date(2026, 1, 1),
            "meta": {"tags": [Decimal("1.5"), ref_uuid]},
        },
        after_dict={
            "mitarbeiter_id": ref_uuid,
            "lohnsatz_eur": Decimal("24.00"),
            "gueltig_von": date(2026, 7, 1),
            "meta": {"tags": [Decimal("1.5"), ref_uuid]},
        },
    )

    assert len(db.added) == 1
    assert row is db.added[0]
    assert row.entity_id == str(entity_id)
    assert row.valid_from_date == date(2026, 7, 1)
    assert row.before_json["mitarbeiter_id"] == str(ref_uuid)
    assert row.before_json["lohnsatz_eur"] == "21.50"
    assert row.before_json["gueltig_von"] == "2026-01-01"
    assert row.after_json["lohnsatz_eur"] == "24.00"
    assert row.changed_fields == ["gueltig_von", "lohnsatz_eur"]
    # Must be cleanly JSON-serializable for JSONB
    json.dumps(row.before_json)
    json.dumps(row.after_json)


def test_actor_role_for_handles_stub_and_mitarbeiter():
    assert actor_role_for(_konto("projektleiter")) == "projektleiter"
    assert actor_role_for(SimpleNamespace(role="authenticated", mitarbeiter=None)) == "authenticated"
    assert actor_role_for(SimpleNamespace()) == "admin"


# =============================================================================
# 2. Change history wired into all 5 routers
# =============================================================================


def test_zeitmodelle_mutations_record_audit_history():
    admin = _konto("admin")
    modell_id = uuid4()
    existing_modell = Zeitmodell(
        id=modell_id,
        tenant_id=TENANT,
        name="Alt 40h",
        typ="woche",
        konfiguration={"soll_wochenstunden": "40", "arbeitstage": ["mo", "di", "mi", "do", "fr"]},
        is_active=True,
    )
    ma_id = uuid4()
    db = RecordingAsyncDb(
        execute_results=[
            FakeScalarResult([existing_modell]),  # PUT _modell_scoped
            FakeScalarResult([existing_modell]),  # DELETE _modell_scoped
            FakeScalarResult([existing_modell]),  # POST zuweisung _modell_scoped
            FakeScalarResult([ma_id]),  # POST zuweisung employee lookup (tenant check)
        ]
    )

    with _client(zeitmodelle_router.router, admin, db) as client:
        r_create = client.post(
            "/api/v1/zeitmodelle",
            json={
                "name": "Neu 40h",
                "typ": "woche",
                "konfiguration": {"soll_wochenstunden": "40", "arbeitstage": ["mo", "di", "mi", "do", "fr"]},
            },
        )
        assert r_create.status_code == 201, r_create.text

        r_deact = client.put(
            f"/api/v1/zeitmodelle/{modell_id}",
            json={"is_active": False},
        )
        assert r_deact.status_code == 200, r_deact.text

        r_del = client.delete(f"/api/v1/zeitmodelle/{modell_id}")
        assert r_del.status_code == 204, r_del.text

        r_assign = client.post(
            f"/api/v1/zeitmodelle/{modell_id}/zuweisungen",
            json={
                "mitarbeiter_id": str(ma_id),
                "gueltig_von": "2026-08-01",
                "grund": "Tarifwechsel",
            },
        )
        assert r_assign.status_code == 201, r_assign.text

    history = _history_entries(db)
    assert [(h.entity_type, h.action) for h in history] == [
        ("zeitmodell", "CREATE"),
        ("zeitmodell", "DEACTIVATE"),
        ("zeitmodell", "DEACTIVATE"),
        ("mitarbeiter_zeitmodell", "ASSIGN"),
    ]
    assert existing_modell.is_active is False
    assert history[1].changed_fields == ["is_active"]
    assert history[3].valid_from_date == date(2026, 8, 1)
    assert history[3].reason == "Tarifwechsel"
    assert isinstance(db.added[0], Zeitmodell)
    assert any(isinstance(o, MitarbeiterZeitmodell) for o in db.added)


def test_saetze_mutations_record_audit_history():
    admin = _konto("admin")
    qid = uuid4()
    mid = uuid4()
    sid = uuid4()
    now = datetime.now(timezone.utc)
    future_from = date.today() + timedelta(days=10)

    qual_row = SimpleNamespace(
        id=qid, tenant_id=TENANT, name="Meister", beschreibung="Alt", is_active=True
    )
    qual_updated = SimpleNamespace(
        id=qid, tenant_id=TENANT, name="Meister", beschreibung="Alt", is_active=False
    )
    qual_satz = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, qualifikation_id=qid,
        lohnsatz_eur=Decimal("28.00"), kostensatz_eur=None,
        gueltig_von=future_from, gueltig_bis=None,
        erstellt_von=admin.user_id, grund="Tarif 2026", created_at=now,
    )
    ma_satz = SimpleNamespace(
        id=sid, tenant_id=TENANT, mitarbeiter_id=mid,
        lohnsatz_eur=Decimal("25.00"), kostensatz_eur=Decimal("32.00"),
        gueltig_von=future_from, gueltig_bis=None,
        erstellt_von=admin.user_id, grund="Einstellung", created_at=now,
    )
    ma_satz_closed = SimpleNamespace(
        id=sid, tenant_id=TENANT, mitarbeiter_id=mid,
        lohnsatz_eur=Decimal("25.00"), kostensatz_eur=Decimal("32.00"),
        gueltig_von=future_from, gueltig_bis=future_from + timedelta(days=30),
        erstellt_von=admin.user_id, grund="Befristung", created_at=now,
    )
    verr_satz = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, auftrag_id=None, leistung="Maurerarbeiten",
        satz_eur=Decimal("65.00"), gueltig_von=future_from, gueltig_bis=None,
        erstellt_von=admin.user_id, grund="Preisliste", created_at=now,
    )
    zus_satz = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, typ="nacht", qualifikation_id=None,
        prozent=Decimal("25.00"), fix_eur=None,
        gueltig_von=future_from, gueltig_bis=None,
        erstellt_von=admin.user_id, grund="Tarifvertrag", created_at=now,
    )

    db = RecordingAsyncDb(scalar_results=[qual_row, ma_satz])

    with (
        patch("app.routers.saetze.satz_service.qualifikation_anlegen", new=AsyncMock(return_value=qual_row)),
        patch("app.routers.saetze.satz_service.qualifikation_aktualisieren", new=AsyncMock(return_value=qual_updated)),
        patch("app.routers.saetze.satz_service.qualifikation_satz_anlegen", new=AsyncMock(return_value=qual_satz)),
        patch("app.routers.saetze.satz_service.mitarbeiter_stundensatz_anlegen", new=AsyncMock(return_value=ma_satz)),
        patch("app.routers.saetze.satz_service.verrechnungssatz_anlegen", new=AsyncMock(return_value=verr_satz)),
        patch("app.routers.saetze.satz_service.zuschlagssatz_anlegen", new=AsyncMock(return_value=zus_satz)),
        patch("app.routers.saetze.satz_service.satz_zeitraum_update", new=AsyncMock(return_value=ma_satz_closed)),
        _client(saetze_router.router, admin, db) as client,
    ):
        assert client.post("/api/v1/saetze/qualifikationen", json={"name": "Meister"}).status_code == 201
        assert client.put(f"/api/v1/saetze/qualifikationen/{qid}", json={"is_active": False}).status_code == 200
        assert client.post(
            "/api/v1/saetze/qualifikation-saetze",
            json={
                "qualifikation_id": str(qid),
                "lohnsatz_eur": "28.00",
                "gueltig_von": future_from.isoformat(),
                "grund": "Tarif 2026",
            },
        ).status_code == 201
        assert client.post(
            "/api/v1/saetze/mitarbeiter-stundensaetze",
            json={
                "mitarbeiter_id": str(mid),
                "lohnsatz_eur": "25.00",
                "kostensatz_eur": "32.00",
                "gueltig_von": future_from.isoformat(),
                "grund": "Einstellung",
            },
        ).status_code == 201
        assert client.post(
            "/api/v1/saetze/verrechnungssaetze",
            json={
                "leistung": "Maurerarbeiten",
                "satz_eur": "65.00",
                "gueltig_von": future_from.isoformat(),
                "grund": "Preisliste",
            },
        ).status_code == 201
        assert client.post(
            "/api/v1/saetze/zuschlagssaetze",
            json={
                "typ": "nacht",
                "prozent": "25.00",
                "gueltig_von": future_from.isoformat(),
                "grund": "Tarifvertrag",
            },
        ).status_code == 201
        assert client.put(
            f"/api/v1/saetze/saetze/mitarbeiter_stundensatz/{sid}",
            json={"gueltig_bis": (future_from + timedelta(days=30)).isoformat(), "grund": "Befristung"},
        ).status_code == 200

    history = _history_entries(db)
    assert [(h.entity_type, h.action) for h in history] == [
        ("qualifikation", "CREATE"),
        ("qualifikation", "DEACTIVATE"),
        ("qualifikation_satz", "CREATE"),
        ("mitarbeiter_stundensatz", "CREATE"),
        ("verrechnungssatz", "CREATE"),
        ("zuschlagssatz", "CREATE"),
        ("mitarbeiter_stundensatz", "UPDATE"),
    ]
    assert history[1].changed_fields == ["is_active"]
    assert history[3].valid_from_date == future_from
    assert history[3].reason == "Einstellung"
    assert history[6].changed_fields == ["grund", "gueltig_bis"]


def test_planung_qualifikationen_mutations_record_audit_history():
    admin = _konto("admin")
    qid = uuid4()
    created_q = SimpleNamespace(
        id=qid, code="KRAN", bezeichnung="Kranfuehrer", beschreibung=None, ist_aktiv=True
    )
    updated_q = SimpleNamespace(
        id=qid, code="KRAN", bezeichnung="Kranfuehrer", beschreibung=None, ist_aktiv=False
    )
    db = RecordingAsyncDb(scalar_results=[created_q])

    with (
        patch.object(
            planung_qual_router.PlanungStammdatenService,
            "qualifikation_anlegen",
            new=AsyncMock(return_value=created_q),
        ),
        patch.object(
            planung_qual_router.PlanungStammdatenService,
            "qualifikation_aendern",
            new=AsyncMock(return_value=updated_q),
        ),
        _client(planung_qual_router.router, admin, db) as client,
    ):
        r1 = client.post(
            "/api/v1/planung/qualifikationen",
            json={"code": "KRAN", "bezeichnung": "Kranfuehrer"},
        )
        assert r1.status_code == 201, r1.text
        r2 = client.patch(
            f"/api/v1/planung/qualifikationen/{qid}",
            json={"ist_aktiv": False},
        )
        assert r2.status_code == 200, r2.text

    history = _history_entries(db)
    assert [(h.entity_type, h.action) for h in history] == [
        ("qualifikation", "CREATE"),
        ("qualifikation", "DEACTIVATE"),
    ]
    assert history[1].changed_fields == ["ist_aktiv"]


def test_abwesenheiten_mutations_record_audit_history():
    admin = _konto("admin")
    now = datetime.now(timezone.utc)
    art_id = uuid4()
    ferien_id = uuid4()
    art_created = SimpleNamespace(
        id=art_id, tenant_id=TENANT, code="bildungsurlaub", bezeichnung="Bildungsurlaub",
        kategorie="bildung", genehmigung_noetig=True, aktiv=True,
        max_tage_jahr=5, bezahlt=True, farbe="#0284c7", hinweis="Landesrecht",
        created_at=now, updated_at=now,
    )
    art_deact = SimpleNamespace(**{**art_created.__dict__, "aktiv": False})
    ferien = SimpleNamespace(
        id=ferien_id, tenant_id=TENANT,
        von_datum=date(2026, 12, 28), bis_datum=date(2026, 12, 31),
        bezeichnung="Weihnachtsferien", jahr=2026, created_at=now,
    )
    db = RecordingAsyncDb(scalar_results=[art_created])

    with (
        patch("app.routers.abwesenheiten.eintrag_erstellen", new=AsyncMock(return_value=art_created)),
        patch("app.routers.abwesenheiten.eintrag_aktualisieren", new=AsyncMock(return_value=art_deact)),
        patch("app.routers.abwesenheiten.betriebsferien_erstellen", new=AsyncMock(return_value=ferien)),
        patch("app.routers.abwesenheiten.betriebsferien_loeschen", new=AsyncMock(return_value=ferien)),
        _client(abwesenheiten_router.router, admin, db) as client,
    ):
        assert client.post(
            "/api/v1/abwesenheiten",
            json={
                "code": "bildungsurlaub",
                "bezeichnung": "Bildungsurlaub",
                "kategorie": "bildung",
            },
        ).status_code == 201
        assert client.patch(
            "/api/v1/abwesenheiten/katalog/bildungsurlaub",
            json={"aktiv": False},
        ).status_code == 200
        assert client.post(
            "/api/v1/abwesenheiten/betriebsferien",
            json={
                "von_datum": "2026-12-28",
                "bis_datum": "2026-12-31",
                "bezeichnung": "Weihnachtsferien",
            },
        ).status_code == 201
        assert client.delete(f"/api/v1/abwesenheiten/betriebsferien/{ferien_id}").status_code == 204

    history = _history_entries(db)
    assert [(h.entity_type, h.action) for h in history] == [
        ("abwesenheitsart", "CREATE"),
        ("abwesenheitsart", "DEACTIVATE"),
        ("betriebsferien", "CREATE"),
        ("betriebsferien", "DELETE"),
    ]
    assert history[1].changed_fields == ["aktiv"]
    assert history[2].valid_from_date == date(2026, 12, 28)
    assert history[3].after_json is None


# =============================================================================
# 3. Holiday/Absence auto-day calculation, quota check & /antraege/vorschau-tage
# =============================================================================


def test_antrag_vorschau_tage_weekends_easter_halfday_and_betriebsferien():
    user = _konto("mitarbeiter")
    db = RecordingAsyncDb()
    de_by_holidays = feiertage_fuer_jahr("de-by", 2026)

    async def fake_konto_kontext(_db, _tenant_id, jahr):
        return {
            "arbeitstage_set": None,  # must default to Mo-Fr (skip weekends!)
            "feiertage": [f for f in de_by_holidays if f.datum.year == jahr],
            "betriebsferien": [(date(2026, 12, 28), date(2026, 12, 30))],
        }

    with (
        patch("app.routers.antraege.urlaubskonto_service.konto_kontext", side_effect=fake_konto_kontext),
        _client(antraege_router.router, user, db) as client,
    ):
        # Easter 2026: Thu 2026-04-02 .. Tue 2026-04-07
        # Calendar=6, Karfreitag(04-03) + Sa(04-04) + So(04-05) + Ostermontag(04-06) skipped -> 2.0 net days
        r_easter = client.get(
            "/api/v1/antraege/vorschau-tage",
            params={"von_datum": "2026-04-02", "bis_datum": "2026-04-07"},
        )
        assert r_easter.status_code == 200, r_easter.text
        body_e = r_easter.json()
        assert body_e["kalender_tage"] == 6
        assert body_e["arbeitstage_netto"] == 2.0
        assert body_e["geschaetzte_stunden"] == 16.0
        assert body_e["betriebsferien_tage"] == 0.0
        assert [f["bezeichnung"] for f in body_e["feiertage_im_zeitraum"]] == [
            "Karfreitag",
            "Ostermontag",
        ]

        # Christmas/Year-end 2026: Mon 2026-12-21 .. Thu 2026-12-31
        # 21,22,23 = 3.0; 24 = 0.5 (Heiligabend); 25,26,27 = 0; 28,29,30 = 0 (3 Betriebsferien); 31 = 0.5 (Silvester) -> 4.0 net
        r_xmas = client.get(
            "/api/v1/antraege/vorschau-tage",
            params={"von_datum": "2026-12-21", "bis_datum": "2026-12-31"},
        )
        assert r_xmas.status_code == 200, r_xmas.text
        body_x = r_xmas.json()
        assert body_x["kalender_tage"] == 11
        assert body_x["betriebsferien_tage"] == 3.0
        assert body_x["arbeitstage_netto"] == 4.0
        assert body_x["geschaetzte_stunden"] == 32.0
        assert any(f["datum"] == "2026-12-24" and f["halber_tag"] is True for f in body_x["feiertage_im_zeitraum"])

        # Invalid range -> 400
        r_bad = client.get(
            "/api/v1/antraege/vorschau-tage",
            params={"von_datum": "2026-05-10", "bis_datum": "2026-05-01"},
        )
        assert r_bad.status_code == 400


def test_antraege_create_approve_withdraw_compute_hours_and_record_history():
    user = _konto("mitarbeiter")
    now = datetime.now(timezone.utc)
    antrag_id = uuid4()
    kalender_stub = SimpleNamespace(tages_soll=Decimal("7.50"))
    # Session reads answer "nothing found": the own-overlap lookups (#217) and the EFZG check.
    db = RecordingAsyncDb()

    antrag_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=user.user_id,
        typ="urlaub",
        von_datum=date(2026, 12, 21),
        bis_datum=date(2026, 12, 24),
        dauer_stunden=None,
        grund="Weihnachten",
        status="offen",
        created_at=now,
        updated_at=now,
    )
    approved_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=user.user_id,
        typ="urlaub",
        von_datum=date(2026, 12, 21),
        bis_datum=date(2026, 12, 24),
        dauer_stunden=Decimal("26.25"),
        grund="Weihnachten",
        status="genehmigt",
        genehmigt_von=user.user_id,
        genehmigt_am=now,
        created_at=now,
        updated_at=now,
    )
    withdrawn_obj = Antrag(
        id=antrag_id,
        tenant_id=TENANT,
        user_id=user.user_id,
        typ="urlaub",
        von_datum=date(2026, 12, 21),
        bis_datum=date(2026, 12, 24),
        dauer_stunden=Decimal("26.25"),
        grund="Weihnachten",
        status="zurückgezogen",
        created_at=now,
        updated_at=now,
    )

    de_by = feiertage_fuer_jahr("de-by", 2026)
    kontext = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": de_by,
        "betriebsferien": [],
    }
    # Mock a vacation account with sufficient quota (10 days available)
    mock_konto = SimpleNamespace(jahr=2026)

    with (
        patch("app.routers.antraege.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)),
        patch("app.routers.antraege.urlaubskonto_service.konto_holen", new=AsyncMock(return_value=mock_konto)),
        patch("app.routers.antraege.urlaubskonto_service.konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 10.0})),
        patch("app.routers.antraege.AntragRepo.create", new=AsyncMock(return_value=antrag_obj)),
        patch("app.routers.antraege.AntragRepo.get", side_effect=[antrag_obj, antrag_obj]),
        patch("app.routers.antraege.AntragRepo.set_status", new=AsyncMock(return_value=approved_obj)),
        patch("app.routers.antraege.AntragRepo.withdraw", new=AsyncMock(return_value=withdrawn_obj)),
        patch("app.routers.antraege.ArbeitszeitkalenderRepo.get_kalender", new=AsyncMock(return_value=kalender_stub)),
        # Employed without limits (#116): the employment rule has its own tests
        patch("app.routers.antraege.assert_antrag_im_beschaeftigungsfenster", new=AsyncMock(return_value=None)),
        _client(antraege_router.router, user, db) as client,
    ):
        r_create = client.post(
            "/api/v1/antraege",
            json={
                "typ": "urlaub",
                "von_datum": "2026-12-21",
                "bis_datum": "2026-12-24",
                "grund": "Weihnachten",
            },
        )
        assert r_create.status_code == 201, r_create.text
        # 3.5 net working days * 7.50h/day = 26.25h
        assert r_create.json()["dauer_stunden"] == 26.25

        r_approve = client.patch(
            f"/api/v1/antraege/{antrag_id}/approve",
            json={"status": "genehmigt"},
        )
        assert r_approve.status_code == 200, r_approve.text

        r_withdraw = client.patch(f"/api/v1/antraege/{antrag_id}/withdraw")
        assert r_withdraw.status_code == 200, r_withdraw.text

    history = _history_entries(db)
    assert [(h.entity_type, h.action) for h in history] == [
        ("antrag", "CREATE"),
        ("antrag", "APPROVE"),
        ("antrag", "WITHDRAW"),
    ]
    assert history[0].after_json["dauer_stunden"] == "26.25"
    assert history[1].before_json["status"] == "offen"
    assert history[1].after_json["status"] == "genehmigt"
    assert "status" in history[1].changed_fields
    assert history[2].after_json["status"] == "zurückgezogen"


def test_create_antrag_rejects_when_urlaub_quota_exceeded():
    user = _konto("mitarbeiter")
    db = RecordingAsyncDb()
    konto_stub = SimpleNamespace(jahr=2026, user_id=user.user_id)
    kontext = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": [],
        "betriebsferien": [],
    }

    with (
        patch("app.routers.antraege.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)),
        patch("app.routers.antraege.urlaubskonto_service.konto_holen", new=AsyncMock(return_value=konto_stub)),
        patch("app.routers.antraege.urlaubskonto_service.konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 2.0})),
        patch("app.routers.antraege.ArbeitszeitkalenderRepo.get_kalender", new=AsyncMock(return_value=None)),
        # Employed without limits (#116): the quota alone refuses this request.
        patch("app.routers.antraege.assert_antrag_im_beschaeftigungsfenster", new=AsyncMock(return_value=None)),
        _client(antraege_router.router, user, db) as client,
    ):
        # Mon 2026-06-01 .. Fri 2026-06-05 = 5 working days > 2.0 remaining
        r_over = client.post(
            "/api/v1/antraege",
            json={
                "typ": "urlaub",
                "von_datum": "2026-06-01",
                "bis_datum": "2026-06-05",
                "grund": "Sommerurlaub",
            },
        )
        assert r_over.status_code == 400
        assert "Resturlaub" in r_over.json()["detail"]
