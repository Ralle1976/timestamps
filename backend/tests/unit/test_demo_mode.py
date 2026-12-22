"""Unit tests for DEMO_MODE guardrails (SMTP block, password protection, 404 in prod)."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

from app.core.config import settings
from app.models.auth_schemas import ChangePasswordRequest, DemoLoginRequest
from app.services.email_service import send_email


@pytest.mark.asyncio
async def test_send_email_blocked_in_demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    with patch("app.services.email_service._smtp_send") as mock_smtp:
        await send_email(
            to="test@example.com",
            subject="Demo Test",
            html_body="<p>Hi</p>",
        )
        mock_smtp.assert_not_called()


def _dummy_request() -> Request:
    return Request(
        {"type": "http", "method": "POST", "path": "/", "headers": [], "client": ("127.0.0.1", 12345)}
    )


@pytest.mark.asyncio
async def test_demo_login_returns_404_when_demo_mode_disabled(monkeypatch):
    from app.routers.auth import demo_login

    monkeypatch.setattr(settings, "DEMO_MODE", False)
    req = _dummy_request()
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await demo_login(request=req, response=Response(), data=DemoLoginRequest(rolle="admin"), db=db)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_change_password_blocked_in_demo_mode(monkeypatch):
    from app.routers.auth import change_password

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    req = _dummy_request()
    current_user = MagicMock()
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await change_password(
            request=req,
            data=ChangePasswordRequest(old_password="oldpassword1", new_password="newpassword1"),
            current_user=current_user,
            db=db,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_mail_settings_test_returns_preview_in_demo_mode(monkeypatch):
    from app.routers.settings import mail_settings_test

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    req = _dummy_request()
    current_user = MagicMock()
    db = AsyncMock()
    resp = await mail_settings_test(
        request=req,
        current_user=current_user,
        tenant_id=uuid.uuid4(),
        db=db,
        data=None,
    )
    assert "Demo-Modus" in resp.message
    assert "deaktiviert" in resp.message


@pytest.mark.asyncio
async def test_password_reset_confirm_blocked_in_demo_mode(monkeypatch):
    from app.models.auth_schemas import PasswordResetConfirm
    from app.routers.password_reset import confirm_password_reset

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    req = _dummy_request()
    db = AsyncMock()
    with pytest.raises(HTTPException) as exc:
        await confirm_password_reset(
            request=req,
            data=PasswordResetConfirm(token="dummy-token-value", new_password="newpassword1"),
            db=db,
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_demo_status_reflects_setting(monkeypatch):
    from app.routers.auth import demo_status

    req = _dummy_request()
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    off_resp = await demo_status(request=req)
    assert off_resp.demo_mode is False

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    on_resp = await demo_status(request=req)
    assert on_resp.demo_mode is True
    assert on_resp.shared_tenant_slug == settings.DEMO_DEFAULT_TENANT_SLUG


def _demo_konto(email: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        email=email,
        vorname="Ralf",
        nachname="Mustermann",
        rolle="admin",
        tenant_id=uuid.uuid4(),
        kolonne_id=None,
        kolonne_mitgliedschaften=[],
        erfasst_eigene_zeit=False,
        erfassungsmodus="kommen_gehen",
        preferred_locale="de",
        token_version=1,
    )


@pytest.mark.asyncio
async def test_demo_login_shared_tenant_skips_sandbox_when_configured(monkeypatch):
    from app.routers.auth import demo_login

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "demo")
    monkeypatch.setattr(settings, "DEMO_DEFAULT_TENANT_SLUG", "suedwerk-technik-bau")
    monkeypatch.setattr(settings, "DEMO_AUTO_SANDBOX_ON_LOGIN", False)

    fake_emp = _demo_konto("admin@suedwerk.demo.timestamps.local")

    clone_mock = AsyncMock()
    find_mock = AsyncMock(return_value=fake_emp)
    monkeypatch.setattr("app.routers.auth.resolve_active_sandbox", AsyncMock(return_value=None))
    monkeypatch.setattr("app.routers.auth.clone_sandbox_from_template", clone_mock)
    monkeypatch.setattr("app.routers.auth._find_demo_mitarbeiter", find_mock)

    req = _dummy_request()
    resp = await demo_login(request=req, response=Response(), data=DemoLoginRequest(rolle="admin"), db=AsyncMock())
    clone_mock.assert_not_awaited()
    find_mock.assert_awaited_once()
    assert find_mock.await_args.kwargs["tenant_slug"] == "suedwerk-technik-bau"
    assert resp.user.email == "admin@suedwerk.demo.timestamps.local"


@pytest.mark.asyncio
async def test_demo_login_logs_sandbox_failure(monkeypatch):
    """The shared demo instead of the sandbox may stay; the reason must not
    vanish with it. On the rehearsal database the clone failed on every login
    (the role may not delete an expired sandbox) and no line said so."""
    from structlog.testing import capture_logs

    from app.routers.auth import demo_login

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "demo")
    monkeypatch.setattr(settings, "DEMO_DEFAULT_TENANT_SLUG", "mustermann-bau")
    shared = _demo_konto("admin@mustermann.demo.timestamps.local")

    monkeypatch.setattr("app.routers.auth.resolve_active_sandbox", AsyncMock(return_value=None))
    monkeypatch.setattr(
        "app.routers.auth.clone_sandbox_from_template",
        AsyncMock(side_effect=RuntimeError("permission denied for table audit_log")),
    )
    monkeypatch.setattr("app.routers.auth._find_demo_mitarbeiter", AsyncMock(return_value=shared))

    with capture_logs() as logs:
        resp = await demo_login(
            request=_dummy_request(),
            response=Response(),
            data=DemoLoginRequest(rolle="admin", sandbox=True),
            db=AsyncMock(),
        )

    # the shared demo instead of the sandbox ...
    assert resp.user.email == shared.email
    # ... and one line that says why
    assert [(e["log_level"], e["error"]) for e in logs if e["event"] == "demo_sandbox_not_created"] == [
        ("warning", "RuntimeError: permission denied for table audit_log")
    ]


def test_client_ip_key_uses_forwarded_only_from_trusted_proxy():
    from app.core.limiter import client_ip_key

    proxied_req = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/demo-sandbox",
            "client": ("172.18.0.5", 12345),
            "headers": [(b"x-forwarded-for", b"198.51.100.42, 172.18.0.5")],
        }
    )
    assert client_ip_key(proxied_req) == "198.51.100.42"

    untrusted_req = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/demo-sandbox",
            "client": ("203.0.113.9", 12345),
            "headers": [(b"x-forwarded-for", b"198.51.100.42")],
        }
    )
    assert client_ip_key(untrusted_req) == "203.0.113.9"
