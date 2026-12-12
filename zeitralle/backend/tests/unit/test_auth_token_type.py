"""Only access tokens may authenticate a request.

Refresh tokens are signed with the same key and carry the same sub claim
(mitarbeiter.id) but live 7 days. Before the type check,
AuthService.decode_token accepted them as Bearer credentials, so a stolen
refresh token was a long-lived access token and logout/password-change
revocation did not apply.
"""
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.auth import AuthError, AuthService
from app.core.config import settings
from app.core.security import create_tokens_for_user

USER_ID = "12345678-1234-1234-1234-123456789012"
TENANT_ID = "87654321-4321-4321-4321-210987654321"


def _pair():
    return create_tokens_for_user(
        user_id=USER_ID,
        tenant_id=TENANT_ID,
        email="test@example.com",
        role="mitarbeiter",
        token_version=0,
    )


def test_access_token_is_accepted():
    payload = AuthService.decode_token(_pair()["access_token"])
    assert str(payload.auth_user_id) == USER_ID
    assert str(payload.tenant_id) == TENANT_ID


def test_refresh_token_is_not_accepted_as_bearer():
    with pytest.raises(AuthError):
        AuthService.decode_token(_pair()["refresh_token"])


def test_password_reset_token_is_not_accepted_as_bearer():
    """Even with a UUID subject a non-access type must not authenticate."""
    from app.core.security import create_access_token

    token = create_access_token(data={"sub": USER_ID, "type": "password_reset"})
    with pytest.raises(AuthError):
        AuthService.decode_token(token)


def test_legacy_supabase_token_without_type_still_works():
    """Legacy Supabase access tokens have no type claim; rejecting them
    would lock out every existing session."""
    claims = {
        "sub": USER_ID,
        "tenant_id": TENANT_ID,
        "email": "test@example.com",
        "aud": "authenticated",
        "iss": settings.JWT_ISSUER,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        "iat": datetime.now(timezone.utc),
    }
    token = jwt.encode(claims, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    payload = AuthService.decode_token(token)
    assert str(payload.auth_user_id) == USER_ID
