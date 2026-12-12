"""
TimeStamps Backend - TenantSettings Repo
Reads and creates the one settings row per tenant (tenant_settings).
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantSettings


class TenantSettingsRepo:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, *, tenant_id: UUID) -> Optional[TenantSettings]:
        stmt = select(TenantSettings).where(TenantSettings.tenant_id == tenant_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create(self, *, tenant_id: UUID) -> TenantSettings:
        """The tenant's row; created (with the model defaults) and flushed
        when missing - not committed."""
        row = await self.get(tenant_id=tenant_id)
        if row is not None:
            return row
        row = TenantSettings(tenant_id=tenant_id)
        try:
            # savepoint: when a parallel first access wins the unique index,
            # the session stays usable for the second attempt - without it the
            # whole transaction would be aborted
            async with self.session.begin_nested():
                self.session.add(row)
                await self.session.flush()
        except IntegrityError:
            row = await self.get(tenant_id=tenant_id)
        return row
