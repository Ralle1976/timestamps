"""
Unit-Tests: JArbSchG Tenant-Isolation (Cross-Tenant-IDOR-Schutz).

Jugendschutz-Daten (Geburtsdaten Minderjaehriger) duerfen nur innerhalb
des eigenen Mandanten lesbar/sehreibbar sein.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import uuid

import pytest

from app.exceptions import NotFoundError
from app.services.jarbschg_service import JArbSchGService


async def test_create_profile_fremder_mandant_not_found():
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    employee = uuid.uuid4()

    mock_db = AsyncMock()
    # Mitarbeiter existiert, gehoert aber Mandant B
    mock_db.get = AsyncMock(return_value=SimpleNamespace(tenant_id=tenant_b))
    service = JArbSchGService(mock_db)

    with pytest.raises(NotFoundError):
        await service.create_profile(
            tenant_id=tenant_a,
            employee_id=employee,
            geburtsdatum=date(2010, 1, 1),
        )


async def test_profil_query_filtert_tenant():
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)
    service = JArbSchGService(mock_db)

    await service.get_profile(uuid.uuid4(), tenant_id=uuid.uuid4())

    stmt = mock_db.execute.await_args.args[0]
    assert "tenant_id" in str(stmt)


async def test_violations_query_filtert_tenant():
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)
    service = JArbSchGService(mock_db)

    await service.get_violations(uuid.uuid4(), tenant_id=uuid.uuid4())

    stmt = mock_db.execute.await_args.args[0]
    assert "tenant_id" in str(stmt)


async def test_restrictions_query_filtert_tenant():
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)
    service = JArbSchGService(mock_db)

    await service.get_restrictions(uuid.uuid4(), tenant_id=uuid.uuid4())

    stmt = mock_db.execute.await_args.args[0]
    assert "tenant_id" in str(stmt)
