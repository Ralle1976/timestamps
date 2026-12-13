"""RFC 6238 TOTP (zeitbasierte Einmalpasswoerter) - reine Funktionen.

Bewusst ohne pyotp-Abhaengigkeit: der Algorithmus sind ~30 Zeilen Stdlib
(HMAC-SHA1 ueber Base32-Secret), Korrektheit ist ueber die offiziellen
RFC-6238-Testvektoren (SHA1) in tests/unit/test_totp_rfc6238.py bewiesen.
"""
import base64
import hashlib
import hmac
import secrets
import struct
from dataclasses import dataclass
from urllib.parse import quote

SCHRITTWEITE = 30  # RFC 6238: 30-Sekunden-Zeitschritte
CODE_LAENGE = 6  # 6-stellige Codes (Authenticator-App-Standard)


@dataclass(frozen=True)
class TotpVerifikation:
    """Ergebnis einer Verifikation; Treffer-Step dient dem Replay-Schutz."""
    gueltig: bool
    step: int = -1


def generiere_secret() -> str:
    """20 zufaellige Bytes als Base32 ohne Padding."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _b32_decode(secret: str) -> bytes:
    """Base32-Secret (mit oder ohne Padding) -> Bytes."""
    normalisiert = secret.strip().replace(" ", "").upper()
    padding = "=" * (-len(normalisiert) % 8)
    return base64.b32decode(normalisiert + padding)


def _hotp(key: bytes, counter: int) -> str:
    """RFC 4226 HOTP: HMAC-SHA1 + dynamische Truncation."""
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    truncated = (
        (mac[offset] & 0x7F) << 24
        | mac[offset + 1] << 16
        | mac[offset + 2] << 8
        | mac[offset + 3]
    )
    return str(truncated % (10 ** CODE_LAENGE)).zfill(CODE_LAENGE)


def code_fuer_zeitpunkt(secret: str, zeitpunkt: float) -> str:
    """Der 6-stellige TOTP-Code zum Zeitpunkt (Unix-Sekunden)."""
    return _hotp(_b32_decode(secret), int(zeitpunkt) // SCHRITTWEITE)


def verifiziere(
    secret: str,
    code: str,
    zeitpunkt: float,
    fenster: int = 1,
    letzter_step: int | None = None,
) -> TotpVerifikation:
    """Prueft einen Code im +-fenster-Zeitschritten um `zeitpunkt`.

    Liefert den Treffer-Step zurueck, damit der Aufrufer ihn als
    last_used_step speichert und denselben Step spaeter ablehnt
    (Replay-Schutz). Code muss genau CODE_LAENGE Ziffern sein.
    """
    code = (code or "").strip()
    if not code.isdigit() or len(code) != CODE_LAENGE:
        return TotpVerifikation(gueltig=False)
    basis_step = int(zeitpunkt) // SCHRITTWEITE
    key = _b32_decode(secret)
    for delta in range(-fenster, fenster + 1):
        step = basis_step + delta
        if letzter_step is not None and step <= letzter_step:
            continue
        if hmac.compare_digest(_hotp(key, step), code):
            return TotpVerifikation(gueltig=True, step=step)
    return TotpVerifikation(gueltig=False)


def provisioning_uri(secret: str, name: str, issuer: str) -> str:
    """otpauth://-URI fuer Authenticator-Apps (Google/Microsoft/Aegis)."""
    label = quote(f"{issuer}:{name}")
    params = (
        f"secret={secret}&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={CODE_LAENGE}&period={SCHRITTWEITE}"
    )
    return f"otpauth://totp/{label}?{params}"
