"""
TimeStamps Backend - Planung: reference checks (MS 9)

Every id in a request body must belong to the caller's tenant. A foreign
id is answered like an unknown one (422), so the API never confirms that
another tenant owns such an object.
"""
from typing import Awaitable, Callable, Optional, TypeVar

from app.services.planung_fehler import Ungueltig

T = TypeVar("T")


async def lade_referenz(laden: Callable[[], Awaitable[Optional[T]]], *, feld: str) -> T:
    """Runs the tenant-filtered getter or raises the 422 for a missing/foreign id."""
    objekt = await laden()
    if objekt is None:
        raise Ungueltig(f"{feld} verweist auf kein Objekt dieses Mandanten")
    return objekt
