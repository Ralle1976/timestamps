"""
TimeStamps Backend - Auth Router (self-hosted login)

Email+password login with bcrypt, refresh rotation with token_version
revocation, logout, /me and password management. Token contracts: see
app/core/security.py (aud="authenticated", type access/refresh) —
sub=mitarbeiter.id keeps core/identity.py working unchanged.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.config import settings
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS
from app.core.security import verify_password, verify_token
from app.db.database import get_db
from app.models.auth_schemas import (
    AdminResetPasswordRequest,
    AuthUserResponse,
    ChangePasswordRequest,
    DemoLoginRequest,
    DemoSandboxResponse,
    DemoSandboxStartRequest,
    DemoStatusResponse,
    LoginRequest,
    LogoutResponse,
    RefreshRequest,
    TokenPairResponse,
)
from app.repositories.audit_repo import AuditRepo
from app.routers import auth_helpers
from app.routers.auth_helpers import (
    authenticate_credentials,
    build_demo_status_response,
    complete_login_response,
    invalid_refresh,
    issue_demo_tokens,
    normalize_utc,
    persist_admin_password_reset,
    persist_password_change,
    provision_demo_sandbox,
    user_response,
    verify_password_or_500,
)
from app.services import auth_service
from app.services.demo_sandbox_service import (
    DEMO_TEMPLATE_SLUG,
    SANDBOX_COOKIE_NAME,
    SANDBOX_PRIVACY_NOTICE,
    attach_sandbox_cookie,
    clear_sandbox_cookie,
    clone_sandbox_from_template,
    delete_sandbox_tenant,
    ensure_sandbox_not_expired,
    resolve_active_sandbox,
    verify_sandbox_cookie,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/auth", tags=["Auth"])

# Backwards-compatible aliases for unit-test monkeypatches on app.routers.auth
_user_response = user_response
_find_demo_mitarbeiter = auth_helpers.find_demo_mitarbeiter


# =============================================================================
# DEMO MODE & SANDBOX
# =============================================================================


@router.get("/demo-status", response_model=DemoStatusResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["history"])
async def demo_status(request: Request, db: AsyncSession = Depends(get_db)):
    """Returns whether public DEMO_MODE is active and active per-session sandbox metadata."""
    if not settings.DEMO_MODE:
        return DemoStatusResponse(demo_mode=False, reset_interval="stündlich")
    return await build_demo_status_response(
        request, db, resolve_sandbox_fn=resolve_active_sandbox
    )


@router.post("/demo-sandbox", response_model=DemoSandboxResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["demo_sandbox"])
async def start_demo_sandbox(
    request: Request,
    response: Response,
    data: Optional[DemoSandboxStartRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """Creates (or returns active) per-session isolated demo sandbox bound via HttpOnly cookie."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    existing = await resolve_active_sandbox(db, request)
    if existing is not None and existing.sandbox_expires_at is not None:
        exp = normalize_utc(existing.sandbox_expires_at)
        ttl = max(0, int((exp - datetime.now(timezone.utc)).total_seconds()))
        attach_sandbox_cookie(response, request, existing.id, exp)
        tokens = (
            await issue_demo_tokens(
                db,
                tenant_id=existing.id,
                rolle_key=data.rolle,
                find_demo_fn=_find_demo_mitarbeiter,
                max_expires_at=exp,
            )
            if (data and data.rolle)
            else None
        )
        await db.commit()
        return DemoSandboxResponse(
            sandbox_id=existing.id,
            sandbox_slug=existing.slug,
            sandbox_name=existing.name,
            sandbox_expires_at=exp,
            sandbox_ttl_sec=ttl,
            clone_duration_ms=0.0,
            privacy_notice=SANDBOX_PRIVACY_NOTICE,
            tokens=tokens,
        )

    return await provision_demo_sandbox(
        request,
        response,
        db,
        data,
        reset_existing=False,
        clone_fn=clone_sandbox_from_template,
        delete_fn=delete_sandbox_tenant,
        find_demo_fn=_find_demo_mitarbeiter,
    )


@router.post("/demo-sandbox/reset", response_model=DemoSandboxResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["demo_sandbox"])
async def reset_demo_sandbox(
    request: Request,
    response: Response,
    data: Optional[DemoSandboxStartRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    """Resets caller's private demo sandbox cleanly from the Mustermann template (< 300 ms)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    return await provision_demo_sandbox(
        request,
        response,
        db,
        data,
        reset_existing=True,
        clone_fn=clone_sandbox_from_template,
        delete_fn=delete_sandbox_tenant,
        find_demo_fn=_find_demo_mitarbeiter,
    )


@router.delete("/demo-sandbox", tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["demo_sandbox"])
async def delete_demo_sandbox(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Sofortige DSGVO-Loeschung der eigenen Demo-Sandbox inkl. Uploads und Cookie."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    verified = verify_sandbox_cookie(request.cookies.get(SANDBOX_COOKIE_NAME))
    deleted_id: Optional[str] = None
    if verified is not None:
        tid = verified[0]
        await delete_sandbox_tenant(db, tid)
        await db.commit()
        deleted_id = str(tid)
    clear_sandbox_cookie(response)
    return {
        "deleted": deleted_id is not None,
        "sandbox_id": deleted_id,
        "message": (
            "Private Demo-Sandbox und zugehoerige Testdaten wurden vollstaendig geloescht."
            if deleted_id is not None
            else "Keine aktive Sandbox-Sitzung gefunden; lokaler Cookie wurde bereinigt."
        ),
    }


@router.post("/demo-login", response_model=TokenPairResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["demo_login"])
async def demo_login(
    request: Request,
    response: Response,
    data: DemoLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """1-click role login for DEMO_MODE=true only (404 in production)."""
    if not settings.DEMO_MODE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    sandbox = await resolve_active_sandbox(db, request)
    use_sandbox = data.sandbox if data.sandbox is not None else settings.DEMO_AUTO_SANDBOX_ON_LOGIN
    if sandbox is None and use_sandbox and settings.ENVIRONMENT != "production":
        try:
            sandbox, _ = await clone_sandbox_from_template(db)
            await db.commit()
            exp = normalize_utc(sandbox.sandbox_expires_at)
            attach_sandbox_cookie(response, request, sandbox.id, exp)
        except Exception as exc:
            # shared demo instead of the sandbox: say why, or it stays invisible
            ursache = getattr(exc, "orig", exc)
            logger.warning(
                "demo_sandbox_not_created", error=f"{type(ursache).__name__}: {ursache}"[:300]
            )
            try:
                await db.rollback()
            except Exception:
                pass
            sandbox = None

    if sandbox is not None:
        exp = normalize_utc(sandbox.sandbox_expires_at)
        tokens = await issue_demo_tokens(
            db,
            tenant_id=sandbox.id,
            rolle_key=data.rolle,
            find_demo_fn=_find_demo_mitarbeiter,
            max_expires_at=exp,
        )
        if tokens is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Demo-Sandbox enthält diese Rolle nicht.",
            )
        return tokens

    shared_slug = settings.DEMO_DEFAULT_TENANT_SLUG or DEMO_TEMPLATE_SLUG
    mitarbeiter = await _find_demo_mitarbeiter(db, rolle_key=data.rolle, tenant_slug=shared_slug)
    if mitarbeiter is None and shared_slug != DEMO_TEMPLATE_SLUG:
        mitarbeiter = await _find_demo_mitarbeiter(db, rolle_key=data.rolle, tenant_slug=DEMO_TEMPLATE_SLUG)
    if mitarbeiter is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo-Mandant ist noch nicht initialisiert.",
        )

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=user_response(mitarbeiter))


# =============================================================================
# LOGIN (EMPLOYEE & ADMIN PORTALS)
# =============================================================================


# Pflicht-2FA: /login kann ZWEI Antwortformen haben (Token-Pair oder
# MFA-Challenge) — response_model ist deshalb bewusst nicht gesetzt.
@router.post("/login", tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Employee/team login with email+password. Admin accounts are directed to
    the dedicated /admin/login portal when ADMIN_LOGIN_SEPARATE is enabled."""
    mitarbeiter = await authenticate_credentials(db, data, verify_fn=verify_password)
    if settings.ADMIN_LOGIN_SEPARATE and mitarbeiter.rolle == "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Administratoren melden sich ausschließlich über das separate Admin-Portal an.",
                "code": "admin_portal_required",
                "admin_login_path": settings.ADMIN_LOGIN_PATH,
            },
        )
    return await complete_login_response(db, mitarbeiter)


@router.post("/admin/login", tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def admin_login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Dedicated Admin-Portal login (/admin/login). Rejects non-admin accounts
    with 403 after credential check to prevent account enumeration."""
    mitarbeiter = await authenticate_credentials(db, data, verify_fn=verify_password)
    if mitarbeiter.rolle != "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Dieser Zugang ist ausschließlich für Administratoren reserviert.",
                "code": "admin_role_required",
            },
        )
    return await complete_login_response(db, mitarbeiter)


# =============================================================================
# REFRESH (rotation), LOGOUT & CURRENT USER
# =============================================================================


@router.post("/refresh", response_model=TokenPairResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["token_refresh"])
async def refresh_tokens(
    request: Request,
    data: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    """Exchange a refresh token for a new pair. Access tokens are
    rejected (type check, S7); a token_version older than the DB value
    means logout/password change happened -> revoked."""
    payload = verify_token(data.refresh_token, expected_type="refresh")
    if payload is None:
        raise invalid_refresh()

    try:
        sub = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise invalid_refresh()

    mitarbeiter = await auth_service.load_by_sub(db, sub)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise invalid_refresh()

    token_version = payload.get("token_version", 0)
    if (
        isinstance(token_version, bool)
        or not isinstance(token_version, int)
        or token_version != (mitarbeiter.token_version or 0)
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Refresh token was revoked"
        )

    max_expires_at = (
        await ensure_sandbox_not_expired(db, mitarbeiter.tenant_id)
        if settings.DEMO_MODE
        else None
    )

    # Rotation: fresh pair with the current version (no bump — a bump
    # only happens on logout/password change/reset). Demo sandbox tokens
    # remain capped at sandbox_expires_at.
    tokens = auth_service.build_token_pair(mitarbeiter, max_expires_at=max_expires_at)
    return TokenPairResponse(**tokens, user=user_response(mitarbeiter))


@router.post("/logout", response_model=LogoutResponse)
@limiter.limit(RATE_LIMITS["update"])
async def logout(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Logout: bump token_version -> all refresh tokens of the user are
    revoked. Access tokens die with their short TTL."""
    mitarbeiter = current_user.mitarbeiter
    try:
        await auth_service.bump_token_version(db, mitarbeiter)
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("logout_persist_failed", user_id=str(current_user.user_id))
        raise
    return LogoutResponse(message="Logged out")


@router.get("/me", response_model=AuthUserResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_me(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
):
    """Current identity from the DB row resolved by get_current_user."""
    return user_response(current_user.mitarbeiter)


# =============================================================================
# PASSWORD MANAGEMENT
# =============================================================================


@router.post("/change-password", response_model=TokenPairResponse)
@limiter.limit(RATE_LIMITS["password_reset"])
async def change_password(
    request: Request,
    data: ChangePasswordRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change own password. token_version is bumped (revokes all
    refresh tokens); the response carries a fresh pair so the client
    stays logged in."""
    if settings.DEMO_MODE:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Im Demo-Modus können Demo-Passwörter nicht geändert werden.",
        )
    mitarbeiter = current_user.mitarbeiter
    if not mitarbeiter.password_hash or not verify_password_or_500(
        data.old_password, mitarbeiter.password_hash, verify_fn=verify_password
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Old password is incorrect"
        )

    await persist_password_change(
        request,
        db,
        mitarbeiter,
        current_user.user_id,
        data.new_password,
        audit_repo_cls=AuditRepo,
    )
    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=user_response(mitarbeiter))


@router.post("/admin/reset-password", response_model=LogoutResponse)
@limiter.limit(RATE_LIMITS["password_reset"])
async def admin_reset_password(
    request: Request,
    data: AdminResetPasswordRequest,
    current_user: TokenPayload = Depends(require_admin),
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
):
    """Admin sets a new password for an employee of the own tenant
    (MVP without email flow — the admin communicates the password).
    token_version bump logs the target out of all sessions. The audit
    entry is written atomically in the same transaction; never log the
    hash itself."""
    if settings.DEMO_MODE:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Im Demo-Modus können Demo-Passwörter nicht zurückgesetzt werden.",
        )
    target = await auth_service.get_tenant_scoped(
        db, tenant_id=tenant_id, mitarbeiter_id=data.user_id
    )
    if target is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Employee not found in this tenant"
        )

    caller_role = current_user.mitarbeiter.rolle
    if target.rolle == "admin" and caller_role != "admin":
        logger.warning(
            "reset_password_escalation_blocked",
            tenant_id=str(tenant_id),
            target_user_id=str(target.id),
            caller_role=str(caller_role),
        )
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Only an admin can reset another admin's password",
        )

    await persist_admin_password_reset(
        request,
        db,
        tenant_id,
        current_user.user_id,
        target,
        data.new_password,
        audit_repo_cls=AuditRepo,
    )
    logger.info(
        "admin_reset_password",
        tenant_id=str(tenant_id),
        target_user_id=str(data.user_id),
        admin_user_id=str(current_user.user_id),
    )
    return LogoutResponse(message="Password has been reset")
