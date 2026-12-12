"""TOTP RFC-6238-Testvektoren + Verifikations-/Replay-Verhalten.

Der Seed "12345678901234567890" (20x "1") mit 8 Ziffern ist der offizielle
RFC-6238-Vektor; unsere Implementierung liefert 6 Ziffern, d. h. den
6-stelligen Suffix des Vektors (selber dyn_trunc-Wert mod 10^6).
"""
import base64
import hmac
import hashlib
import struct
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.services import totp as totp_modul

SEED = b"12345678901234567890"
# RFC 6238 Appendix B (SHA1, digits=8): (zeitpunkt_s, erwarteter_code)
VEKTOREN = [
    (59, "94287082"),
    (1111111109, "07081804"),
    (1111111111, "14050471"),
    (1234567890, "89005924"),
    (2000000000, "69279037"),
    (20000000000, "65353130"),
]


def _referenz_totp_8stellig(seed: bytes, zeitpunkt: int) -> str:
    """Unabhaengige RFC-Referenz (digits=8) zum Beweis unserer Implementierung."""
    counter = struct.pack(">Q", zeitpunkt // 30)
    digest = hmac.new(seed, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    truncated = (
        ((digest[offset] & 0x7F) << 24)
        | (digest[offset + 1] << 16)
        | (digest[offset + 2] << 8)
        | digest[offset + 3]
    )
    return str(truncated % (10 ** 8)).zfill(8)


@pytest.mark.parametrize("zeitpunkt,erwartet_8", VEKTOREN)
def test_rfc6238_vektoren(zeitpunkt, erwartet_8):
    assert _referenz_totp_8stellig(SEED, zeitpunkt) == erwartet_8
    secret = base64.b32encode(SEED).decode().rstrip("=")
    assert totp_modul.code_fuer_zeitpunkt(secret, zeitpunkt) == erwartet_8[-6:]


def test_generiere_secret_format():
    secret = totp_modul.generiere_secret()
    assert "=" not in secret  # kein Padding
    base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8))
    assert totp_modul.generiere_secret() != secret


def test_provisioning_uri():
    uri = totp_modul.provisioning_uri(
        "JBSWY3DPEHPK3PXP", "max@musterbau.de", "TimeStamps"
    )
    assert uri.startswith("otpauth://totp/TimeStamps%3A")
    assert "secret=JBSWY3DPEHPK3PXP" in uri
    assert "issuer=TimeStamps" in uri
    assert "digits=6" in uri and "period=30" in uri


def test_verifiziere_fenster():
    secret = base64.b32encode(SEED).decode().rstrip("=")
    t = 2000000000  # positiv und weit genug von Schritt 0 entfernt
    code_aktuell = totp_modul.code_fuer_zeitpunkt(secret, t)
    code_davor = totp_modul.code_fuer_zeitpunkt(secret, t - 30)
    code_danach = totp_modul.code_fuer_zeitpunkt(secret, t + 30)
    # ±1 Schritt akzeptiert, ±2 abgelehnt
    assert totp_modul.verifiziere(secret, code_davor, t).gueltig
    assert totp_modul.verifiziere(secret, code_danach, t).gueltig
    assert not totp_modul.verifiziere(
        secret, totp_modul.code_fuer_zeitpunkt(secret, t - 90), t
    ).gueltig
    assert not totp_modul.verifiziere(secret, "000000", t).gueltig
    assert not totp_modul.verifiziere(secret, "abc", t).gueltig


def test_verifiziere_replay_schutz():
    secret = base64.b32encode(SEED).decode().rstrip("=")
    t = 59
    erster = totp_modul.verifiziere(secret, totp_modul.code_fuer_zeitpunkt(secret, t), t)
    assert erster.gueltig
    zweiter = totp_modul.verifiziere(
        secret, totp_modul.code_fuer_zeitpunkt(secret, t), t,
        letzter_step=erster.step,
    )
    assert not zweiter.gueltig


def test_verifiziere_fuehrende_null_code():
    secret = base64.b32encode(SEED).decode().rstrip("=")
    # Code mit fuehrender 0: verifiziere prueft String (nicht int-Vergleich)
    t = 1111111109
    assert totp_modul.code_fuer_zeitpunkt(secret, t) == "081804"
    assert totp_modul.verifiziere(secret, "081804", t).gueltig
