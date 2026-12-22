"""The clone must survive a cleanup it is not allowed to do.

Rehearsal on a database with the hardened role: removing an expired sandbox
fails on ``DELETE FROM audit_log`` (no DELETE for ``timestamps_app``), and the
clone began with that cleanup. From the first expired sandbox on, every
sandbox login got the shared demo instead of a sandbox of its own.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from structlog.testing import capture_logs

import app.services.demo_sandbox_service as sandbox_service


@pytest.mark.asyncio
async def test_clone_continues_when_the_cleanup_fails(monkeypatch):
    monkeypatch.setattr(sandbox_service.settings, "DEMO_MODE", True)
    monkeypatch.setattr(sandbox_service.settings, "ENVIRONMENT", "demo")
    monkeypatch.setattr(
        sandbox_service,
        "cleanup_expired_sandboxes",
        AsyncMock(side_effect=RuntimeError("permission denied for table audit_log")),
    )
    template = SimpleNamespace(
        id=uuid4(), name="Mustermann Bau", slug="mustermann-bau", max_users=5, subscription_tier="pro"
    )
    sandbox = SimpleNamespace(id=uuid4())
    monkeypatch.setattr(
        sandbox_service, "_resolve_template", AsyncMock(return_value=(template, template.slug))
    )
    monkeypatch.setattr(sandbox_service, "_is_real_postgres_session", lambda db: True)
    monkeypatch.setattr(sandbox_service, "clone_sandbox_bulk_postgres", AsyncMock(return_value=sandbox))
    monkeypatch.setattr(sandbox_service, "apply_demo_tenant_rls", AsyncMock())
    monkeypatch.setattr(sandbox_service, "AuditRepo", lambda db: SimpleNamespace(log=AsyncMock()))
    db = AsyncMock()
    # no sandbox is active, and the new sandbox has no employee yet
    db.execute.side_effect = [
        SimpleNamespace(scalar=lambda: 0),
        SimpleNamespace(scalar_one_or_none=lambda: None),
    ]

    with capture_logs() as logs:
        cloned, _ = await sandbox_service.clone_sandbox_from_template(db)

    assert cloned is sandbox
    # the failed transaction is closed before the clone continues
    db.rollback.assert_awaited_once()
    meldungen = [e for e in logs if e["event"] == "demo_sandbox_cleanup_failed"]
    assert [(e["log_level"], e["error"]) for e in meldungen] == [
        ("warning", "permission denied for table audit_log")
    ]
