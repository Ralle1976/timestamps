"""Minimale W3C WebAuthn / FIDO2 Verifikation (RFC 8949 CBOR + COSE + cryptography).

Keine externen Zusatzpakete noetig: nutzt ausschliesslich Python stdlib +
cryptography (ES256 / RS256 / EdDSA). Speichert und verarbeitet niemals
Biometriedaten — nur kryptografische oeffentliche Schluessel und Challenges.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import struct
from typing import Any, Iterable, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

ALG_ES256 = -7
ALG_RS256 = -257
ALG_EDDSA = -8
SUPPORTED_ALGS = (ALG_ES256, ALG_EDDSA, ALG_RS256)

_FLAG_UP = 0x01
_FLAG_UV = 0x04
_FLAG_AT = 0x40


class WebAuthnError(ValueError):
    """Fachlicher Prueffehler bei WebAuthn-Registrierung oder -Login."""


def b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64url_decode(val: str) -> bytes:
    if not isinstance(val, str) or not val:
        raise WebAuthnError("Base64url-Wert fehlt.")
    pad = "=" * (-len(val) % 4)
    try:
        return base64.urlsafe_b64decode(val + pad)
    except Exception as exc:
        raise WebAuthnError("Ungueltige Base64url-Kodierung.") from exc


def _cbor_uint(data: bytes, offset: int, add: int) -> Tuple[int, int]:
    if add < 24:
        return add, offset
    sizes = {24: (1, "!B"), 25: (2, "!H"), 26: (4, "!I"), 27: (8, "!Q")}
    if add not in sizes:
        raise WebAuthnError("Nicht unterstuetzte CBOR-Laengenkodierung.")
    length, fmt = sizes[add]
    if offset + length > len(data):
        raise WebAuthnError("CBOR-Daten abgeschnitten.")
    return struct.unpack(fmt, data[offset : offset + length])[0], offset + length


def cbor_decode_one(data: bytes, offset: int = 0) -> Tuple[Any, int]:
    """Dekodiert genau ein CBOR-Objekt und gibt (wert, neuer_offset) zurueck."""
    if offset >= len(data):
        raise WebAuthnError("CBOR-Daten unerwartet beendet.")
    initial = data[offset]
    major = initial >> 5
    add = initial & 0x1F
    offset += 1

    if major == 0:
        return _cbor_uint(data, offset, add)
    if major == 1:
        val, offset = _cbor_uint(data, offset, add)
        return -1 - val, offset
    if major == 2:
        length, offset = _cbor_uint(data, offset, add)
        end = offset + length
        if end > len(data):
            raise WebAuthnError("CBOR-Bytestring abgeschnitten.")
        return data[offset:end], end
    if major == 3:
        length, offset = _cbor_uint(data, offset, add)
        end = offset + length
        if end > len(data):
            raise WebAuthnError("CBOR-Textstring abgeschnitten.")
        try:
            return data[offset:end].decode("utf-8"), end
        except UnicodeDecodeError as exc:
            raise WebAuthnError("Ungueltiger UTF-8 CBOR-String.") from exc
    if major == 4:
        count, offset = _cbor_uint(data, offset, add)
        arr = []
        for _ in range(count):
            item, offset = cbor_decode_one(data, offset)
            arr.append(item)
        return arr, offset
    if major == 5:
        count, offset = _cbor_uint(data, offset, add)
        mapping: dict = {}
        for _ in range(count):
            key, offset = cbor_decode_one(data, offset)
            val, offset = cbor_decode_one(data, offset)
            mapping[key] = val
        return mapping, offset
    if major == 7:
        if add == 20:
            return False, offset
        if add == 21:
            return True, offset
        if add in (22, 23):
            return None, offset
    raise WebAuthnError(f"Nicht unterstuetzter CBOR-Typ ({major}/{add}).")


def cose_to_public_key(cose_key: dict) -> Tuple[Any, int, str]:
    """Konvertiert einen COSE-Key (RFC 8152) in (public_key, alg, spki_pem)."""
    if not isinstance(cose_key, dict):
        raise WebAuthnError("COSE-Schluessel muss ein CBOR-Objekt sein.")
    kty = cose_key.get(1)
    alg = cose_key.get(3)

    if kty == 2 and alg == ALG_ES256:
        if cose_key.get(-1) != 1:
            raise WebAuthnError("Nur P-256 fuer ES256 unterstuetzt.")
        x_bytes = cose_key.get(-2)
        y_bytes = cose_key.get(-3)
        if not isinstance(x_bytes, bytes) or not isinstance(y_bytes, bytes):
            raise WebAuthnError("EC-Koordinaten fehlen.")
        x = int.from_bytes(x_bytes, "big")
        y = int.from_bytes(y_bytes, "big")
        pub = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
    elif kty == 1 and alg == ALG_EDDSA:
        raw = cose_key.get(-2)
        if not isinstance(raw, bytes) or len(raw) != 32:
            raise WebAuthnError("Ed25519-Schluessel ungueltig.")
        pub = ed25519.Ed25519PublicKey.from_public_bytes(raw)
    elif kty == 3 and alg == ALG_RS256:
        n_bytes = cose_key.get(-1)
        e_bytes = cose_key.get(-2)
        if not isinstance(n_bytes, bytes) or not isinstance(e_bytes, bytes):
            raise WebAuthnError("RSA-Parameter fehlen.")
        n = int.from_bytes(n_bytes, "big")
        e = int.from_bytes(e_bytes, "big")
        pub = rsa.RSAPublicNumbers(e, n).public_key()
    else:
        raise WebAuthnError(f"Nicht unterstuetzter WebAuthn-Schluesseltyp (kty={kty}, alg={alg}).")

    pem = pub.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return pub, int(alg), pem


@dataclass
class VerifiedRegistration:
    credential_id: str
    public_key_pem: str
    alg: int
    sign_count: int
    user_verified: bool


@dataclass
class VerifiedAuthentication:
    new_sign_count: int
    user_verified: bool


def _verify_client_data(
    client_data_b64: str,
    expected_type: str,
    expected_challenge: str,
    allowed_origins: Iterable[str],
) -> bytes:
    raw = b64url_decode(client_data_b64)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise WebAuthnError("clientDataJSON ist kein gueltiges JSON.") from exc

    if parsed.get("type") != expected_type:
        raise WebAuthnError("Unerwarteter WebAuthn-Vorgangstyp.")
    got_challenge = parsed.get("challenge", "")
    if not isinstance(got_challenge, str) or not hmac.compare_digest(got_challenge, expected_challenge):
        raise WebAuthnError("WebAuthn-Challenge stimmt nicht ueberein oder ist abgelaufen.")

    origin = parsed.get("origin", "")
    normalized = {o.rstrip("/").lower() for o in allowed_origins if o}
    if not isinstance(origin, str) or origin.rstrip("/").lower() not in normalized:
        raise WebAuthnError("WebAuthn-Origin nicht erlaubt.")

    return raw


def _check_rp_and_flags(auth_data: bytes, expected_rp_id: str) -> Tuple[int, int]:
    if len(auth_data) < 37:
        raise WebAuthnError("authenticatorData zu kurz.")
    expected_hash = hashlib.sha256(expected_rp_id.encode("utf-8")).digest()
    if not hmac.compare_digest(auth_data[:32], expected_hash):
        raise WebAuthnError("WebAuthn RP-ID stimmt nicht ueberein.")
    flags = auth_data[32]
    if not (flags & _FLAG_UP):
        raise WebAuthnError("Nutzerpraesenz (UP) fehlt.")
    sign_count = struct.unpack("!I", auth_data[33:37])[0]
    return flags, sign_count


def verify_registration(
    *,
    client_data_b64: str,
    attestation_object_b64: str,
    raw_id_b64: str,
    expected_challenge: str,
    expected_rp_id: str,
    allowed_origins: Iterable[str],
) -> VerifiedRegistration:
    """Prueft navigator.credentials.create()-Antwort und extrahiert den Public Key."""
    _verify_client_data(
        client_data_b64,
        "webauthn.create",
        expected_challenge,
        allowed_origins,
    )
    att_bytes = b64url_decode(attestation_object_b64)
    att_obj, _ = cbor_decode_one(att_bytes, 0)
    if not isinstance(att_obj, dict) or not isinstance(att_obj.get("authData"), bytes):
        raise WebAuthnError("attestationObject enthaelt kein authData.")

    auth_data = att_obj["authData"]
    flags, sign_count = _check_rp_and_flags(auth_data, expected_rp_id)
    if not (flags & _FLAG_AT):
        raise WebAuthnError("Attested Credential Data fehlt bei Registrierung.")
    if len(auth_data) < 55:
        raise WebAuthnError("Attested Credential Data abgeschnitten.")

    # auth_data[37:53] = AAGUID (16 B)
    cred_id_len = struct.unpack("!H", auth_data[53:55])[0]
    cred_end = 55 + cred_id_len
    if cred_end > len(auth_data):
        raise WebAuthnError("Credential-ID Laenge ungueltig.")
    cred_id_bytes = auth_data[55:cred_end]
    if b64url_encode(cred_id_bytes) != raw_id_b64:
        raise WebAuthnError("Credential-ID stimmt nicht mit rawId ueberein.")

    cose_key, _ = cbor_decode_one(auth_data, cred_end)
    _, alg, pem = cose_to_public_key(cose_key)
    return VerifiedRegistration(
        credential_id=raw_id_b64,
        public_key_pem=pem,
        alg=alg,
        sign_count=sign_count,
        user_verified=bool(flags & _FLAG_UV),
    )


def verify_authentication(
    *,
    client_data_b64: str,
    authenticator_data_b64: str,
    signature_b64: str,
    public_key_pem: str,
    alg: int,
    stored_sign_count: int,
    expected_challenge: str,
    expected_rp_id: str,
    allowed_origins: Iterable[str],
) -> VerifiedAuthentication:
    """Prueft navigator.credentials.get()-Signatur gegen gespeicherten Public Key."""
    client_raw = _verify_client_data(
        client_data_b64,
        "webauthn.get",
        expected_challenge,
        allowed_origins,
    )
    auth_data = b64url_decode(authenticator_data_b64)
    flags, new_count = _check_rp_and_flags(auth_data, expected_rp_id)

    if (stored_sign_count > 0 or new_count > 0) and new_count <= stored_sign_count:
        raise WebAuthnError("Passkey-Signaturzaehler ruecklaeufig (moeglicher Klon).")

    signature = b64url_decode(signature_b64)
    signed_payload = auth_data + hashlib.sha256(client_raw).digest()
    pub = serialization.load_pem_public_key(public_key_pem.encode("ascii"))

    try:
        if alg == ALG_ES256 and isinstance(pub, ec.EllipticCurvePublicKey):
            pub.verify(signature, signed_payload, ec.ECDSA(hashes.SHA256()))
        elif alg == ALG_RS256 and isinstance(pub, rsa.RSAPublicKey):
            pub.verify(signature, signed_payload, padding.PKCS1v15(), hashes.SHA256())
        elif alg == ALG_EDDSA and isinstance(pub, ed25519.Ed25519PublicKey):
            pub.verify(signature, signed_payload)
        else:
            raise WebAuthnError("Algorithmus und Schluesseltyp passen nicht zusammen.")
    except InvalidSignature as exc:
        raise WebAuthnError("Passkey-Signatur ungueltig.") from exc

    return VerifiedAuthentication(
        new_sign_count=new_count,
        user_verified=bool(flags & _FLAG_UV),
    )
