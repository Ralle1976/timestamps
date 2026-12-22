"""
Fehlerkarte des Datenpannen-Registers: welche Antwort ein Service-Fehler bekommt.

Gilt für jede Route unter /data-breach, ob sie schreibt (data_breach.py) oder
liest (data_breach_abfragen.py). Der Service spricht in Fachfehlern; hier
bekommen sie ihren HTTP-Status, und alles andere rollt zurück, ohne Innereien
nach außen zu geben.
"""
from contextlib import asynccontextmanager
from typing import AsyncIterator

import structlog
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.data_breach_service import BreachNotFound, BreachStateError

logger = structlog.get_logger()

# Fachfehler des Services und ihr HTTP-Status
FACHFEHLER = {
    BreachStateError: status.HTTP_409_CONFLICT,
    BreachNotFound: status.HTTP_404_NOT_FOUND,
}


@asynccontextmanager
async def abgesichert(db: AsyncSession, *, aktion: str, fehler: str) -> AsyncIterator[None]:
    """Rollt bei jedem Fehler zurück und übersetzt ihn; HTTPException bleibt, wie sie ist.

    Unerwartete Fehler stehen im Server-Log, in der Antwort nur ihr fester Text.
    """
    try:
        yield
    except HTTPException:
        await db.rollback()
        raise
    except (BreachStateError, BreachNotFound) as exc:
        await db.rollback()
        raise HTTPException(status_code=FACHFEHLER[type(exc)], detail=str(exc)) from exc
    except Exception as exc:
        await db.rollback()
        logger.warning(aktion, error=str(exc))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=fehler) from exc
