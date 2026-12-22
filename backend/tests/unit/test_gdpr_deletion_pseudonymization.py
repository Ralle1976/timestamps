"""Unit-Tests fuer GDPRDeletionService.execute_pseudonymization (#100).

Stellt sicher, dass neben mitarbeiter/zeiteintrag/antrag auch die Freitexte in
zeiteintrag.intern_notiz, urlaubskonten.notiz, konto_bewegungen.grund und
mitarbeiter_historie.grund mandantengefiltert bereinigt werden.
"""
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services.gdpr_deletion import GDPRDeletionService


@pytest.mark.asyncio
async def test_execute_pseudonymization_clears_konto_and_historie_freitexte(monkeypatch):
    tenant_id = uuid4()
    user_id = uuid4()
    monkeypatch.setattr(
        "app.services.gdpr_deletion.delete_mitarbeiter_foto_file",
        lambda _key: None,
    )

    executed: list[tuple[str, dict]] = []

    class _FakeDb:
        async def execute(self, stmt, params=None):
            executed.append((str(stmt), dict(params or {})))
            res = MagicMock()
            res.rowcount = 1
            return res

        async def commit(self):
            return None

    db = _FakeDb()
    db.commit = AsyncMock()
    service = GDPRDeletionService(db)  # type: ignore[arg-type]

    result = await service.execute_pseudonymization(user_id=user_id, tenant_id=tenant_id)

    sql_all = "\n".join(sql for sql, _ in executed)
    assert "intern_notiz = NULL" in sql_all
    assert "UPDATE urlaubskonten" in sql_all and "notiz = NULL" in sql_all
    assert "UPDATE konto_bewegungen" in sql_all and "grund = 'Gelöscht nach DSGVO Art. 17'" in sql_all
    assert "UPDATE mitarbeiter_historie" in sql_all and "grund = NULL" in sql_all

    for sql, params in executed:
        assert "tenant_id" in sql
        assert params.get("tenant_id") == str(tenant_id)

    assert "urlaubskonten" in result["tables_affected"]
    assert "konto_bewegungen" in result["tables_affected"]
    assert "mitarbeiter_historie" in result["tables_affected"]
    assert result["records_modified"]["urlaubskonten"] == 1
    assert result["records_modified"]["konto_bewegungen"] == 1
    assert result["records_modified"]["mitarbeiter_historie"] == 1
    db.commit.assert_awaited_once()
