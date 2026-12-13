"""Encryption for secrets that an admin enters on the settings page (the
SMTP password of the tenant).

Fernet (authenticated encryption) with a key that never leaves the server:
SETTINGS_ENCRYPTION_KEY in data/deploy.env. Without a usable key nothing is
encrypted - a plain text password in the database is not an option, so the
caller refuses the request instead (SecretEncryptionUnavailable). A stored
secret that cannot be decrypted any more (key changed) reads as "no password".
"""
from typing import Optional

import structlog
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = structlog.get_logger()


class SecretEncryptionUnavailable(RuntimeError):
    """No usable SETTINGS_ENCRYPTION_KEY - a secret cannot be stored."""


def _cipher() -> Fernet:
    key = settings.SETTINGS_ENCRYPTION_KEY
    try:
        if not key:
            raise ValueError("key is empty")
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        # ValueError: empty or malformed key. Never logged with the key itself.
        raise SecretEncryptionUnavailable("SETTINGS_ENCRYPTION_KEY is missing or malformed") from exc


def encrypt_secret(plain: str) -> str:
    """Fernet token for the given secret."""
    return _cipher().encrypt(plain.encode("utf-8")).decode("ascii")


def key_state() -> str:
    """'ok', 'fehlt' oder 'ungueltig' - fuer den Start des Servers: ein
    Schluessel, der nicht passt, liest jedes gespeicherte Passwort als fehlend."""
    try:
        _cipher()
    except SecretEncryptionUnavailable:
        return "fehlt" if not settings.SETTINGS_ENCRYPTION_KEY else "ungueltig"
    return "ok"


def decrypt_secret(token: str) -> Optional[str]:
    """The stored secret, or None when it cannot be decrypted."""
    try:
        return _cipher().decrypt(token.encode("ascii")).decode("utf-8")
    except (SecretEncryptionUnavailable, ValueError, InvalidToken) as exc:
        logger.error("settings_secret_not_decryptable", error=type(exc).__name__)
        return None
