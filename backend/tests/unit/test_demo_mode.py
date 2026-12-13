"""Unit tests for DEMO_MODE guardrails (SMTP block, password protection, 404 in prod)."""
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
