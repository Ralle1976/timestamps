"""
Tests for export file storage location and permissions.

S8 regression: Personendaten-Exporte gehoeren NICHT nach /tmp (zwischen
Benutzern sichtbar, bei Reboot weg -> bricht die GoBD-Aufbewahrung).
"""
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.config import settings
from app.services.export_service import ExportService


def _make_job():
    return SimpleNamespace(tenant_id=uuid4(), export_typ="betriebspruefung")


@pytest.mark.asyncio
async def test_export_stored_under_configured_export_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path))
    service = ExportService(db=None)

    file_path = Path(await service._save_export_file(_make_job(), b"payload", ".csv"))

    assert file_path.is_file()
    assert file_path.read_bytes() == b"payload"
    assert tmp_path in file_path.parents
    assert "/tmp/exports" not in str(file_path).replace("\\", "/")


@pytest.mark.asyncio
async def test_export_path_is_tenant_separated(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path))
    service = ExportService(db=None)
    job = _make_job()

    file_path = Path(await service._save_export_file(job, b"payload", ".csv"))

    assert file_path.parent.name == str(job.tenant_id)
    assert file_path.suffix == ".csv"


@pytest.mark.asyncio
@pytest.mark.skipif(os.name != "posix", reason="permission bits are POSIX-only")
async def test_export_permissions_are_restrictive(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path))
    service = ExportService(db=None)

    file_path = Path(await service._save_export_file(_make_job(), b"payload", ".csv"))

    assert file_path.stat().st_mode & 0o777 == 0o600
    assert file_path.parent.stat().st_mode & 0o777 == 0o700
