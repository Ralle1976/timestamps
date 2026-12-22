"""Unit tests for Sandbox Bulk-SQL cloning, Planer/Schicht preservation & 732d export."""
from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.einsatz import Einsatz
from app.models.planung_serie import PlanSerie
from app.models.ressource import Ressource
from app.models.schichtplan import SchichtDefinition, SchichtGruppe, SchichtZuordnung, SchichtZyklus
from app.models.tenant import Tenant, TenantSettings
from app.routers.integrations import (
    MAX_EXPORT_RANGE_DAYS,
    _validate_export_range,
    export_abwesenheiten,
    export_zeitbuchungen,
)
from app.services import demo_sandbox_bulk as bulk
from app.services import demo_sandbox_service as dss


class _DummyResult:
    def __init__(self, rows=None, scalar_val=None):
        self._rows = list(rows or ())
        self._scalar = scalar_val

    def all(self):
        return list(self._rows)

    def scalar(self):
        return self._scalar

    def scalar_one_or_none(self):
        return self._scalar


class _FakeNestedTx:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _RecordingPostgresSession(AsyncSession):
    """AsyncSession subclass recording all executed Bulk-SQL statements cleanly."""

    def __init__(self, *, plan_serien_rows=None, doc_rows=None, fehlende_tabellen=()):
        self.executed: list[tuple[str, dict]] = []
        self.added: list[object] = []
        self.flushed = False
        self._serien = list(plan_serien_rows or ())
        self._docs = list(doc_rows or ())
        self._fehlende = set(fehlende_tabellen)

    @property
    def bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    def get_bind(self):
        return self.bind

    def begin_nested(self):
        return _FakeNestedTx()

    def add(self, obj):
        self.added.append(obj)

    def add_all(self, objs):
        self.added.extend(objs)

    async def flush(self):
        self.flushed = True

    async def execute(self, stmt, params=None):
        sql = str(stmt)
        self.executed.append((sql, dict(params or {})))
        if "SELECT id, ressourcen_ids FROM plan_serien" in sql:
            return _DummyResult(rows=self._serien)
        if "SELECT raw_storage_key, preview_storage_key FROM auftrag_dokumente" in sql:
            return _DummyResult(rows=self._docs)
        if "to_regclass" in sql:
            return _DummyResult(rows=[(n,) for n in params["namen"] if n in self._fehlende])
        return _DummyResult(rows=[], scalar_val=None)


def test_bulk_insert_sql_covers_planer_schicht_and_excludes_computed_cols():
    specs_by_table = {s.table_name: s for s in bulk._CLONE_SPECS}

    for required in (
        "ressourcen",
        "ressource_qualifikationen",
        "ressource_sperrzeiten",
        "ressource_stundensaetze",
        "plan_qualifikationen",
        "plan_einstellungen",
        "plan_serien",
        "plan_eintraege",
        "plan_eintrag_ressourcen",
        "einsaetze",
        "maschinen_zeiteintraege",
        "schicht_definitionen",
        "schicht_zyklen",
        "schicht_gruppen",
        "schicht_zuordnungen",
        "zeiteintrag",
        "zeiteintrag_leistungen",
        "aussendienst_buchungen",
        "regieberichte",
        "stundenzettel",
        "stundenzettel_pos",
    ):
        assert required in specs_by_table, f"{required} missing from Bulk-SQL specs"

    # Computed column überstunden must NOT appear in arbeitszeitkonto INSERT
    azk_sql = bulk._build_insert_sql(specs_by_table["arbeitszeitkonto"])
    assert "überstunden" not in azk_sql

    # Non-ASCII column kolonnenführer_id must be quoted and nulled on Pass 1
    kol_sql = bulk._build_insert_sql(specs_by_table["kolonnen"])
    assert '"kolonnenführer_id"' in kol_sql

    # einsaetze must allow ressource_id when resource belongs to template tenant
    ein_sql = bulk._build_insert_sql(specs_by_table["einsaetze"])
    assert "EXISTS (SELECT 1 FROM ressourcen" in ein_sql

    # plan_eintrag_ressourcen joins via plan_eintraege
    per_sql = bulk._build_insert_sql(specs_by_table["plan_eintrag_ressourcen"])
    assert "JOIN plan_eintraege" in per_sql


@pytest.mark.asyncio
async def test_clone_and_delete_sandbox_bulk_postgres_single_pass_sql():
    tpl_id = uuid4()
    new_tid = uuid4()
    rid_1, rid_2 = uuid4(), uuid4()
    serie_id = uuid4()
    tpl = Tenant(
        id=tpl_id,
        name="SüdWerk Technik & Bau AG",
        slug="suedwerk-technik-bau",
        is_active=True,
        max_users=150,
        subscription_tier="enterprise",
        is_demo_sandbox=False,
    )
    db = _RecordingPostgresSession(plan_serien_rows=[(serie_id, [str(rid_1), str(rid_2)])])
    now = datetime.now(timezone.utc)

    sandbox = await bulk.clone_sandbox_bulk_postgres(
        db,
        template=tpl,
        new_tid=new_tid,
        slug="sandbox-bulktest",
        name="SüdWerk Technik & Bau AG (Sandbox)",
        now=now,
        expires_at=now,
    )

    assert sandbox.id == new_tid
    assert sandbox.is_demo_sandbox is True
    assert db.flushed is True

    sql_list = [s for s, _ in db.executed]
    assert any("SET LOCAL app.erlaube_historischen_stempel = 'on'" in s for s in sql_list)
    assert any("ALTER TABLE zeiteintrag DISABLE TRIGGER USER" in s for s in sql_list)
    assert any("ALTER TABLE zeiteintrag ENABLE TRIGGER USER" in s for s in sql_list)
    assert any("SET LOCAL app.erlaube_historischen_stempel = 'off'" in s for s in sql_list)

    ze_inserts = [s for s in sql_list if s.startswith("INSERT INTO zeiteintrag ")]
    assert len(ze_inserts) == 1

    # Verify JSONB ressourcen_ids remapping matches deterministic remap_uuid_py
    serie_updates = [(s, p) for s, p in db.executed if "UPDATE plan_serien SET ressourcen_ids" in s]
    assert len(serie_updates) == 1
    expected_r1 = str(bulk.remap_uuid_py(rid_1, new_tid))
    expected_r2 = str(bulk.remap_uuid_py(rid_2, new_tid))
    assert expected_r1 in serie_updates[0][1]["rids"]
    assert expected_r2 in serie_updates[0][1]["rids"]
    assert serie_updates[0][1]["sid"] == bulk.remap_uuid_py(serie_id, new_tid)

    # Verify delete order clears RESTRICT tables BEFORE audit_log
    db_del = _RecordingPostgresSession()
    await bulk.delete_sandbox_bulk_dependencies(db_del, new_tid)
    del_sql = [s for s, _ in db_del.executed]
    idx_masch = next(i for i, s in enumerate(del_sql) if "DELETE FROM maschinen_zeiteintraege" in s)
    idx_ze = next(i for i, s in enumerate(del_sql) if "DELETE FROM zeiteintrag " in s)
    idx_audit = next(i for i, s in enumerate(del_sql) if "DELETE FROM audit_log " in s)
    assert idx_masch < idx_audit
    assert idx_ze < idx_audit


@pytest.mark.asyncio
async def test_clone_sandbox_from_template_honors_default_tenant_slug_and_clones_planer(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "DEMO_DEFAULT_TENANT_SLUG", "suedwerk-technik-bau")

    tpl_id = uuid4()
    tpl = Tenant(
        id=tpl_id,
        name="SüdWerk Technik & Bau AG",
        slug="suedwerk-technik-bau",
        is_active=True,
        max_users=150,
        subscription_tier="enterprise",
        is_demo_sandbox=False,
    )
    res_fzg = Ressource(
        id=uuid4(),
        tenant_id=tpl_id,
        typ="fahrzeug",
        mitarbeiter_id=None,
        name="Sprinter SW-MH 101",
        kategorie="Transporter",
        ist_aktiv=True,
    )
    ps = PlanSerie(
        id=uuid4(),
        tenant_id=tpl_id,
        titel="Stahlbau-Serie",
        rrule="FREQ=WEEKLY;BYDAY=MO,TU",
        start=datetime(2025, 1, 20, 7, 30, tzinfo=timezone.utc),
        dauer_minuten=480,
        feiertags_regel="auslassen",
        ressourcen_ids=[str(res_fzg.id)],
    )
    ein_res = Einsatz(
        id=uuid4(),
        tenant_id=tpl_id,
        mitarbeiter_id=None,
        ressource_id=res_fzg.id,
        datum=date(2025, 6, 12),
        slot="tag",
        status="bestaetigt",
        is_storniert=False,
    )
    sdef = SchichtDefinition(
        id=uuid4(),
        tenant_id=tpl_id,
        code="F",
        name="Früh",
        schichtart="frueh",
        start_zeit=datetime(2025, 1, 1, 6, 0).time(),
        ende_zeit=datetime(2025, 1, 1, 14, 15).time(),
    )
    szyk = SchichtZyklus(
        id=uuid4(),
        tenant_id=tpl_id,
        name="2-Schicht",
        muster="5F-2FREI",
        zyklus_laenge=7,
        zyklus_startdatum=date(2025, 1, 1),
    )

    class _OrmFakeResult:
        def __init__(self, items=None, single=None):
            self._items = list(items or ())
            self._single = single

        def scalar_one_or_none(self):
            return self._single

        def scalar(self):
            return self._single

        def scalars(self):
            return self

        def all(self):
            return list(self._items)

    class _OrmStoreSession:
        def __init__(self):
            self.added = []
            self.slug_queries = []

        def add(self, obj):
            self.added.append(obj)

        def add_all(self, objs):
            self.added.extend(objs)

        async def flush(self):
            return None

        async def execute(self, stmt, params=None):
            s = str(stmt)
            if "count(" in s.lower():
                return _OrmFakeResult(single=0)
            if "tenants.slug =" in s:
                self.slug_queries.append(stmt.compile().params if hasattr(stmt, "compile") else s)
                return _OrmFakeResult(single=tpl)
            if "FROM tenants" in s:
                return _OrmFakeResult(items=[])
            if "FROM ressourcen" in s:
                return _OrmFakeResult(items=[res_fzg])
            if "FROM plan_serien" in s:
                return _OrmFakeResult(items=[ps])
            if "FROM einsaetze" in s:
                return _OrmFakeResult(items=[ein_res])
            if "FROM schicht_definitionen" in s:
                return _OrmFakeResult(items=[sdef])
            if "FROM schicht_zyklen" in s:
                return _OrmFakeResult(items=[szyk])
            return _OrmFakeResult(items=[])

    db = _OrmStoreSession()
    sandbox, _ = await dss.clone_sandbox_from_template(db)
    assert sandbox.name == "SüdWerk Technik & Bau AG (Sandbox)"
    assert any(isinstance(o, Ressource) and o.name == "Sprinter SW-MH 101" for o in db.added)
    cloned_res = next(o for o in db.added if isinstance(o, Ressource))
    cloned_ps = next(o for o in db.added if isinstance(o, PlanSerie))
    assert cloned_ps.ressourcen_ids == [str(cloned_res.id)]
    cloned_ein = next(o for o in db.added if isinstance(o, Einsatz))
    assert cloned_ein.ressource_id == cloned_res.id


def test_validate_export_range_allows_730d_and_732d():
    assert MAX_EXPORT_RANGE_DAYS == 732
    _validate_export_range(date(2025, 1, 1), date(2026, 12, 31))
    _validate_export_range(date(2024, 1, 1), date(2026, 1, 2))
    with pytest.raises(HTTPException) as exc:
        _validate_export_range(date(2024, 1, 1), date(2026, 1, 3))
    assert exc.value.status_code == 422


@pytest.mark.asyncio
async def test_export_endpoints_support_730d_and_limit():
    class _EmptyRes:
        def all(self):
            return []

        def scalars(self):
            return self

    class _FakeDb:
        def __init__(self):
            self.queries: list[str] = []

        async def execute(self, stmt):
            self.queries.append(str(stmt))
            return _EmptyRes()

    uid = uuid4()
    tid = uuid4()
    fake_user = SimpleNamespace(
        sub=str(uid),
        user_id=uid,
        tenant_id=tid,
        role="admin",
        abteilung=None,
        is_api_key=True,
        api_token_scope="read_write",
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=tid,
            rolle="admin",
            abteilung=None,
            stammabteilung=None,
            kolonne_id=None,
        ),
    )
    from starlette.requests import Request

    req = Request({"type": "http", "method": "GET", "path": "/api/v1/integrations/zeitbuchungen/export", "headers": [], "client": ("127.0.0.1", 12345)})
    db = _FakeDb()

    res_zb = await export_zeitbuchungen(
        request=req,
        von_datum=date(2025, 1, 1),
        bis_datum=date(2026, 12, 31),
        abteilung=None,
        format="json",
        limit=250,
        current_user=fake_user,
        tenant_id=tid,
        db=db,
    )
    assert res_zb["limit"] == 250
    assert any("LIMIT" in q.upper() for q in db.queries)

    db2 = _FakeDb()
    res_abw = await export_abwesenheiten(
        request=req,
        von_datum=date(2025, 1, 1),
        bis_datum=date(2026, 12, 31),
        abteilung=None,
        limit=100,
        current_user=fake_user,
        tenant_id=tid,
        db=db2,
    )
    assert res_abw["limit"] == 100
    assert any("LIMIT" in q.upper() for q in db2.queries)


def test_auth_router_delegates_template_slug_and_exposes_sandbox_name():
    import inspect
    from app.models.auth_schemas import DemoSandboxResponse
    from app.routers import auth as auth_router
    from app.routers import auth_helpers

    assert "sandbox_name" in DemoSandboxResponse.model_fields
    for fn in (auth_router.start_demo_sandbox, auth_router.reset_demo_sandbox):
        src = inspect.getsource(fn)
        assert "provision_demo_sandbox(" in src
        assert "clone_fn=clone_sandbox_from_template" in src
    login_src = inspect.getsource(auth_router.demo_login)
    assert "clone_sandbox_from_template(db)" in login_src
    helper_src = inspect.getsource(auth_helpers.provision_demo_sandbox)
    assert "clone_fn(db)" in helper_src
    assert "sandbox_name=sandbox.name" in helper_src
    assert "DEMO_TEMPLATE_SLUG" not in helper_src
