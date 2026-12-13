"""Wave 4 Slice 2B Unit Tests:
- Department/Role RBAC (abteilung_rbac)
- Arbeitsplaene GET/PUT/POST sync endpoints
- Bidirectional /integrations/*/export endpoints (no credential leaks, scoped)
- 10-stage calc_engine bridge parity & SFN/absence tests
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest
from slowapi.errors import RateLimitExceeded

from app.core.abteilung_rbac import (
    assert_department_access,
    resolve_department_scope,
)
from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.domain.calc_engine.models import BlockingCode, ComplianceStatus
from app.models.audit_change_history import AuditChangeHistory
from app.models.audit_log import AuditLog
from app.models.planung_eintrag import PlanEintrag
from app.models.ressource import Ressource
from app.routers import arbeitsplaene as arbeitsplaene_router
from app.routers import integrations as integrations_router
from app.services.auth_service import build_token_pair
from app.services.ist_abgleich_bridge import berechne_tag_10_stufen
from app.services.ist_abgleich_tag import berechne_tag
from app.utils.rundung import RundungsTyp

BERLIN = ZoneInfo("Europe/Berlin")
TENANT = uuid4()


def _utc(y: int, m: int, d: int, hh: int, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=BERLIN).astimezone(timezone.utc)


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


class FakeQueueDb:
    def __init__(self, responses):
        self._queue = list(responses)
        self.added = []
        self.flush = AsyncMock()
        self.commit = AsyncMock()
        self.rollback = AsyncMock()

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def execute(self, _stmt):
        assert self._queue, "Unerwarteter SQL-Aufruf in FakeQueueDb"
        return self._queue.pop(0)


def _konto(
    rolle: str,
    *,
    user_id=None,
    abteilung=None,
    kolonne_id=None,
    tenant_id=TENANT,
):
    uid = user_id or uuid4()
    emp = SimpleNamespace(
        id=uid,
        tenant_id=tenant_id,
        email=f"{rolle}@demo.local",
        name=f"User {rolle}",
        vorname="Test",
        nachname=rolle.capitalize(),
        personalnummer="1001",
        rolle=rolle,
        abteilung=abteilung,
        kolonne_id=kolonne_id,
        qualifikation_id=None,
        employment_type="FULL_TIME",
        ist_festgehalt=False,
        erfasst_eigene_zeit=(rolle in ("mitarbeiter", "kolonnenführer")),
        is_active=True,
        preferred_locale="de",
        password_hash="$2b$12$secret_hash_should_never_leak",
        mfa_secret="TOTPSECRETNEVERLEAK",
        sv_nummer="12345678A123",
        steuer_id="98765432100",
        ausweis_nummer="PASS12345",
        token_version=0,
        full_name=f"Test {rolle}",
    )
    payload = TokenPayload(
        {
            "sub": str(uid),
            "tenant_id": str(tenant_id),
            "email": emp.email,
            "role": "authenticated",
            "exp": int(datetime.now(timezone.utc).timestamp()) + 3600,
        }
    )
    payload.user_id = uid
    payload.tenant_id = tenant_id
    payload.mitarbeiter = emp
    return payload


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


# =============================================================================
# 1. DEPARTMENT / ROLE RBAC TESTS
# =============================================================================


@pytest.mark.asyncio
async def test_rbac_tenant_wide_and_readonly_write_block():
    admin = _konto("admin")
    lohn = _konto("sachbearbeiter_lohn")
    pruefer = _konto("pruefer_readonly")

    s_admin = await resolve_department_scope(None, admin)
    s_lohn = await resolve_department_scope(None, lohn)
    s_pruefer = await resolve_department_scope(None, pruefer)

    assert s_admin.is_tenant_wide is True
    assert s_lohn.is_tenant_wide is True
    assert s_pruefer.is_tenant_wide is True

    other_user = uuid4()
    other_kol = uuid4()
    assert_department_access(s_admin, "Elektro", other_kol, other_user, for_write=True)
    assert_department_access(s_lohn, "Montage", other_kol, other_user, for_write=False)
    assert_department_access(s_pruefer, "Montage", other_kol, other_user, for_write=False)

    with pytest.raises(HTTPException) as exc:
        assert_department_access(s_pruefer, "Montage", other_kol, other_user, for_write=True)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_rbac_scoped_roles_and_mitarbeiter_isolation():
    kol_a = uuid4()
    kol_b = uuid4()
    kol_extra = uuid4()

    disp = _konto("disponent", abteilung="Montage", kolonne_id=kol_a)
    db = FakeQueueDb([FakeScalarResult([kol_extra])])
    s_disp = await resolve_department_scope(db, disp)

    assert s_disp.is_tenant_wide is False
    assert s_disp.is_self_only is False
    assert s_disp.kolonne_ids == frozenset({kol_a, kol_extra})

    # Positive: same department (case-insensitive) or crew membership or self
    assert_department_access(s_disp, " montagE ", None, uuid4(), for_write=True)
    assert_department_access(s_disp, "Elektro", kol_extra, uuid4(), for_write=True)
    assert_department_access(s_disp, "Fremd", kol_b, disp.user_id, for_write=True)

    # Negative: foreign department AND foreign crew
    with pytest.raises(HTTPException) as exc_cross:
        assert_department_access(s_disp, "Elektro", kol_b, uuid4(), for_write=True)
    assert exc_cross.value.status_code == 403

    # Fail-closed when disponent has neither abteilung nor kolonne_id
    unassigned_disp = _konto("disponent", abteilung=None, kolonne_id=None)
    s_unassigned = await resolve_department_scope(FakeQueueDb([FakeScalarResult([])]), unassigned_disp)
    assert_department_access(s_unassigned, None, None, unassigned_disp.user_id, for_write=False)
    with pytest.raises(HTTPException) as exc_unassigned:
        assert_department_access(s_unassigned, "Montage", None, uuid4(), for_write=True)
    assert exc_unassigned.value.status_code == 403

    # Mitarbeiter: strictly own user_id read-only
    ma = _konto("mitarbeiter", abteilung="Montage", kolonne_id=kol_a)
    s_ma = await resolve_department_scope(None, ma)
    assert s_ma.is_self_only is True
    assert_department_access(s_ma, "Montage", kol_a, ma.user_id, for_write=False)
    with pytest.raises(HTTPException) as exc_ma_other:
        assert_department_access(s_ma, "Montage", kol_a, uuid4(), for_write=False)
    assert exc_ma_other.value.status_code == 403
    with pytest.raises(HTTPException) as exc_ma_write:
        assert_department_access(s_ma, "Montage", kol_a, ma.user_id, for_write=True)
    assert exc_ma_write.value.status_code == 403


# =============================================================================
# 2. ARBEITSPLAENE ROUTER TESTS
# =============================================================================


def test_get_mitarbeiter_arbeitsplan_rbac_and_data():
    kol_a = uuid4()
    target_id = uuid4()
    target_emp = _konto("mitarbeiter", user_id=target_id, abteilung="Montage", kolonne_id=kol_a).mitarbeiter
    res_obj = Ressource(id=uuid4(), tenant_id=TENANT, typ="mitarbeiter", mitarbeiter_id=target_id)
    auftrag_obj = SimpleNamespace(id=uuid4(), name="Baustelle Nord")
    slot = PlanEintrag(
        id=uuid4(),
        tenant_id=TENANT,
        titel="Rohbau Nord",
        start=_utc(2026, 3, 16, 7, 0),
        ende=_utc(2026, 3, 16, 15, 30),
        status="freigegeben",
        auftrag_id=auftrag_obj.id,
        kolonne_id=kol_a,
    )
    slot.auftrag = auftrag_obj
    schicht_def_id = uuid4()
    schicht_def = SimpleNamespace(
        id=schicht_def_id,
        code="F",
        start_zeit=time(6, 0),
        ende_zeit=time(14, 0),
        kurzpausen_unbezahlt_min=30,
    )
    zuordnung = SimpleNamespace(datum=date(2026, 3, 16), schicht_definition_id=schicht_def_id)
    urlaub = SimpleNamespace(
        id=uuid4(),
        typ="urlaub",
        von_datum=date(2026, 3, 17),
        bis_datum=date(2026, 3, 17),
        dauer_stunden=Decimal("8.00"),
        status="genehmigt",
    )
    kalender = SimpleNamespace(
        arbeitstage_liste=["mo", "di", "mi", "do", "fr"],
        tages_soll=Decimal("8.00"),
    )

    # Employee reads own workplan -> 200
    db_own = FakeQueueDb(
        [
            FakeScalarResult([target_emp]),   # _load_mitarbeiter_or_404
            FakeScalarResult([kol_a]),        # load_user_kolonne_ids (target)
            FakeScalarResult([res_obj]),      # list_for_mitarbeiter
            FakeScalarResult([slot]),         # list_in_fenster
            FakeScalarResult([zuordnung]),    # list_zuordnungen_fuer_user
            FakeScalarResult([schicht_def]),  # list_definitionen
            FakeScalarResult([]),             # MitarbeiterZeitmodell
            FakeScalarResult([kalender]),     # Arbeitszeitkalender
            FakeScalarResult([]),             # Feiertag
            FakeScalarResult([urlaub]),       # _load_approved_absences
        ]
    )
    own_konto = _konto("mitarbeiter", user_id=target_id, abteilung="Montage", kolonne_id=kol_a)
    with _client(arbeitsplaene_router.router, own_konto, db_own) as client:
        r = client.get(
            f"/api/v1/arbeitsplaene/mitarbeiter/{target_id}?von_datum=2026-03-16&bis_datum=2026-03-17"
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["mitarbeiter_id"] == str(target_id)
        assert body["gesamt_geplant_stunden"] == "8.50"
        assert body["gesamt_soll_stunden"] == "15.50"  # 7.50 (Schicht F) + 8.00 (Kalender)
        assert body["tage"][0]["schicht_code"] == "F"
        assert body["tage"][1]["abwesenheit_typ"] == "urlaub"
        assert len(body["plan_eintraege"]) == 1

    # Different mitarbeiter -> 403
    other_ma = _konto("mitarbeiter", abteilung="Montage", kolonne_id=kol_a)
    db_403 = FakeQueueDb([FakeScalarResult([target_emp]), FakeScalarResult([kol_a])])
    with _client(arbeitsplaene_router.router, other_ma, db_403) as client:
        r_403 = client.get(
            f"/api/v1/arbeitsplaene/mitarbeiter/{target_id}?von_datum=2026-03-16&bis_datum=2026-03-17"
        )
        assert r_403.status_code == 403

    # Foreign-department disponent -> 403
    foreign_disp = _konto("disponent", abteilung="Elektro", kolonne_id=uuid4())
    db_disp_403 = FakeQueueDb(
        [
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
            FakeScalarResult([]),  # resolve_department_scope KolonneMitglied
        ]
    )
    with _client(arbeitsplaene_router.router, foreign_disp, db_disp_403) as client:
        r_d403 = client.get(
            f"/api/v1/arbeitsplaene/mitarbeiter/{target_id}?von_datum=2026-03-16&bis_datum=2026-03-17"
        )
        assert r_d403.status_code == 403

    # Non-existent employee -> 404
    admin = _konto("admin")
    with _client(arbeitsplaene_router.router, admin, FakeQueueDb([FakeScalarResult([])])) as client:
        r_404 = client.get(
            f"/api/v1/arbeitsplaene/mitarbeiter/{uuid4()}?von_datum=2026-03-16&bis_datum=2026-03-17"
        )
        assert r_404.status_code == 404


def test_get_auftrag_arbeitsplan_and_scope():
    kol_a = uuid4()
    kol_b = uuid4()
    auftrag_id = uuid4()
    emp_id = uuid4()

    auftrag = SimpleNamespace(
        id=auftrag_id,
        tenant_id=TENANT,
        name="Brückenbau Ost",
        nummer="ORD-42",
        status="aktiv",
        kolonne_id=kol_a,
        start_datum=date(2026, 3, 1),
        ende_datum=date(2026, 3, 31),
    )
    emp = SimpleNamespace(id=emp_id, full_name="Max Bau", abteilung="Tiefbau", kolonne_id=kol_a)
    res_emp = SimpleNamespace(id=uuid4(), mitarbeiter_id=emp_id, anzeigename="Max Bau", mitarbeiter=emp)
    slot = PlanEintrag(
        id=uuid4(),
        tenant_id=TENANT,
        titel="Schicht 1",
        start=_utc(2026, 3, 16, 7, 0),
        ende=_utc(2026, 3, 16, 15, 0),
        status="freigegeben",
        auftrag_id=auftrag_id,
        kolonne_id=kol_a,
    )
    slot.auftrag = auftrag
    slot.ressourcen = [res_emp]

    # Kolonnenführer of kol_a -> 200
    kf_a = _konto("kolonnenführer", abteilung="Tiefbau", kolonne_id=kol_a)
    db_ok = FakeQueueDb(
        [
            FakeScalarResult([auftrag]),
            FakeScalarResult([slot]),
            FakeScalarResult([kol_a]),  # resolve_department_scope
        ]
    )
    with _client(arbeitsplaene_router.router, kf_a, db_ok) as client:
        r = client.get(f"/api/v1/arbeitsplaene/auftraege/{auftrag_id}?von_datum=2026-03-16&bis_datum=2026-03-16")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["auftrag_id"] == str(auftrag_id)
        assert data["gesamt_geplant_stunden"] == "8.00"
        assert data["zugewiesene_mitarbeiter"][0]["mitarbeiter_id"] == str(emp_id)

    # Foreign kolonnenführer -> 403
    kf_b = _konto("kolonnenführer", abteilung="Elektro", kolonne_id=kol_b)
    db_no = FakeQueueDb(
        [
            FakeScalarResult([auftrag]),
            FakeScalarResult([slot]),
            FakeScalarResult([]),
        ]
    )
    with _client(arbeitsplaene_router.router, kf_b, db_no) as client:
        r_no = client.get(f"/api/v1/arbeitsplaene/auftraege/{auftrag_id}?von_datum=2026-03-16&bis_datum=2026-03-16")
        assert r_no.status_code == 403

    # Regular mitarbeiter -> 403 via require_planer_oder_backoffice
    ma = _konto("mitarbeiter")
    with _client(arbeitsplaene_router.router, ma, FakeQueueDb([])) as client:
        assert (
            client.get(
                f"/api/v1/arbeitsplaene/auftraege/{auftrag_id}?von_datum=2026-03-16&bis_datum=2026-03-16"
            ).status_code
            == 403
        )


def test_put_mitarbeiter_arbeitsplan_conflict_and_audit():
    target_id = uuid4()
    kol_a = uuid4()
    target_emp = _konto("mitarbeiter", user_id=target_id, abteilung="Montage", kolonne_id=kol_a).mitarbeiter
    res_obj = Ressource(id=uuid4(), tenant_id=TENANT, typ="mitarbeiter", mitarbeiter_id=target_id)
    disp = _konto("disponent", abteilung="Montage", kolonne_id=kol_a)

    existing_slot = PlanEintrag(
        id=uuid4(),
        tenant_id=TENANT,
        titel="Bestehend",
        start=_utc(2026, 3, 16, 8, 0),
        ende=_utc(2026, 3, 16, 12, 0),
        status="freigegeben",
    )

    # Overlap conflict without force and status=freigegeben -> 409
    db_conflict = FakeQueueDb(
        [
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
            FakeScalarResult([]),  # resolve_department_scope
            FakeScalarResult([res_obj]),
            FakeScalarResult([existing_slot]),
            FakeScalarResult([]),  # absences
        ]
    )
    payload = {
        "eintraege": [
            {
                "titel": "Kollision",
                "start": _utc(2026, 3, 16, 10, 0).isoformat(),
                "ende": _utc(2026, 3, 16, 14, 0).isoformat(),
                "status": "freigegeben",
            }
        ],
        "grund": "Testplan",
        "force": False,
    }
    with _client(arbeitsplaene_router.router, disp, db_conflict) as client:
        r_409 = client.put(f"/api/v1/arbeitsplaene/mitarbeiter/{target_id}", json=payload)
        assert r_409.status_code == 409

    # With force=True -> 200 + AuditChangeHistory + AuditLog + commit
    payload["force"] = True
    db_ok = FakeQueueDb(
        [
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
            FakeScalarResult([]),
            FakeScalarResult([res_obj]),
            FakeScalarResult([existing_slot]),
            FakeScalarResult([]),
        ]
    )
    with _client(arbeitsplaene_router.router, disp, db_ok) as client:
        r_ok = client.put(f"/api/v1/arbeitsplaene/mitarbeiter/{target_id}", json=payload)
        assert r_ok.status_code == 200, r_ok.text
        assert r_ok.json()["angelegt"] == 1
        assert len(r_ok.json()["konflikte"]) == 1
        assert db_ok.commit.await_count == 1
        assert any(isinstance(o, AuditChangeHistory) for o in db_ok.added)
        assert any(isinstance(o, AuditLog) for o in db_ok.added)


def test_post_arbeitsplaene_sync_idempotent_and_rbac():
    target_id = uuid4()
    kol_a = uuid4()
    target_emp = _konto("mitarbeiter", user_id=target_id, abteilung="Montage", kolonne_id=kol_a).mitarbeiter
    res_obj = Ressource(id=uuid4(), tenant_id=TENANT, typ="mitarbeiter", mitarbeiter_id=target_id)
    disp = _konto("disponent", abteilung="Montage", kolonne_id=kol_a)

    sync_payload = {
        "extern_quelle": "erp-sync",
        "eintraege": [
            {
                "extern_id": "SHIFT-100",
                "mitarbeiter_id": str(target_id),
                "titel": "Montagehalle A",
                "start": _utc(2026, 3, 18, 7, 0).isoformat(),
                "ende": _utc(2026, 3, 18, 15, 0).isoformat(),
                "status": "freigegeben",
            }
        ],
    }

    # 1) Create -> angelegt
    db_1 = FakeQueueDb(
        [
            FakeScalarResult([]),            # resolve_department_scope
            FakeScalarResult([target_emp]),  # _load_mitarbeiter_or_404
            FakeScalarResult([kol_a]),       # load_user_kolonne_ids
            FakeScalarResult([res_obj]),     # list_for_mitarbeiter
            FakeScalarResult([]),            # existing sync marker lookup
        ]
    )
    with _client(arbeitsplaene_router.router, disp, db_1) as client:
        r1 = client.post("/api/v1/arbeitsplaene/sync", json=sync_payload)
        assert r1.status_code == 200, r1.text
        assert r1.json()["anzahl"] == {"angelegt": 1, "aktualisiert": 0, "unveraendert": 0}
        assert r1.json()["ergebnisse"][0]["status"] == "angelegt"

    # 2) Repeat same payload -> unveraendert
    existing_synced = PlanEintrag(
        id=uuid4(),
        tenant_id=TENANT,
        titel="Montagehalle A",
        start=_utc(2026, 3, 18, 7, 0),
        ende=_utc(2026, 3, 18, 15, 0),
        status="freigegeben",
        ausnahme_grund="sync:erp-sync:SHIFT-100",
    )
    existing_synced.ressourcen = [res_obj]
    db_2 = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
            FakeScalarResult([res_obj]),
            FakeScalarResult([existing_synced]),
        ]
    )
    with _client(arbeitsplaene_router.router, disp, db_2) as client:
        r2 = client.post("/api/v1/arbeitsplaene/sync", json=sync_payload)
        assert r2.status_code == 200, r2.text
        assert r2.json()["anzahl"] == {"angelegt": 0, "aktualisiert": 0, "unveraendert": 1}

    # 2b) Modified payload -> aktualisiert
    sync_payload_mod = {
        "extern_quelle": "erp-sync",
        "eintraege": [
            {
                "extern_id": "SHIFT-100",
                "mitarbeiter_id": str(target_id),
                "titel": "Montagehalle B (neu)",
                "start": _utc(2026, 3, 18, 7, 0).isoformat(),
                "ende": _utc(2026, 3, 18, 16, 0).isoformat(),
                "status": "freigegeben",
            }
        ],
    }
    db_2b = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
            FakeScalarResult([res_obj]),
            FakeScalarResult([existing_synced]),
        ]
    )
    with _client(arbeitsplaene_router.router, disp, db_2b) as client:
        r2b = client.post("/api/v1/arbeitsplaene/sync", json=sync_payload_mod)
        assert r2b.status_code == 200, r2b.text
        assert r2b.json()["anzahl"] == {"angelegt": 0, "aktualisiert": 1, "unveraendert": 0}
        assert any(isinstance(o, AuditChangeHistory) for o in db_2b.added)

    # 3) kolonnenführer rejected (403)
    kf = _konto("kolonnenführer", abteilung="Montage", kolonne_id=kol_a)
    with _client(arbeitsplaene_router.router, kf, FakeQueueDb([FakeScalarResult([])])) as client:
        assert client.post("/api/v1/arbeitsplaene/sync", json=sync_payload).status_code == 403

    # 4) cross-department disponent rejected (403)
    disp_foreign = _konto("disponent", abteilung="Elektro", kolonne_id=uuid4())
    db_4 = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([target_emp]),
            FakeScalarResult([kol_a]),
        ]
    )
    with _client(arbeitsplaene_router.router, disp_foreign, db_4) as client:
        assert client.post("/api/v1/arbeitsplaene/sync", json=sync_payload).status_code == 403


# =============================================================================
# 3. INTEGRATIONS EXPORT ENDPOINTS TESTS
# =============================================================================


def test_integrations_exports_scoping_and_no_secret_leak():
    kol_a = uuid4()
    kol_b = uuid4()
    emp_a = _konto("mitarbeiter", abteilung="Montage", kolonne_id=kol_a).mitarbeiter
    emp_a.name = "=CMD('calc')"  # verify CSV formula neutralization
    emp_a.full_name = "=CMD('calc')"
    emp_b = _konto("mitarbeiter", abteilung="Elektro", kolonne_id=kol_b).mitarbeiter

    disp_a = _konto("disponent", abteilung="Montage", kolonne_id=kol_a)

    # /integrations/mitarbeiter/export scoped to Montage (excludes Elektro, never leaks password_hash/mfa_secret)
    db_ma = FakeQueueDb(
        [
            FakeScalarResult([]),  # resolve_department_scope
            FakeScalarResult([]),  # _load_kolonne_map
            FakeScalarResult([emp_a, emp_b]),
        ]
    )
    with _client(integrations_router.router, disp_a, db_ma) as client:
        r = client.get("/api/v1/integrations/mitarbeiter/export?aktiv_nur=true")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["anzahl"] == 1
        row = body["mitarbeiter"][0]
        assert row["id"] == str(emp_a.id)
        for forbidden in ("password_hash", "mfa_secret", "sv_nummer", "steuer_id", "ausweis_nummer", "token_version"):
            assert forbidden not in row
        assert "$2b$12$" not in r.text
        assert "TOTPSECRETNEVERLEAK" not in r.text

        # Cross-department filter query rejected with 403
        db_403 = FakeQueueDb([FakeScalarResult([])])
        with _client(integrations_router.router, disp_a, db_403) as c2:
            assert c2.get("/api/v1/integrations/mitarbeiter/export?abteilung=Elektro").status_code == 403

    # /integrations/zeitbuchungen/export JSON & CSV
    auftrag = SimpleNamespace(id=uuid4(), nummer="A-100", name="Halle 1")
    zb_a = SimpleNamespace(
        id=uuid4(),
        auftrag_id=auftrag.id,
        kolonne_id=kol_a,
        start_zeit=_utc(2026, 3, 16, 7, 0),
        end_zeit=_utc(2026, 3, 16, 11, 0),
    )
    zb_b = SimpleNamespace(
        id=uuid4(),
        auftrag_id=auftrag.id,
        kolonne_id=kol_b,
        start_zeit=_utc(2026, 3, 16, 7, 0),
        end_zeit=_utc(2026, 3, 16, 11, 0),
    )
    ze_a = SimpleNamespace(
        id=uuid4(),
        typ="kommen",
        timestamp=_utc(2026, 3, 16, 7, 0),
        auftrag_id=auftrag.id,
        herkunft="stempel",
    )
    db_zb = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([]),
            FakeScalarResult([(zb_a, emp_a, auftrag), (zb_b, emp_b, auftrag)]),
            FakeScalarResult([(ze_a, emp_a, auftrag)]),
        ]
    )
    with _client(integrations_router.router, disp_a, db_zb) as client:
        r_json = client.get(
            "/api/v1/integrations/zeitbuchungen/export?von_datum=2026-03-16&bis_datum=2026-03-16"
        )
        assert r_json.status_code == 200, r_json.text
        assert r_json.json()["anzahl"] == {"zeitbuchungen": 1, "zeiteintraege": 1}
        assert r_json.json()["zeitbuchungen"][0]["dauer_minuten"] == 240

    db_csv = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([]),
            FakeScalarResult([(zb_a, emp_a, auftrag)]),
            FakeScalarResult([]),
        ]
    )
    with _client(integrations_router.router, disp_a, db_csv) as client:
        r_csv = client.get(
            "/api/v1/integrations/zeitbuchungen/export?von_datum=2026-03-16&bis_datum=2026-03-16&format=csv"
        )
        assert r_csv.status_code == 200
        assert "text/csv" in r_csv.headers["content-type"]
        csv_text = r_csv.content.decode("utf-8-sig")
        assert "'=CMD('calc')" in csv_text

    # /integrations/abwesenheiten/export
    ab_a = SimpleNamespace(
        id=uuid4(),
        typ="krank",
        status="angezeigt",
        von_datum=date(2026, 3, 16),
        bis_datum=date(2026, 3, 18),
        dauer_stunden=Decimal("24.00"),
    )
    ab_b = SimpleNamespace(
        id=uuid4(),
        typ="urlaub",
        status="genehmigt",
        von_datum=date(2026, 3, 16),
        bis_datum=date(2026, 3, 16),
        dauer_stunden=Decimal("8.00"),
    )
    db_ab = FakeQueueDb(
        [
            FakeScalarResult([]),
            FakeScalarResult([]),
            FakeScalarResult([(ab_a, emp_a), (ab_b, emp_b)]),
        ]
    )
    with _client(integrations_router.router, disp_a, db_ab) as client:
        r_ab = client.get(
            "/api/v1/integrations/abwesenheiten/export?von_datum=2026-03-16&bis_datum=2026-03-20"
        )
        assert r_ab.status_code == 200
        assert r_ab.json()["anzahl"] == 1
        assert r_ab.json()["abwesenheiten"][0]["typ"] == "krank"

    # Non-backoffice role (mitarbeiter) blocked with 403
    ma = _konto("mitarbeiter")
    with _client(integrations_router.router, ma, FakeQueueDb([])) as client:
        assert client.get("/api/v1/integrations/mitarbeiter/export").status_code == 403

    # Existing /orders/* endpoints preserved: vorlage 200 for admin, 403 for disponent
    admin = _konto("admin")
    with _client(integrations_router.router, admin, FakeQueueDb([])) as client:
        r_tpl = client.get("/api/v1/integrations/orders/import/vorlage")
        assert r_tpl.status_code == 200
        assert "Auftragsnummer" in r_tpl.content.decode("utf-8-sig")

    with _client(integrations_router.router, disp_a, FakeQueueDb([])) as client:
        assert client.get("/api/v1/integrations/orders/import/vorlage").status_code == 403


# =============================================================================
# 4. 10-STAGE CALC_ENGINE BRIDGE PARITY TESTS
# =============================================================================


def test_bridge_parity_with_ist_abgleich_tag_standard_and_breaks():
    tag = date(2026, 3, 16)  # Monday
    events = [
        SimpleNamespace(id=uuid4(), typ="kommen", timestamp=_utc(2026, 3, 16, 8, 0), is_storniert=False),
        SimpleNamespace(id=uuid4(), typ="pause_start", timestamp=_utc(2026, 3, 16, 12, 0), is_storniert=False),
        SimpleNamespace(id=uuid4(), typ="pause_ende", timestamp=_utc(2026, 3, 16, 12, 30), is_storniert=False),
        SimpleNamespace(id=uuid4(), typ="gehen", timestamp=_utc(2026, 3, 16, 16, 30), is_storniert=False),
        # Storniert entry must be ignored
        SimpleNamespace(id=uuid4(), typ="gehen", timestamp=_utc(2026, 3, 16, 19, 0), is_storniert=True),
    ]

    legacy = berechne_tag(
        schichten=[(_utc(2026, 3, 16, 8, 0), _utc(2026, 3, 16, 16, 30))],
        pausen=[(_utc(2026, 3, 16, 12, 0), _utc(2026, 3, 16, 12, 30))],
        rundung=RundungsTyp.KEINE,
    )
    bridged = berechne_tag_10_stufen(events, tag, soll_minuten=480, region="DE-NW")

    assert bridged.tag_ergebnis["brutto_sek"] == legacy["brutto_sek"] == 510 * 60
    assert bridged.tag_ergebnis["pausen_sek"] == legacy["pausen_sek"] == 30 * 60
    assert bridged.tag_ergebnis["netto_sek"] == legacy["netto_sek"] == 480 * 60
    assert bridged.tag_ergebnis["netto_gerundet_sek"] == legacy["netto_gerundet_sek"] == 480 * 60
    assert bridged.tag_ergebnis["schicht_start"] == legacy["schicht_start"]
    assert bridged.tag_ergebnis["schicht_ende"] == legacy["schicht_ende"]
    assert bridged.tag_ergebnis["saldo_minuten"] == 0
    assert bridged.tag_ergebnis["saldierung_typ"] == "arbeit"
    assert bridged.day_result.compliance_status == ComplianceStatus.GREEN


def test_bridge_auto_break_and_rounding_via_tenant_settings():
    tag = date(2026, 3, 17)
    # 7h worked without break -> ArbZG auto-break deducts 30m -> 390m net (then 15m rounding -> 390m)
    events = [
        SimpleNamespace(typ="kommen", timestamp=_utc(2026, 3, 17, 8, 0)),
        SimpleNamespace(typ="gehen", timestamp=_utc(2026, 3, 17, 15, 7)),
    ]
    ts = SimpleNamespace(rundung="15_min", pause_automatisch=True)
    bridged = berechne_tag_10_stufen(events, tag, soll_minuten=480, tenant_settings=ts)

    assert bridged.day_result.raw_presence_min == 427
    assert bridged.day_result.auto_break_min == 30
    # 427 - 30 = 397m -> 15_min mathematical rounding -> 390m
    assert bridged.day_result.paid_net_min == 390
    assert bridged.tag_ergebnis["auto_pause_minuten"] == 30
    assert bridged.tag_ergebnis["netto_gerundet_sek"] == 390 * 60


def test_bridge_sfn_sunday_and_night_breakdown():
    # Sunday 2026-03-15 20:00 -> Monday 2026-03-16 02:00 (6h total: 20:00-00:00 Sunday+Night25, 00:00-02:00 SundayBleed+CoreNight40)
    tag = date(2026, 3, 15)
    events = [
        SimpleNamespace(typ="kommen", timestamp=_utc(2026, 3, 15, 20, 0)),
        SimpleNamespace(typ="gehen", timestamp=_utc(2026, 3, 16, 2, 0)),
    ]
    bridged = berechne_tag_10_stufen(
        events,
        tag,
        soll_minuten=0,
        region="DE-NW",
        hourly_wage_eur=Decimal("20.00"),
    )
    assert bridged.day_result.sfn.sunday_50_min == 360
    assert bridged.day_result.sfn.night_25_min == 240
    assert bridged.day_result.sfn.core_night_40_min == 120
    assert Decimal(bridged.tag_ergebnis["sfn"]["tax_free_bonus_eur"]) > Decimal("0.00")


def test_bridge_absence_priority_and_sick_inside_vacation():
    tag = date(2026, 3, 18)
    antraege = [
        SimpleNamespace(typ="urlaub", status="genehmigt", von_datum=tag, bis_datum=tag),
        SimpleNamespace(typ="krank", status="angezeigt", von_datum=tag, bis_datum=tag),
    ]
    bridged = berechne_tag_10_stufen([], tag, soll_minuten=480, antraege=antraege)

    assert bridged.tag_ergebnis["abwesenheit_code"] == "K"
    assert bridged.tag_ergebnis["abwesenheit_gutschrift_min"] == 480
    assert bridged.tag_ergebnis["saldo_minuten"] == 0
    assert bridged.tag_ergebnis["saldierung_typ"] == "krank"
    assert any(
        b.code == BlockingCode.SICK_IN_VACATION_REBOOKED
        for b in bridged.pipeline_result.month_result.blocking_items
    )
    assert bridged.pipeline_result.month_result.rebooked_sick_vacation_days == Decimal("1.0")


def test_bridge_holiday_sets_target_zero_and_sfn_holiday_125():
    tag = date(2026, 3, 19)
    events = [
        SimpleNamespace(typ="kommen", timestamp=_utc(2026, 3, 19, 8, 0)),
        SimpleNamespace(typ="gehen", timestamp=_utc(2026, 3, 19, 12, 0)),
    ]
    bridged = berechne_tag_10_stufen(
        events,
        tag,
        soll_minuten=480,
        region="DE-NW",
        feiertage=[tag],
    )
    assert bridged.day_result.target_min == 0
    assert bridged.day_result.sfn.holiday_125_min == 240
    assert bridged.tag_ergebnis["saldo_minuten"] == 240

    # Holiday without work -> saldierung_typ == "feiertag"
    bridged_off = berechne_tag_10_stufen([], tag, soll_minuten=480, region="DE-NW", feiertage=[tag])
    assert bridged_off.day_result.target_min == 0
    assert bridged_off.tag_ergebnis["saldierung_typ"] == "feiertag"
