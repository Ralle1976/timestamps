"""Kiosk terminal (MS 13): PIN, badge and tenant-wide login lock - pure logic.

No database, no FastAPI in here. The shared device proves who is standing at it
with a 4-digit PIN or a badge token; neither may ever be stored or logged in
plain text.

PIN: an HMAC-SHA-256 under a key derived from the JWT secret. A leaked database
alone therefore does not allow an offline run through the 10,000 combinations.
The hash is bound to tenant and employee, so the same PIN never collides inside
a tenant by construction and has to be checked there.

Badge: 24 random bytes (urlsafe, ~192 bit). Only the SHA-256 is stored; the plain
token is shown exactly once, when the badge is issued.

Login lock: the PIN alone names no employee, so a wrong PIN cannot be attributed
to any single access. Failed attempts are therefore counted per tenant: five in
a row pause the login for 60 seconds.
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from app.core.config import settings

PIN_KEY_INFO = b"timestamps/kiosk-pin/v1"
BADGE_QR_PREFIX = "ZR1:"

MAX_FEHLVERSUCHE = 5
SPERRDAUER = timedelta(seconds=60)


@dataclass(frozen=True)
class SperreZustand:
    """Counter and lock end of the tenant-wide kiosk login lock."""

    fehlversuche: int = 0
    gesperrt_bis: Optional[datetime] = None


def pin_zulaessig(pin: str) -> bool:
    """Exactly four ASCII digits; not all equal, no run up or down (1234, 9876)."""
    if len(pin) != 4 or not all("0" <= zeichen <= "9" for zeichen in pin):
        return False
    ziffern = [int(zeichen) for zeichen in pin]
    if len(set(ziffern)) == 1:
        return False
    schritte = {b - a for a, b in zip(ziffern, ziffern[1:])}
    return schritte != {1} and schritte != {-1}


def pin_key() -> bytes:
    return hmac.new(settings.JWT_SECRET.encode(), PIN_KEY_INFO, hashlib.sha256).digest()


def pin_hash(tenant_id: UUID, mitarbeiter_id: UUID, pin: str) -> str:
    return hmac.new(
        pin_key(), f"{tenant_id}:{mitarbeiter_id}:{pin}".encode(), hashlib.sha256
    ).hexdigest()


def pruefe_pin(
    gespeichert: Optional[str], tenant_id: UUID, mitarbeiter_id: UUID, pin: str
) -> bool:
    """Constant-time comparison; False when the access has no PIN at all."""
    if not gespeichert:
        return False
    return hmac.compare_digest(gespeichert, pin_hash(tenant_id, mitarbeiter_id, pin))


def neuer_badge_token() -> str:
    return secrets.token_urlsafe(24)


def badge_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def qr_inhalt(token: str) -> str:
    return BADGE_QR_PREFIX + token


def badge_token_aus_qr(inhalt: str) -> Optional[str]:
    """Accepts "ZR1:<token>" and the bare token; None for an empty scan."""
    if not inhalt:
        return None
    token = inhalt.strip()
    if token.startswith(BADGE_QR_PREFIX):
        token = token[len(BADGE_QR_PREFIX):]
    return token or None


def sperre_aktiv(zustand: SperreZustand, jetzt: datetime) -> bool:
    """The lock only counts while its end lies in the future."""
    return zustand.gesperrt_bis is not None and zustand.gesperrt_bis > jetzt


def werte_fehlversuch_aus(zustand: SperreZustand, jetzt: datetime) -> SperreZustand:
    """State after one more failed attempt.

    Never evaluated during an active lock (the caller answers 429 before that).
    An expired lock lets the counter restart at 1; reaching MAX_FEHLVERSUCHE
    locks until jetzt + SPERRDAUER. The UPSERT in KioskRepo expresses exactly
    these rules in SQL so that parallel attempts cannot get lost.
    """
    zaehler = 1 if zustand.gesperrt_bis is not None else zustand.fehlversuche + 1
    if zaehler >= MAX_FEHLVERSUCHE:
        return SperreZustand(zaehler, jetzt + SPERRDAUER)
    return SperreZustand(zaehler, None)


def werte_erfolg_aus() -> SperreZustand:
    """A successful login clears counter and lock."""
    return SperreZustand(0, None)
