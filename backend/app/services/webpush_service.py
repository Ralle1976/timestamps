"""§12.1 Real VAPID Web-Push (RFC 8291/8292 via cryptography+httpx), Email Fallback & Live Alerts."""
from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urlparse

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
import httpx
import structlog

from app.core.config import settings
from app.core.ssrf import SSRFValidationError, validate_public_https_url
from app.services.email_service import EmailError, send_email

logger = structlog.get_logger()


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(val: str) -> bytes:
    pad = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode(val + pad)


def _load_vapid_private_key(pem_or_b64: str) -> ec.EllipticCurvePrivateKey:
    text = pem_or_b64.strip()
    if "BEGIN " in text:
        loaded = serialization.load_pem_private_key(text.encode("utf-8"), password=None)
        if not isinstance(loaded, ec.EllipticCurvePrivateKey):
            raise ValueError("VAPID_PRIVATE_KEY_NOT_EC")
        return loaded
    raw = _b64u_decode(text)
    if len(raw) == 32:
        return ec.derive_private_key(int.from_bytes(raw, "big"), ec.SECP256R1())
    loaded = serialization.load_der_private_key(raw, password=None)
    if not isinstance(loaded, ec.EllipticCurvePrivateKey):
        raise ValueError("VAPID_PRIVATE_KEY_NOT_EC")
    return loaded


def build_vapid_authorization(
    *,
    endpoint: str,
    private_key_str: str,
    public_key_b64: str,
    subject: str,
    ttl_seconds: int = 3600,
) -> str:
    """Sign RFC 8292 VAPID ES256 JWT without third-party pywebpush bloat."""
    parsed = urlparse(endpoint)
    aud = f"{parsed.scheme}://{parsed.netloc}"
    now = int(datetime.now(timezone.utc).timestamp())
    header = _b64u_encode(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = _b64u_encode(
        json.dumps({"aud": aud, "exp": now + ttl_seconds, "sub": subject}, separators=(",", ":")).encode()
    )
    signing_input = f"{header}.{claims}".encode("ascii")

    priv_key = _load_vapid_private_key(private_key_str)
    der_sig = priv_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r_int, s_int = decode_dss_signature(der_sig)
    raw_sig = r_int.to_bytes(32, "big") + s_int.to_bytes(32, "big")
    jwt_token = f"{header}.{claims}.{_b64u_encode(raw_sig)}"
    return f"vapid t={jwt_token}, k={public_key_b64}"


def encrypt_aes128gcm_payload(
    *,
    payload_bytes: bytes,
    subscriber_p256dh_b64: str,
    subscriber_auth_b64: str,
) -> bytes:
    """Encrypt Web-Push payload per RFC 8291 (aes128gcm content encoding)."""
    ua_pub_bytes = _b64u_decode(subscriber_p256dh_b64)
    ua_auth = _b64u_decode(subscriber_auth_b64)
    ua_pub_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub_bytes)

    as_priv = ec.generate_private_key(ec.SECP256R1())
    as_pub_bytes = as_priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    shared_secret = as_priv.exchange(ec.ECDH(), ua_pub_key)

    ikm = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=ua_auth,
        info=b"WebPush: info\x00" + ua_pub_bytes + as_pub_bytes,
    ).derive(shared_secret)

    salt = os.urandom(16)
    cek = HKDF(
        algorithm=hashes.SHA256(),
        length=16,
        salt=salt,
        info=b"Content-Encoding: aes128gcm\x00",
    ).derive(ikm)
    nonce = HKDF(
        algorithm=hashes.SHA256(),
        length=12,
        salt=salt,
        info=b"Content-Encoding: nonce\x00",
    ).derive(ikm)

    ciphertext = AESGCM(cek).encrypt(nonce, payload_bytes + b"\x02", None)
    rs_header = (4096).to_bytes(4, "big")
    keyid_len = bytes([len(as_pub_bytes)])
    return salt + rs_header + keyid_len + as_pub_bytes + ciphertext


@dataclass(frozen=True)
class LiveAlertItem:
    code: str
    severity: str
    elapsed_min: int
    threshold_min: int
    metadata: Dict[str, Any]


def compute_live_alerts(
    *,
    worked_today_min: int,
    target_today_min: int,
    open_punch_elapsed_min: Optional[int],
    notify_target_reached: bool,
    notify_arbzg_warning: bool,
    notify_forgot_clockout: bool,
    notify_forgot_clockout_hours: int = 11,
) -> List[LiveAlertItem]:
    """Compute §12.1 active alerts strictly with language-neutral keys (§12.5)."""
    alerts: List[LiveAlertItem] = []

    if notify_target_reached and target_today_min > 0 and worked_today_min >= target_today_min:
        alerts.append(
            LiveAlertItem(
                code="TARGET_REACHED",
                severity="INFO",
                elapsed_min=worked_today_min,
                threshold_min=target_today_min,
                metadata={"target_min": target_today_min},
            )
        )

    if notify_arbzg_warning:
        if worked_today_min >= 600:
            alerts.append(
                LiveAlertItem(
                    code="ARBZG_10H_EXCEEDED",
                    severity="RED",
                    elapsed_min=worked_today_min,
                    threshold_min=600,
                    metadata={"limit_min": 600},
                )
            )
        elif worked_today_min >= 585:  # 9h45m urgent
            alerts.append(
                LiveAlertItem(
                    code="ARBZG_9H45_URGENT",
                    severity="RED",
                    elapsed_min=worked_today_min,
                    threshold_min=600,
                    metadata={"remaining_min": max(0, 600 - worked_today_min)},
                )
            )
        elif worked_today_min >= 570:  # 9h30m advance warning
            alerts.append(
                LiveAlertItem(
                    code="ARBZG_9H30_WARN",
                    severity="YELLOW",
                    elapsed_min=worked_today_min,
                    threshold_min=600,
                    metadata={"remaining_min": max(0, 600 - worked_today_min)},
                )
            )

    forgot_threshold_min = max(1, notify_forgot_clockout_hours) * 60
    if notify_forgot_clockout and open_punch_elapsed_min is not None and open_punch_elapsed_min >= forgot_threshold_min:
        alerts.append(
            LiveAlertItem(
                code="FORGOT_CLOCKOUT",
                severity="YELLOW",
                elapsed_min=open_punch_elapsed_min,
                threshold_min=forgot_threshold_min,
                metadata={"threshold_hours": notify_forgot_clockout_hours},
            )
        )

    return alerts


async def dispatch_alert_with_fallback(
    *,
    subscriptions: Sequence[Any],
    user_email: Optional[str],
    alert_code: str,
    title: str,
    body: str,
    url_path: str = "/time-tracking",
) -> Dict[str, Any]:
    """Send real VAPID Web-Push when configured; fallback to E-Mail (suppressed in DEMO_MODE)."""
    push_sent = 0
    push_failed = 0
    pub_key = settings.VAPID_PUBLIC_KEY
    priv_key = settings.VAPID_PRIVATE_KEY

    if pub_key and priv_key and subscriptions:
        payload_bytes = json.dumps(
            {"code": alert_code, "title": title, "body": body, "url": url_path}
        ).encode("utf-8")
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
            for sub in subscriptions:
                try:
                    safe_endpoint = validate_public_https_url(
                        sub.endpoint,
                        resolve_dns=True,
                        allow_unresolvable_dns=False,
                    )
                except SSRFValidationError as exc:
                    push_failed += 1
                    logger.warning("webpush_ssrf_blocked", error=str(exc))
                    continue

                try:
                    auth_hdr = build_vapid_authorization(
                        endpoint=safe_endpoint,
                        private_key_str=priv_key,
                        public_key_b64=pub_key,
                        subject=settings.VAPID_SUBJECT,
                    )
                    encrypted = encrypt_aes128gcm_payload(
                        payload_bytes=payload_bytes,
                        subscriber_p256dh_b64=sub.p256dh,
                        subscriber_auth_b64=sub.auth,
                    )
                    resp = await client.post(
                        safe_endpoint,
                        content=encrypted,
                        headers={
                            "Authorization": auth_hdr,
                            "TTL": "1800",
                            "Content-Encoding": "aes128gcm",
                            "Content-Type": "application/octet-stream",
                        },
                    )
                    if 200 <= resp.status_code < 300:
                        push_sent += 1
                    else:
                        push_failed += 1
                except Exception as exc:
                    push_failed += 1
                    logger.warning("webpush_delivery_failed", error=str(exc))

    email_sent = False
    suppressed_in_demo = False
    if push_sent == 0 and user_email:
        if settings.DEMO_MODE:
            suppressed_in_demo = True
            logger.info("demo_email_fallback_suppressed", code=alert_code, to=user_email)
        else:
            try:
                await send_email(
                    to=user_email,
                    subject=f"[TimeStamps] {title}",
                    html_body=f"<p>{body}</p><p>Link: {settings.FRONTEND_URL}{url_path}</p>",
                    text_body=f"{body}\n{settings.FRONTEND_URL}{url_path}",
                )
                email_sent = True
            except EmailError as exc:
                logger.info("alert_email_fallback_unavailable", reason=str(exc))

    return {
        "code": alert_code,
        "push_sent": push_sent,
        "push_failed": push_failed,
        "email_sent": email_sent,
        "suppressed_in_demo": suppressed_in_demo,
        "in_app": True,
    }
