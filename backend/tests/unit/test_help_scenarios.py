"""Pillar 4 Unit Tests: Help Scenarios DB models, migration parity, seed, CRUD, RBAC & Audit."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import CheckConstraint, UniqueConstraint
from starlette.requests import Request

from app.core.auth import TokenPayload, require_tenant_admin
from app.models.audit_log import AuditLog
from app.models.help_scenario import HelpScenario, HelpWizardStep
from app.routers import help_scenarios as help_router
from app.schemas.help_scenarios import (
    HelpScenarioCreateRequest,
    HelpScenarioUpdateRequest,
    HelpWizardStepInput,
    HelpWizardStepsReplaceRequest,
)
from app.services.help_scenarios_seed import (
    BUILTIN_HELP_SCENARIOS,
    builtin_scenario_uuid,
    ensure_builtin_help_scenarios,
)
from tests.unit.test_migration_statements import mehrfach_statements

TENANT_A = uuid4()
TENANT_B = uuid4()

MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "c0d1e2f3a4b5_help_scenarios_wizards.py"
)


def _req(method: str = "GET", path: str = "/api/v1/help/scenarios") -> Request:
    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": [(b"user-agent", b"pytest-help-scenarios")],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )


def _emp(rolle: str, tenant_id=TENANT_A):
    eid = uuid4()
    return SimpleNamespace(
        id=eid,
        tenant_id=tenant_id,
        auth_user_id=eid,
        email=f"{rolle}.{str(eid)[:4]}@demo.local",
        name=f"Test {rolle}",
        vorname="Test",
        nachname=rolle,
        rolle=rolle,
        is_active=True,
        token_version=0,
    )


def _tok(emp) -> TokenPayload:
    tp = TokenPayload(
        {
            "sub": str(emp.id),
            "tenant_id": str(emp.tenant_id),
            "email": emp.email,
            "type": "access",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
    )
    tp.user_id = emp.id
    tp.tenant_id = emp.tenant_id
    tp.mitarbeiter = emp
    return tp


def _res(scalar=None, scalars=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    res.scalar.return_value = scalar
    res.scalars.return_value.all.return_value = list(scalars or [])
    res.scalars.return_value.first.return_value = (
        (scalars or [scalar])[0] if (scalars or scalar is not None) else None
    )
    return res


class _FakeDb:
    def __init__(self, queue=None):
        self._queue = list(queue or [])
        self.added = []
        self.deleted = []
        self.commits = 0
        self.rollbacks = 0
        self.flushes = 0

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
            obj.updated_at = datetime.now(timezone.utc)
        self.added.append(obj)
        return obj

    async def delete(self, obj):
        self.deleted.append(obj)

    async def flush(self):
        self.flushes += 1
        for obj in self.added:
            if isinstance(obj, HelpScenario):
                for st in obj.steps:
                    if getattr(st, "id", None) is None:
                        st.id = uuid4()
                    st.scenario_id = obj.id

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def execute(self, stmt, params=None):
        if self._queue:
            return self._queue.pop(0)
        for obj in reversed(self.added):
            if isinstance(obj, HelpScenario):
                res = _res(scalar=obj)
                res.scalar_one.return_value = obj
                return res
        return _res()


def _load_migration_module():
    spec = importlib.util.spec_from_file_location("pillar4_help_migration", MIGRATION_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# =============================================================================
# 1. MIGRATION PARITY & SEED STATEMENTS
# =============================================================================


def test_help_scenarios_migration_parity_and_single_statements():
    mod = _load_migration_module()
    assert not mehrfach_statements(mod._UPGRADE_STATEMENTS)
    assert not mehrfach_statements(mod._DOWNGRADE_STATEMENTS)

    ddl = "\n".join(mod._DDL_UPGRADE_STATEMENTS)
    for model, table in ((HelpScenario, "help_scenarios"), (HelpWizardStep, "help_wizard_steps")):
        m = re.search(rf"CREATE TABLE IF NOT EXISTS {table} \((.*?)\n\s*\);", ddl, re.S)
        assert m, f"{table} missing in DDL"
        body = m.group(1)
        lines = [
            line.strip()
            for line in body.splitlines()
            if line.strip() and not line.strip().startswith("CONSTRAINT")
        ]
        ddl_cols = {line.split()[0]: line for line in lines}
        assert set(ddl_cols) == set(model.__table__.columns.keys())
        for col_name, col in model.__table__.columns.items():
            line = ddl_cols[col_name]
            if col.primary_key:
                assert "PRIMARY KEY" in line
            else:
                assert ("NOT NULL" in line) == (not col.nullable), f"{table}.{col_name}"

        for fk in model.__table__.foreign_keys:
            pat = (
                rf"{fk.parent.name} UUID (?:NOT NULL )?"
                rf"REFERENCES {fk.column.table.name}\({fk.column.name}\)"
                rf"(?: ON DELETE (\w+ \w+|\w+))?"
            )
            found = re.search(pat, body)
            assert found, f"FK {table}.{fk.parent.name} missing"
            assert (found.group(1) or "") == (fk.ondelete or "")

        checks = {
            name: _norm(expr)
            for name, expr in re.findall(r"CONSTRAINT (\w+) CHECK \((.*)\)(?:,|$)", body)
        }
        uniques = {
            name: tuple(col.strip() for col in cols.split(","))
            for name, cols in re.findall(r"CONSTRAINT (\w+) UNIQUE \(([^)]*)\)", body)
        }
        assert checks == {
            c.name: _norm(str(c.sqltext))
            for c in model.__table__.constraints
            if isinstance(c, CheckConstraint)
        }
        assert uniques == {
            c.name: tuple(col.name for col in c.columns)
            for c in model.__table__.constraints
            if isinstance(c, UniqueConstraint)
        }

    expected_indexes = {
        idx.name
        for m in (HelpScenario, HelpWizardStep)
        for idx in m.__table__.indexes
    }
    ddl_indexes = set(re.findall(r"CREATE (?:UNIQUE )?INDEX IF NOT EXISTS (\w+)", ddl))
    assert expected_indexes == ddl_indexes


def test_builtin_seed_covers_all_required_workflows():
    from app.services.help_scenarios_seed import (
        build_seed_upgrade_statements,
        builtin_step_uuid,
    )

    slugs = {s["slug"] for s in BUILTIN_HELP_SCENARIOS}
    assert len(BUILTIN_HELP_SCENARIOS) == 13
    assert len(slugs) == 13
    assert {
        "planer-wochenplaner",
        "planer-phasenplanung",
        "planer-serientermine",
        "planer-ressourcenplaner",
        "planer-auftragsplaner",
        "mitarbeiter-stempeln",
        "datev-monatsabschluss",
        "schichtplan-zyklus-einrichten",
        "schichtplan-zyklus-zuschlaege",
        "auswertung-feldzeit-betrieb-dsgvo",
        "auftraege-bauakte-pruefprotokoll",
        "urlaub-abwesenheit-efzg",
        "admin-bmf-zeitquelle-sicherheit",
    } == slugs

    scenario_ids = set()
    step_ids = set()
    for item in BUILTIN_HELP_SCENARIOS:
        sid = builtin_scenario_uuid(item["slug"])
        assert sid not in scenario_ids
        scenario_ids.add(sid)
        assert item["category"] in {"planer", "zeiterfassung", "lohn_datev", "auftraege", "admin"}
        assert len(item["steps"]) >= 3
        orders = [st["step_order"] for st in item["steps"]]
        assert orders == sorted(orders)
        assert len(orders) == len(set(orders))
        for st in item["steps"]:
            stid = builtin_step_uuid(item["slug"], st["step_order"])
            assert stid not in step_ids
            step_ids.add(stid)
            assert st["route"].startswith("/")
            assert len(st["target_selectors"]) >= 1
            assert st["action_type"] in {"observe", "click", "fill", "navigate"}
            assert st["arrow_placement"] in {"auto", "top", "bottom", "left", "right", "none"}

    sql_statements = build_seed_upgrade_statements()
    assert len(sql_statements) == len(BUILTIN_HELP_SCENARIOS) + len(step_ids)
    assert all("ON CONFLICT" in stmt and "DO NOTHING" in stmt for stmt in sql_statements)


@pytest.mark.asyncio
async def test_ensure_builtin_help_scenarios_is_idempotent():
    db_first = _FakeDb([_res(scalars=[])])
    created = await ensure_builtin_help_scenarios(db_first)
    assert created == len(BUILTIN_HELP_SCENARIOS)

    db_second = _FakeDb([_res(scalars=[s["slug"] for s in BUILTIN_HELP_SCENARIOS])])
    created_again = await ensure_builtin_help_scenarios(db_second)
    assert created_again == 0


# =============================================================================
# 2. SCHEMAS & VALIDATION
# =============================================================================


def test_help_scenario_schemas_reject_empty_duplicate_steps_and_bad_routes():
    with pytest.raises(ValidationError):
        HelpScenarioCreateRequest(title=" ", category="planer")

    with pytest.raises(ValidationError):
        HelpScenarioCreateRequest(
            title="Test",
            category="planer",
            steps=[
                HelpWizardStepInput(step_order=1, title="A", body="B", route="/planer"),
                HelpWizardStepInput(step_order=1, title="C", body="D", route="/planer"),
            ],
        )

    with pytest.raises(ValidationError):
        HelpWizardStepInput(step_order=1, title="A", body="B", route="planer")

    valid = HelpScenarioCreateRequest(
        title="Schichtübernahme prüfen",
        category="Planer",
        steps=[HelpWizardStepInput(step_order=1, title="Öffnen", body="Text < 768 px", route="/planer")],
    )
    assert valid.slug == "schichtuebernahme-pruefen"
    assert valid.category == "planer"
    assert valid.steps[0].body == "Text < 768 px"


# =============================================================================
# 3. API LIST / DETAIL / CRUD / RBAC / AUDITLOG
# =============================================================================


def _sample_scenario(*, tenant_id=TENANT_A, slug="custom-flow", is_active=True, role_scope=None):
    sid = builtin_scenario_uuid(slug) if tenant_id is None else uuid4()
    now = datetime.now(timezone.utc)
    sc = HelpScenario(
        id=sid,
        slug=slug,
        tenant_id=tenant_id,
        title="Test-Szenario",
        category="planer",
        role_scope=role_scope if role_scope is not None else ["admin", "disponent"],
        module_flag=None,
        description="Beschreibung",
        estimated_sec=90,
        sort_order=5,
        is_active=is_active,
        version=1,
        created_at=now,
        updated_at=now,
    )
    sc.steps = [
        HelpWizardStep(
            id=uuid4(),
            scenario_id=sid,
            step_order=2,
            title="Schritt 2",
            body="Zweiter",
            route="/planer",
            target_selectors=["[data-testid='planer-tafel']"],
            action_type="observe",
            action_payload=None,
            arrow_placement="top",
            mobile_hint="Querformat nutzen",
        ),
        HelpWizardStep(
            id=uuid4(),
            scenario_id=sid,
            step_order=1,
            title="Schritt 1",
            body="Erster",
            route="/planer",
            target_selectors=["[data-testid='planer-dock']"],
            action_type="click",
            action_payload=None,
            arrow_placement="bottom",
            mobile_hint=None,
        ),
    ]
    return sc


@pytest.mark.asyncio
async def test_list_and_get_help_scenarios_filters_and_orders_steps():
    emp = _emp("disponent", TENANT_A)
    sc_match = _sample_scenario(tenant_id=None, slug="planer-wochenplaner", role_scope=["disponent"])
    sc_other_role = _sample_scenario(tenant_id=TENANT_A, slug="only-lohn", role_scope=["sachbearbeiter_lohn"])
    db = _FakeDb([_res(scalars=[sc_match, sc_other_role])])

    listed = await help_router.list_help_scenarios(
        request=_req(),
        module_flag=None,
        category="planer",
        role="disponent",
        include_inactive=False,
        current_user=_tok(emp),
        tenant_id=TENANT_A,
        db=db,
    )
    assert [x.slug for x in listed] == ["planer-wochenplaner"]
    assert listed[0].step_count == 2

    db_detail = _FakeDb([_res(scalar=sc_match)])
    detail = await help_router.get_help_scenario(
        request=_req(),
        scenario_id_or_slug="planer-wochenplaner",
        current_user=_tok(emp),
        tenant_id=TENANT_A,
        db=db_detail,
    )
    assert [st.step_order for st in detail.steps] == [1, 2]

    db_missing = _FakeDb([_res(scalar=None)])
    with pytest.raises(HTTPException) as exc_404:
        await help_router.get_help_scenario(
            request=_req(),
            scenario_id_or_slug=str(uuid4()),
            current_user=_tok(emp),
            tenant_id=TENANT_A,
            db=db_missing,
        )
    assert exc_404.value.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["mitarbeiter", "disponent", "kolonnenführer", "sachbearbeiter_lohn", "pruefer_readonly"])
async def test_write_endpoints_require_tenant_admin(role):
    actor = _emp(role, TENANT_A)
    with pytest.raises(HTTPException) as exc:
        await require_tenant_admin(current_user=_tok(actor))
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_create_update_replace_steps_and_delete_write_audit_log():
    admin = _emp("admin", TENANT_A)
    # 1. Create scenario + steps -> AuditLog + commit
    db_create = _FakeDb([_res(scalar=None)])
    with patch.object(help_router, "record_change_history", new=AsyncMock()):
        created = await help_router.create_help_scenario(
            request=_req("POST"),
            data=HelpScenarioCreateRequest(
                slug="baustelle-start",
                title="Baustelle starten",
                category="planer",
                role_scope=["admin", "disponent"],
                steps=[
                    HelpWizardStepInput(
                        step_order=1,
                        title="Dock öffnen",
                        body="Auftrag wählen",
                        route="/planer",
                        target_selectors=["[data-testid='planer-dock']"],
                        action_type="click",
                        arrow_placement="right",
                    )
                ],
            ),
            current_user=_tok(admin),
            tenant_id=TENANT_A,
            db=db_create,
        )
    assert created.tenant_id == TENANT_A
    assert created.slug == "baustelle-start"
    assert len(created.steps) == 1
    assert db_create.commits == 1
    assert any(isinstance(x, AuditLog) and x.aktion == "create_help_scenario" for x in db_create.added)

    # 1b. Create scenario without steps -> 201 shape with empty steps (#299)
    db_create_empty = _FakeDb([_res(scalar=None)])
    with patch.object(help_router, "record_change_history", new=AsyncMock()):
        created_empty = await help_router.create_help_scenario(
            request=_req("POST"),
            data=HelpScenarioCreateRequest(
                slug="ohne-schritte",
                title="Ohne Schritte",
                category="qs-audit",
            ),
            current_user=_tok(admin),
            tenant_id=TENANT_A,
            db=db_create_empty,
        )
    assert created_empty.slug == "ohne-schritte"
    assert created_empty.step_count == 0
    assert created_empty.steps == []
    assert db_create_empty.commits == 1

    # 2. Patch owned scenario -> version bumps + AuditLog
    owned = _sample_scenario(tenant_id=TENANT_A, slug="baustelle-start")
    db_patch = _FakeDb([_res(scalar=owned)])
    with patch.object(help_router, "record_change_history", new=AsyncMock()):
        patched = await help_router.update_help_scenario(
            request=_req("PATCH"),
            scenario_id=owned.id,
            data=HelpScenarioUpdateRequest(title="Baustelle V2", is_active=False),
            current_user=_tok(admin),
            tenant_id=TENANT_A,
            db=db_patch,
        )
    assert patched.title == "Baustelle V2"
    assert patched.is_active is False
    assert patched.version == 2
    assert db_patch.commits == 1
    assert any(isinstance(x, AuditLog) and x.aktion == "update_help_scenario" for x in db_patch.added)

    # 3. Replace steps -> clears old, appends new, bumps version + AuditLog
    db_steps = _FakeDb([_res(scalar=owned)])
    with patch.object(help_router, "record_change_history", new=AsyncMock()):
        replaced = await help_router.replace_help_scenario_steps(
            request=_req("PUT"),
            scenario_id=owned.id,
            data=HelpWizardStepsReplaceRequest(
                steps=[
                    HelpWizardStepInput(
                        step_order=1,
                        title="Neuer Schritt",
                        body="Aktualisiert",
                        route="/monatsabschluss",
                        target_selectors=["[data-testid='d6-stepper']"],
                        action_type="observe",
                        arrow_placement="top",
                    )
                ]
            ),
            current_user=_tok(admin),
            tenant_id=TENANT_A,
            db=db_steps,
        )
    assert replaced.version == 3
    assert len(replaced.steps) == 1
    assert replaced.steps[0].route == "/monatsabschluss"
    assert db_steps.commits == 1
    assert any(isinstance(x, AuditLog) and x.aktion == "replace_help_scenario_steps" for x in db_steps.added)

    # 4. Delete owned scenario -> AuditLog before delete + commit
    db_del = _FakeDb([_res(scalar=owned)])
    with patch.object(help_router, "record_change_history", new=AsyncMock()):
        deleted = await help_router.delete_help_scenario(
            request=_req("DELETE"),
            scenario_id=owned.id,
            current_user=_tok(admin),
            tenant_id=TENANT_A,
            db=db_del,
        )
    assert deleted.deleted is True
    assert owned in db_del.deleted
    assert db_del.commits == 1
    assert any(isinstance(x, AuditLog) and x.aktion == "delete_help_scenario" for x in db_del.added)


@pytest.mark.asyncio
async def test_global_builtin_and_foreign_tenant_mutations_are_blocked():
    admin_a = _emp("admin", TENANT_A)
    global_sc = _sample_scenario(tenant_id=None, slug="planer-wochenplaner")

    # Global built-in cannot be patched/deleted by a tenant admin (403)
    for fn in (
        lambda db: help_router.update_help_scenario(
            request=_req("PATCH"),
            scenario_id=global_sc.id,
            data=HelpScenarioUpdateRequest(title="Hijack"),
            current_user=_tok(admin_a),
            tenant_id=TENANT_A,
            db=db,
        ),
        lambda db: help_router.delete_help_scenario(
            request=_req("DELETE"),
            scenario_id=global_sc.id,
            current_user=_tok(admin_a),
            tenant_id=TENANT_A,
            db=db,
        ),
    ):
        with pytest.raises(HTTPException) as exc_403:
            await fn(_FakeDb([_res(scalar=global_sc)]))
        assert exc_403.value.status_code == 403

    # Foreign tenant row returns None under tenant filter -> 404
    with pytest.raises(HTTPException) as exc_404:
        await help_router.delete_help_scenario(
            request=_req("DELETE"),
            scenario_id=uuid4(),
            current_user=_tok(admin_a),
            tenant_id=TENANT_A,
            db=_FakeDb([_res(scalar=None)]),
        )
    assert exc_404.value.status_code == 404
