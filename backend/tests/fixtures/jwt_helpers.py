"""JWT-Bauer fuer die Tests.

Ausgelagert aus tests/conftest.py, damit dort nur die Fixtures stehen.
Die Token-Fixtures dort sind duenn, die Payloads hier an einer Stelle.

Wichtig: exp/iat sind Epoch-Sekunden (int). python-jose erwartet das -
ein datetime-Objekt im Payload ergibt ein kaputtes Token.
"""
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from uuid import UUID

from jose import jwt

DEFAULT_EMAIL = "test@example.com"
AUDIENCE = "authenticated"


def payload(
    user_id: UUID,
    tenant_id: Optional[UUID] = None,
    email: str = DEFAULT_EMAIL,
    role: str = "authenticated",
    expires_in: timedelta = timedelta(hours=1),
) -> Dict:
    """JWT-Payload mit gueltigem Ablauf."""
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "aud": AUDIENCE,
        "exp": int((now + expires_in).timestamp()),
        "iat": int(now.timestamp()),
    }
    if tenant_id is not None:
        claims["tenant_id"] = str(tenant_id)
    return claims


def expired_payload(
    user_id: UUID,
    tenant_id: Optional[UUID] = None,
    email: str = DEFAULT_EMAIL,
) -> Dict:
    """JWT-Payload, eine Stunde abgelaufen."""
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "email": email,
        "role": "authenticated",
        "aud": AUDIENCE,
        "exp": int((now - timedelta(hours=1)).timestamp()),
        "iat": int((now - timedelta(hours=2)).timestamp()),
    }
    if tenant_id is not None:
        claims["tenant_id"] = str(tenant_id)
    return claims


def encode(claims: Dict, secret: str, algorithm: str) -> str:
    """Signiert einen Payload zu einem Token."""
    return jwt.encode(claims, secret, algorithm=algorithm)
