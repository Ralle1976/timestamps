"""Unit tests for pruefe_urlaubskontingent (GitHub #114).

Verifies that vacation requests are rejected when no vacation account exists
for the requested year. Previously, missing accounts meant unlimited vacation.
"""
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.services.antrag_service import pruefe_urlaubskontingent


TENANT = uuid4()
USER_ID = uuid4()


class _MockDb:
    def __init__(self):
        self.execute = AsyncMock()


class _MockKonto:
    def __init__(self, jahr):
        self.jahr = jahr


@pytest.mark.asyncio
async def test_pruefe_urlaubskontingent_kein_konto_lehnt_ab():
    """No vacation account for the year -> 400 error (GitHub #114)."""
    db = _MockDb()
    
    # Mock the service to return None (no account)
    import app.services.urlaubskonto_service as svc
    original_holen = svc.konto_holen
    
    async def mock_konto_holen(db, tenant_id, user_id, jahr):
        return None
    
    svc.konto_holen = mock_konto_holen
    
    try:
        with pytest.raises(HTTPException) as exc_info:
            await pruefe_urlaubskontingent(
                db,
                TENANT,
                USER_ID,
                {2026: Decimal("5")},  # 5 days requested for 2026
            )
        
        assert exc_info.value.status_code == 400
        assert "Kein Urlaubskonto für Jahr 2026" in exc_info.value.detail
    finally:
        svc.konto_holen = original_holen


@pytest.mark.asyncio
async def test_pruefe_urlaubskontingent_mit_konto_prüft_kontingent():
    """With account -> checks remaining quota."""
    db = _MockDb()
    
    import app.services.urlaubskonto_service as svc
    original_holen = svc.konto_holen
    original_stand = svc.konto_stand
    
    async def mock_konto_holen(db, tenant_id, user_id, jahr):
        return _MockKonto(jahr)
    
    async def mock_konto_stand(db, tenant_id, konto):
        return {"verbleibend_tage": 3.0}  # Only 3 days remaining
    
    svc.konto_holen = mock_konto_holen
    svc.konto_stand = mock_konto_stand
    
    try:
        with pytest.raises(HTTPException) as exc_info:
            await pruefe_urlaubskontingent(
                db,
                TENANT,
                USER_ID,
                {2026: Decimal("5")},  # 5 days requested, only 3 available
            )
        
        assert exc_info.value.status_code == 400
        assert "Nicht genügend Resturlaub" in exc_info.value.detail
        assert "angefragt 5" in exc_info.value.detail
        assert "verfügbar 3" in exc_info.value.detail
    finally:
        svc.konto_holen = original_holen
        svc.konto_stand = original_stand


@pytest.mark.asyncio
async def test_pruefe_urlaubskontingent_mit_konto_ausreichend_kontingent():
    """With account and sufficient quota -> passes."""
    db = _MockDb()
    
    import app.services.urlaubskonto_service as svc
    original_holen = svc.konto_holen
    original_stand = svc.konto_stand
    
    async def mock_konto_holen(db, tenant_id, user_id, jahr):
        return _MockKonto(jahr)
    
    async def mock_konto_stand(db, tenant_id, konto):
        return {"verbleibend_tage": 10.0}  # 10 days available
    
    svc.konto_holen = mock_konto_holen
    svc.konto_stand = mock_konto_stand
    
    try:
        # Should not raise
        await pruefe_urlaubskontingent(
            db,
            TENANT,
            USER_ID,
            {2026: Decimal("5")},  # 5 days requested, 10 available
        )
    finally:
        svc.konto_holen = original_holen
        svc.konto_stand = original_stand


@pytest.mark.asyncio
async def test_pruefe_urlaubskontingent_ignore_netto_0_oder_negativ():
    """Days <= 0 are skipped (no check needed)."""
    db = _MockDb()
    
    import app.services.urlaubskonto_service as svc
    original_holen = svc.konto_holen
    
    svc.konto_holen = AsyncMock(return_value=None)
    
    try:
        # Should not raise and not call konto_holen for 0 or negative days
        await pruefe_urlaubskontingent(
            db,
            TENANT,
            USER_ID,
            {2026: Decimal("0"), 2025: Decimal("-1")},
        )
        
        # konto_holen should not have been called
        svc.konto_holen.assert_not_called()
    finally:
        svc.konto_holen = original_holen


@pytest.mark.asyncio
async def test_pruefe_urlaubskontingent_multiples_jahre():
    """Multiple years - each year checked independently."""
    db = _MockDb()
    
    import app.services.urlaubskonto_service as svc
    original_holen = svc.konto_holen
    original_stand = svc.konto_stand
    
    call_count = {"holen": 0, "stand": 0}
    
    async def mock_konto_holen(db, tenant_id, user_id, jahr):
        call_count["holen"] += 1
        if jahr == 2026:
            return _MockKonto(jahr)
        return None  # No account for 2027
    
    async def mock_konto_stand(db, tenant_id, konto):
        call_count["stand"] += 1
        return {"verbleibend_tage": 5.0}
    
    svc.konto_holen = mock_konto_holen
    svc.konto_stand = mock_konto_stand
    
    try:
        with pytest.raises(HTTPException) as exc_info:
            await pruefe_urlaubskontingent(
                db,
                TENANT,
                USER_ID,
                {2026: Decimal("3"), 2027: Decimal("2")},  # 2027 has no account
            )
        
        assert exc_info.value.status_code == 400
        assert "Kein Urlaubskonto für Jahr 2027" in exc_info.value.detail
        assert call_count["holen"] == 2  # Both years checked
        assert call_count["stand"] == 1  # Only 2026 checked
    finally:
        svc.konto_holen = original_holen
        svc.konto_stand = original_stand