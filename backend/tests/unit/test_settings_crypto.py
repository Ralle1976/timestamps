"""Secrets from the settings page are stored encrypted with the server key
(SETTINGS_ENCRYPTION_KEY) - and never in plain text when the key is missing."""
import pytest
from cryptography.fernet import Fernet

from app.core import settings_crypto
from app.core.settings_crypto import (
    SecretEncryptionUnavailable,
    decrypt_secret,
    encrypt_secret,
    key_state,
)

# generated per run: test keys must not look like real ones in the repository
KEY = Fernet.generate_key().decode()
OTHER_KEY = Fernet.generate_key().decode()


def test_round_trip(monkeypatch):
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", KEY)

    token = encrypt_secret("App-Passwort geheim")

    assert "geheim" not in token
    assert decrypt_secret(token) == "App-Passwort geheim"


def test_without_key(monkeypatch):
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", None)

    with pytest.raises(SecretEncryptionUnavailable):
        encrypt_secret("geheim")
    assert decrypt_secret("irgendein-token") is None


def test_malformed_key(monkeypatch):
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", "zu-kurz")

    with pytest.raises(SecretEncryptionUnavailable):
        encrypt_secret("geheim")


def test_other_key_reads_as_no_password(monkeypatch):
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", KEY)
    token = encrypt_secret("geheim")

    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", OTHER_KEY)
    assert decrypt_secret(token) is None
    assert decrypt_secret("kein-fernet-token") is None


def test_tokens_differ(monkeypatch):
    # Fernet adds a random IV and timestamp: equal secrets are indistinguishable
    # in neither the database nor a backup
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", KEY)

    assert encrypt_secret("geheim") != encrypt_secret("geheim")


@pytest.mark.parametrize("schluessel, zustand", [(KEY, "ok"), (None, "fehlt"), ("zu-kurz", "ungueltig")])
def test_key_state(monkeypatch, schluessel, zustand):
    # reported at start-up: a key that does not fit reads every stored password as missing
    monkeypatch.setattr(settings_crypto.settings, "SETTINGS_ENCRYPTION_KEY", schluessel)

    assert key_state() == zustand
