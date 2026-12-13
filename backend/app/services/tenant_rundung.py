"""Mandanten-Rundung als geteilte Funktion.

Der Stempel (clockin) und eine freigegebene Korrektur muessen dieselbe
Rundung anwenden - sonst traegt ein korrigierter Eintrag eine andere
Rundung als der urspruengliche Stempel desselben Mandanten.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.tenant import TenantSettings
from app.utils.rundung import RundungsTyp
import structlog

logger = structlog.get_logger()


async def lade_mandanten_rundung(db: AsyncSession, tenant_id: uuid.UUID) -> RundungsTyp:
    """Rundung aus tenant_settings, Fallback auf den Server-Default."""
    wert = (
        await db.execute(
            select(TenantSettings.rundung).where(TenantSettings.tenant_id == tenant_id)
        )
    ).scalar_one_or_none()
    try:
        return RundungsTyp(wert) if wert else RundungsTyp(settings.DEFAULT_RUNDUNG)
    except ValueError:
        logger.warning(
            "invalid_tenant_rounding", tenant_id=str(tenant_id), wert=str(wert)
        )
        return RundungsTyp(settings.DEFAULT_RUNDUNG)
