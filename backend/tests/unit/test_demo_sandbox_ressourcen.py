"""Sandbox-Klon darf keine ressourcen-gefuehrten Einsaetze uebernehmen:
Ressourcen werden nicht geklont, solche Einsaetze wuerden sonst auf den
Template-Mandanten zeigen. Fake-Session im Store-Pattern (wie
test_demo_arbzg_no_lockout.py, hier ohne Trigger-Simulation).
"""
from datetime import date
from uuid import uuid4

import pytest

from app.core.config import settings
from app.models.einsatz import Einsatz
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.services.demo_sandbox_service import clone_sandbox_from_template


class _ScalarResult:
    def __init__(self, rows):
        self._rows = list(rows)

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar_one_or_none(self):
        return self._rows[0] if self._rows else None

    def scalar(self):
        return self._rows[0] if self._rows else None


class _StoreSession:
    """Session-Stub: SELECTs beantwortet er aus einem In-Memory-Store."""

    def __init__(self, store):
        self.store = store  # dict[type, list]
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    def add_all(self, objs):
        self.added.extend(objs)

    async def flush(self):
        pass

    async def commit(self):
        pass

    async def rollback(self):
        pass

    async def execute(self, stmt, params=None):
        if not getattr(stmt, "column_descriptions", None):
            return _ScalarResult([])
        entity = stmt.column_descriptions[0].get("entity")
        sql = str(stmt)

        if entity is None and "count(" in sql.lower():
            return _ScalarResult([0])  # aktive Sandbox-Anzahl

        if entity is Tenant:
            tenants = self.store.get(Tenant, [])
            if "tenants.slug" in sql:
                slug = getattr(stmt.whereclause.right, "value", None)
                return _ScalarResult([t for t in tenants if t.slug == slug])
            if sql.startswith("SELECT tenants.id "):
                return _ScalarResult([])  # abgelaufene Sandboxes: keine
            return _ScalarResult(tenants)

        if entity is not None:
            rows = self.store.get(entity, [])
            wc = getattr(stmt, "whereclause", None)
            if wc is not None and getattr(wc.left, "name", "") == "tenant_id":
                tid = getattr(wc.right, "value", None)
                rows = [r for r in rows if getattr(r, "tenant_id", None) == tid]
            return _ScalarResult(rows)
        return _ScalarResult([])


@pytest.mark.asyncio
async def test_sandbox_klon_ueberspringt_ressourcen_gefuehrte_einsaetze(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")

    tpl = Tenant(
        id=uuid4(), name="Mustermann Bau GmbH", slug="tpl-ressourcen",
        is_active=True,
    )
    employee = Mitarbeiter(
        id=uuid4(), tenant_id=tpl.id, name="Thomas Admin",
        email="admin@tpl.local", password_hash="h", rolle="admin",
    )
    ma_einsatz = Einsatz(
        tenant_id=tpl.id, mitarbeiter_id=employee.id,
        datum=date(2026, 12, 8), slot="tag",
    )
    res_einsatz = Einsatz(
        tenant_id=tpl.id, mitarbeiter_id=None, ressource_id=uuid4(),
        datum=date(2026, 12, 8), slot="tag",
    )
    db = _StoreSession({Tenant: [tpl], Mitarbeiter: [employee],
                        Einsatz: [ma_einsatz, res_einsatz]})

    sandbox, _ = await clone_sandbox_from_template(db, template_slug=tpl.slug)

    einsatz_clones = [e for e in db.added if isinstance(e, Einsatz)]
    assert len(einsatz_clones) == 1  # Ressourcen-Einsatz wurde uebersprungen
    klon = einsatz_clones[0]
    assert klon.tenant_id == sandbox.id
    assert klon.ressource_id is None
    # Mitarbeiter-Einsatz zeigt auf den geklonten Mitarbeiter, nicht aufs Template
    cloned_employee = next(
        m for m in db.added if isinstance(m, Mitarbeiter) and m.tenant_id == sandbox.id
    )
    assert klon.mitarbeiter_id == cloned_employee.id
    assert klon.mitarbeiter_id != employee.id
