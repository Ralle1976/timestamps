"""Unit-Tests fuer pure-Python W3C WebAuthn CBOR/COSE/ES256 Verifikation."""
import hashlib
import json
import struct

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from app.services.webauthn_crypto import (
    WebAuthnError,
    b64url_encode,
    verify_authentication,
    verify_registration,
)


def _cbor_uint(major: int, val: int) -> bytes:
    prefix = major << 5
    if val < 24:
        return bytes([prefix | val])
    if val < 256:
        return bytes([prefix | 24, val])
    return bytes([prefix | 25]) + struct.pack("!H", val)


def _cbor_int(val: int) -> bytes:
    if val >= 0:
        return _cbor_uint(0, val)
    return _cbor_uint(1, -1 - val)


def _cbor_bytes(b: bytes) -> bytes:
    return _cbor_uint(2, len(b)) + b


def _cbor_text(s: str) -> bytes:
    raw = s.encode("utf-8")
    return _cbor_uint(3, len(raw)) + raw


def _cbor_map(pairs: list) -> bytes:
    out = _cbor_uint(5, len(pairs))
    for k, v in pairs:
        out += k + v
    return out


def _build_es256_attestation(priv_key, rp_id: str, cred_id: bytes, challenge: str, origin: str, sign_count: int = 1):
    nums = priv_key.public_key().public_numbers()
    x_b = nums.x.to_bytes(32, "big")
    y_b = nums.y.to_bytes(32, "big")
    cose_bytes = _cbor_map([
        (_cbor_int(1), _cbor_int(2)),
        (_cbor_int(3), _cbor_int(-7)),
        (_cbor_int(-1), _cbor_int(1)),
        (_cbor_int(-2), _cbor_bytes(x_b)),
        (_cbor_int(-3), _cbor_bytes(y_b)),
    ])
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    flags = 0x01 | 0x04 | 0x40  # UP | UV | AT
    aaguid = b"\x00" * 16
    auth_data = rp_hash + bytes([flags]) + struct.pack("!I", sign_count) + aaguid + struct.pack("!H", len(cred_id)) + cred_id + cose_bytes
    att_obj = _cbor_map([
        (_cbor_text("fmt"), _cbor_text("none")),
        (_cbor_text("attStmt"), _cbor_map([])),
        (_cbor_text("authData"), _cbor_bytes(auth_data)),
    ])
    client_data = json.dumps({"type": "webauthn.create", "challenge": challenge, "origin": origin}).encode("utf-8")
    return b64url_encode(client_data), b64url_encode(att_obj), b64url_encode(cred_id)


def test_webauthn_registration_and_authentication_roundtrip():
    priv = ec.generate_private_key(ec.SECP256R1())
    rp_id = "zeit.example.com"
    origin = f"https://{rp_id}"
    challenge_reg = b64url_encode(b"reg-challenge-123456")
    cred_id = b"credential-id-xyz"

    cd_b64, att_b64, raw_b64 = _build_es256_attestation(priv, rp_id, cred_id, challenge_reg, origin, sign_count=1)
    reg = verify_registration(
        client_data_b64=cd_b64,
        attestation_object_b64=att_b64,
        raw_id_b64=raw_b64,
        expected_challenge=challenge_reg,
        expected_rp_id=rp_id,
        allowed_origins=[origin],
    )
    assert reg.credential_id == raw_b64
    assert reg.alg == -7
    assert reg.sign_count == 1
    assert reg.user_verified is True

    # Authenticate with incremented counter
    challenge_auth = b64url_encode(b"auth-challenge-7890")
    cd_auth = json.dumps({"type": "webauthn.get", "challenge": challenge_auth, "origin": origin}).encode("utf-8")
    auth_data = hashlib.sha256(rp_id.encode("utf-8")).digest() + bytes([0x05]) + struct.pack("!I", 2)
    sig = priv.sign(auth_data + hashlib.sha256(cd_auth).digest(), ec.ECDSA(hashes.SHA256()))

    res = verify_authentication(
        client_data_b64=b64url_encode(cd_auth),
        authenticator_data_b64=b64url_encode(auth_data),
        signature_b64=b64url_encode(sig),
        public_key_pem=reg.public_key_pem,
        alg=reg.alg,
        stored_sign_count=reg.sign_count,
        expected_challenge=challenge_auth,
        expected_rp_id=rp_id,
        allowed_origins=[origin],
    )
    assert res.new_sign_count == 2
    assert res.user_verified is True

    # Replay with stale counter is rejected
    with pytest.raises(WebAuthnError, match="ruecklaeufig"):
        verify_authentication(
            client_data_b64=b64url_encode(cd_auth),
            authenticator_data_b64=b64url_encode(auth_data),
            signature_b64=b64url_encode(sig),
            public_key_pem=reg.public_key_pem,
            alg=reg.alg,
            stored_sign_count=2,
            expected_challenge=challenge_auth,
            expected_rp_id=rp_id,
            allowed_origins=[origin],
        )


def test_webauthn_rejects_foreign_origin_and_rp_id():
    priv = ec.generate_private_key(ec.SECP256R1())
    challenge = b64url_encode(b"challenge-abc")
    cd_b64, att_b64, raw_b64 = _build_es256_attestation(
        priv, "evil.example", b"cred-1", challenge, "https://evil.example"
    )
    with pytest.raises(WebAuthnError, match="Origin"):
        verify_registration(
            client_data_b64=cd_b64,
            attestation_object_b64=att_b64,
            raw_id_b64=raw_b64,
            expected_challenge=challenge,
            expected_rp_id="zeit.example.com",
            allowed_origins=["https://zeit.example.com"],
        )
