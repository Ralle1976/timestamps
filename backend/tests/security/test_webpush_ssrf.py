"""Security tests for Web-Push SSRF protection (subscribe + dispatch).

Sibling finding of #52: prevents server-side request forgery via malicious
Web-Push subscription endpoints (private/loopback/link-local/multicast IPs,
internal hostnames, non-HTTPS schemes, userinfo, non-standard ports, wildcard DNS
such as *.nip.io / localtest.me) while allowing legitimate push endpoints.
"""
from __future__ import annotations

import base64
import socket
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import notifications as notif_router
from app.services import webpush_service
from app.services.auth_service import build_token_pair


def _notifications_client(monkeypatch):
    limiter.reset()
    uid = uuid4()
    tid = uuid4()
    konto = SimpleNamespace(
        user_id=uid,
        tenant_id=tid,
        email="push@demo.local",
        role="mitarbeiter",
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email="push@demo.local",
            rolle="mitarbeiter",
            is_active=True,
        ),
    )

    db = AsyncMock()
    db.execute = AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None))
    db.add = MagicMock(side_effect=lambda obj: setattr(obj, "id", uuid4()))
    db.commit = AsyncMock()

    mini = FastAPI()
    mini.state.limiter = limiter
    mini.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    mini.middleware("http")(tenant_context_middleware)
    mini.include_router(notif_router.router, prefix="/api/v1")

    async def _db():
        yield db

    mini.dependency_overrides[get_db] = _db
    mini.dependency_overrides[get_current_user] = lambda: konto

    token = build_token_pair(
        SimpleNamespace(
            id=uid,
            tenant_id=tid,
            email="push@demo.local",
            rolle="mitarbeiter",
            token_version=0,
        )
    )["access_token"]
    return TestClient(mini, headers={"Authorization": f"Bearer {token}"}), db


@pytest.mark.security
@pytest.mark.parametrize(
    "bad_endpoint",
    [
        "http://fcm.googleapis.com/fcm/send/token1",
        "file:///etc/passwd",
        "ftp://updates.push.services.mozilla.com/wpush/v2/test",
        "javascript:alert(1)",
        "https://fcm.googleapis.com@127.0.0.1/push",
        "https://user:pw" + "@" + "updates.push.services.mozilla.com/wpush/v2/test",
        "https://fcm.googleapis.com:6379/push",
        "https://127.0.0.1/push",
        "https://[::1]/push",
        "https://[::ffff:127.0.0.1]/push",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::ffff:169.254.169.254]/latest/meta-data/",
        "https://10.0.0.1/internal",
        "https://172.16.0.5/internal",
        "https://192.168.1.1/internal",
        "https://0.0.0.0/push",
        "https://224.0.0.1/push",
        "https://localhost/push",
        "https://redis/push",
        "https://postgres.internal/push",
        "https://service.local/push",
        "https://gateway.lan/push",
        "https://127.0.0.1.nip.io/push",
        "https://10.0.0.1.nip.io/push",
        "https://169.254.169.254.nip.io/push",
        "https://localtest.me/push",
    ],
)
def test_push_subscribe_blocks_ssrf_targets(monkeypatch, bad_endpoint):
    # Even if DNS is mocked as returning private IPs for wildcard domains or offline
    def _mock_getaddrinfo(host, port, type=0):
        if "nip.io" in host or host == "localtest.me":
            ip = "10.0.0.1" if "10.0.0.1" in host else ("169.254.169.254" if "169.254.169.254" in host else "127.0.0.1")
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]
        raise socket.gaierror("offline")

    monkeypatch.setattr(socket, "getaddrinfo", _mock_getaddrinfo)
    client, db = _notifications_client(monkeypatch)
    with client:
        resp = client.post(
            "/api/v1/notifications/push-subscribe",
            json={
                "endpoint": bad_endpoint,
                "p256dh": "B" * 32,
                "auth": "A" * 16,
            },
        )
    assert resp.status_code in (400, 422), f"Expected reject for {bad_endpoint}, got {resp.status_code}"
    db.add.assert_not_called()
    db.commit.assert_not_awaited()


@pytest.mark.security
@pytest.mark.parametrize(
    "good_endpoint",
    [
        "https://fcm.googleapis.com/fcm/send/abc123",
        "https://updates.push.services.mozilla.com/wpush/v2/test-sub",
        "https://web.push.apple.com/Q1234567890",
        "https://wns2-bl2p.notify.windows.com/w/?token=xyz",
    ],
)
def test_push_subscribe_allows_legitimate_push_hosts(monkeypatch, good_endpoint):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("142.250.185.106", 443))],
    )
    client, db = _notifications_client(monkeypatch)
    with client:
        resp = client.post(
            "/api/v1/notifications/push-subscribe",
            json={
                "endpoint": good_endpoint,
                "p256dh": "B" * 32,
                "auth": "A" * 16,
            },
        )
    assert resp.status_code == 201, resp.text
    db.add.assert_called_once()
    db.commit.assert_awaited_once()


def _vapid_and_sub_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    pub_raw = priv.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    priv_raw = priv.private_numbers().private_value.to_bytes(32, "big")
    priv_b64 = base64.urlsafe_b64encode(priv_raw).rstrip(b"=").decode()
    pub_b64 = base64.urlsafe_b64encode(pub_raw).rstrip(b"=").decode()

    ua_priv = ec.generate_private_key(ec.SECP256R1())
    ua_pub = base64.urlsafe_b64encode(
        ua_priv.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
    ).rstrip(b"=").decode()
    ua_auth = base64.urlsafe_b64encode(b"1234567890abcdef").rstrip(b"=").decode()
    return priv_b64, pub_b64, ua_pub, ua_auth


@pytest.mark.security
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "malicious_endpoint, resolved_ip",
    [
        ("http://127.0.0.1/push", None),
        ("https://169.254.169.254/latest/meta-data/", None),
        ("https://127.0.0.1.nip.io/push", "127.0.0.1"),
        ("https://10.0.0.1.nip.io/push", "10.0.0.1"),
        ("https://localtest.me/push", "127.0.0.1"),
        ("https://rebind.example.com/push", "192.168.0.10"),
        ("https://unresolvable.example.invalid/push", "GAIERROR"),
    ],
)
async def test_webpush_dispatch_blocks_ssrf_without_http_request(
    monkeypatch, malicious_endpoint, resolved_ip
):
    priv_b64, pub_b64, ua_pub, ua_auth = _vapid_and_sub_keys()
    monkeypatch.setattr(webpush_service.settings, "VAPID_PRIVATE_KEY", priv_b64)
    monkeypatch.setattr(webpush_service.settings, "VAPID_PUBLIC_KEY", pub_b64)
    monkeypatch.setattr(webpush_service.settings, "DEMO_MODE", True)

    def _mock_getaddrinfo(host, port, type=0):
        if resolved_ip == "GAIERROR":
            raise socket.gaierror("Name or service not known")
        if resolved_ip:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (resolved_ip, 443))]
        raise AssertionError("Should be blocked before DNS resolution")

    monkeypatch.setattr(socket, "getaddrinfo", _mock_getaddrinfo)

    post_mock = AsyncMock()
    fake_client = AsyncMock()
    fake_client.post = post_mock
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(webpush_service.httpx, "AsyncClient", lambda **kw: fake_client)

    sub = SimpleNamespace(endpoint=malicious_endpoint, p256dh=ua_pub, auth=ua_auth)
    res = await webpush_service.dispatch_alert_with_fallback(
        subscriptions=[sub],
        user_email=None,
        alert_code="TEST",
        title="Test",
        body="Body",
    )
    assert res["push_sent"] == 0
    assert res["push_failed"] == 1
    post_mock.assert_not_awaited()


@pytest.mark.security
@pytest.mark.asyncio
async def test_webpush_dispatch_allows_public_push_endpoint_with_no_redirects(monkeypatch):
    priv_b64, pub_b64, ua_pub, ua_auth = _vapid_and_sub_keys()
    monkeypatch.setattr(webpush_service.settings, "VAPID_PRIVATE_KEY", priv_b64)
    monkeypatch.setattr(webpush_service.settings, "VAPID_PUBLIC_KEY", pub_b64)
    monkeypatch.setattr(webpush_service.settings, "DEMO_MODE", True)

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("142.250.185.106", 443))],
    )

    client_kwargs = {}
    post_mock = AsyncMock(return_value=SimpleNamespace(status_code=201))
    fake_client = AsyncMock()
    fake_client.post = post_mock
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=False)

    def _make_client(**kw):
        client_kwargs.update(kw)
        return fake_client

    monkeypatch.setattr(webpush_service.httpx, "AsyncClient", _make_client)

    sub = SimpleNamespace(
        endpoint="https://fcm.googleapis.com/fcm/send/legit-token",
        p256dh=ua_pub,
        auth=ua_auth,
    )
    res = await webpush_service.dispatch_alert_with_fallback(
        subscriptions=[sub],
        user_email=None,
        alert_code="TEST",
        title="Test",
        body="Body",
    )
    assert res["push_sent"] == 1
    assert res["push_failed"] == 0
    assert client_kwargs.get("follow_redirects") is False
    post_mock.assert_awaited_once()
