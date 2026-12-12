"""Kiosk terminal (MS 13): the short-lived kiosk token and its dependency.

The shared device has no user login. After the PIN/badge check the terminal
gets a JWT of type "kiosk" that lives five minutes and names exactly one
employee. It is not an access token: the auth middleware and every regular
dependency reject it, and it opens nothing but the kiosk routes.
"""
from datetime import timedelta
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, verify_token
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.repositories.kiosk_repo import KioskRepo

KIOSK_TOKEN_TYP = "kiosk"
KIOSK_TOKEN_LAUFZEIT = timedelta(minutes=5)
KIOSK_TOKEN_EXPIRES_IN = int(KIOSK_TOKEN_LAUFZEIT.total_seconds())

KIOSK_NICHT_ANGEMELDET = (
    "Kiosk-Sitzung ungültig oder abgelaufen. Bitte mit PIN oder Badge neu anmelden."
)

# auto_error=False: a missing header must be the same 401 as a bad token,
# not the 403 "Not authenticated" of HTTPBearer.
kiosk_bearer = HTTPBearer(auto_error=False)


def kiosk_token_erstellen(mitarbeiter: Mitarbeiter) -> str:
    return create_access_token(
        {
            "sub": str(mitarbeiter.id),
            "tenant_id": str(mitarbeiter.tenant_id),
            "type": KIOSK_TOKEN_TYP,
        },
        expires_delta=KIOSK_TOKEN_LAUFZEIT,
    )


def _nicht_angemeldet() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"message": KIOSK_NICHT_ANGEMELDET},
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_kiosk_session(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(kiosk_bearer),
    db: AsyncSession = Depends(get_db),
) -> Mitarbeiter:
    """Employee of a valid kiosk token; the row is reloaded on every request."""
    if credentials is None:
        raise _nicht_angemeldet()
    payload = verify_token(credentials.credentials, expected_type=KIOSK_TOKEN_TYP)
    if not payload:
        raise _nicht_angemeldet()
    try:
        mitarbeiter_id = UUID(str(payload.get("sub")))
        tenant_id = UUID(str(payload.get("tenant_id")))
    except ValueError:
        raise _nicht_angemeldet()

    repo = KioskRepo(db)
    mitarbeiter = await repo.get_mitarbeiter(tenant_id=tenant_id, mitarbeiter_id=mitarbeiter_id)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise _nicht_angemeldet()
    return mitarbeiter
