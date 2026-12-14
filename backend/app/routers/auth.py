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
from sqlalchemy import select
from app.core.config import settings
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.auth import (
    TokenPayload,
    get_current_tenant_id,
    get_current_user,
    require_admin,
)
from app.core.rate_limits import RATE_LIMITS
from app.core.security import (
    PasswordHashError,
    verify_password,
    verify_token,
)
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
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.routers import mfa as mfa_router
from app.services import auth_service
from app.services.demo_sandbox_service import (
    DEMO_TEMPLATE_SLUG,
    SANDBOX_COOKIE_NAME,
    SANDBOX_PRIVACY_NOTICE,
    SANDBOX_TTL_SECONDS,
    DemoSandboxCapacityError,
    DemoTemplateMissingError,
    attach_sandbox_cookie,
    clear_sandbox_cookie,
    clone_sandbox_from_template,
    delete_sandbox_tenant,
    resolve_active_sandbox,
    verify_sandbox_cookie,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/auth", tags=["Auth"])


def _user_response(m: Mitarbeiter) -> AuthUserResponse:
    # kolonnen = Haupt-Kolonne + geladene ORG-014-Mitgliedschaften
    # (Multikolonne-Erkennung im Frontend). Membership-Rows sind nur
    # da, wenn die Query sie eager lädt (selectinload in identity.py /
    # auth_service.py) — sonst würde ein Async-Lazyload brechen.
    kolonnen: list = []
    if m.kolonne_id:
        kolonnen.append(m.kolonne_id)
    for mitgliedschaft in m.__dict__.get("kolonne_mitgliedschaften") or []:
        if mitgliedschaft.kolonne_id not in kolonnen:
            kolonnen.append(mitgliedschaft.kolonne_id)
    return AuthUserResponse(
        id=m.id,
        email=m.email,
        vorname=m.vorname,
        nachname=m.nachname,
        rolle=m.rolle,
        tenant_id=m.tenant_id,
        kolonne_id=m.kolonne_id,
        erfasst_eigene_zeit=bool(m.erfasst_eigene_zeit),
        erfassungsmodus=getattr(m, "erfassungsmodus", "kommen_gehen") or "kommen_gehen",
        kolonnen=kolonnen,
        preferred_locale=getattr(m, "preferred_locale", "de") or "de",
    )


def _verify_password_or_500(plain: str, hashed: str) -> bool:
    """Wrong password -> False; broken hash/backend -> explicit 500
    (a silent False would disguise a broken login backend)."""
    try:
        return verify_password(plain, hashed)
    except PasswordHashError as e:
        logger.error("login_password_verification_broken", error=str(e))
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password verification failed",
        ) from e


def _invalid_credentials() -> HTTPException:
    # Same message for unknown email and wrong password (no user enumeration)
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
    )


def _invalid_refresh() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")


# =============================================================================
# LOGIN
# =============================================================================


_DEMO_ROLLE_MAP = {
    "admin": "admin",
    "kolonnenfuehrer": "kolonnenführer",
    "kolonnenführer": "kolonnenführer",
    "kolonnenfuehrer_multi": "kolonnenführer",
    "mitarbeiter": "mitarbeiter",
    "mitarbeiter_auftrag": "mitarbeiter",
    "disponent": "disponent",
    "projektleiter": "projektleiter",
    "sachbearbeiter_lohn": "sachbearbeiter_lohn",
    "pruefer_readonly": "pruefer_readonly",
}

_DEMO_MODUS_MAP = {
    "mitarbeiter": "kommen_gehen",
    "mitarbeiter_auftrag": "auftragsbezogen",
    "kolonnenfuehrer": "kolonne",
    "kolonnenführer": "kolonne",
    "kolonnenfuehrer_multi": "multikolonne",
}


async def _find_demo_mitarbeiter(
    db: AsyncSession, *, rolle_key: str, tenant_id: Optional[UUID] = None, tenant_slug: Optional[str] = None
) -> Optional[Mitarbeiter]:
    target_rolle = _DEMO_ROLLE_MAP.get(rolle_key)
    if not target_rolle:
        return None
    rolle_candidates = (
        ("disponent", "projektleiter") if target_rolle == "disponent" else (target_rolle,)
    )
    filters = [Mitarbeiter.rolle.in_(rolle_candidates), Mitarbeiter.is_active.is_(True)]
    if tenant_id is not None:
        filters.append(Mitarbeiter.tenant_id == tenant_id)
    preferred_modus = _DEMO_MODUS_MAP.get(rolle_key)

    def _base_stmt(extra):
        s = select(Mitarbeiter)
        if tenant_slug is not None:
            s = s.join(Tenant, Mitarbeiter.tenant_id == Tenant.id).where(Tenant.slug == tenant_slug)
        return s.where(*filters, *extra).order_by(Mitarbeiter.created_at.asc()).limit(1)

    if preferred_modus:
        emp = (await db.execute(_base_stmt([Mitarbeiter.erfassungsmodus == preferred_modus]))).scalar_one_or_none()
        if emp is not None:
            return emp
    return (await db.execute(_base_stmt([]))).scalar_one_or_none()


async def _issue_demo_tokens(
    db: AsyncSession, *, tenant_id: UUID, rolle_key: str
) -> Optional[TokenPairResponse]:
    mitarbeiter = await _find_demo_mitarbeiter(db, rolle_key=rolle_key, tenant_id=tenant_id)
    if mitarbeiter is None:
        return None
    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=_user_response(mitarbeiter))


@router.get("/demo-status", response_model=DemoStatusResponse, tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["history"])
async def demo_status(request: Request, db: AsyncSession = Depends(get_db)):
    """Returns whether public DEMO_MODE is active and active per-session sandbox metadata."""
    if not settings.DEMO_MODE:
        return DemoStatusResponse(demo_mode=False, reset_interval="stündlich")
    sandbox = await resolve_active_sandbox(db, request)
    if sandbox is None or sandbox.sandbox_expires_at is None:
        return DemoStatusResponse(
            demo_mode=True,
            reset_interval="60 Min. (private Sandbox)",
            sandbox_active=False,
            privacy_notice=SANDBOX_PRIVACY_NOTICE,
        )
    now = datetime.now(timezone.utc)
    exp = sandbox.sandbox_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    ttl = max(0, int((exp - now).total_seconds()))
    return DemoStatusResponse(
        demo_mode=True,
        reset_interval="60 Min. (private Sandbox)",
        sandbox_active=True,
        sandbox_slug=sandbox.slug,
        sandbox_expires_at=exp,
        sandbox_ttl_sec=ttl,
        privacy_notice=SANDBOX_PRIVACY_NOTICE,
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
        exp = existing.sandbox_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        ttl = max(0, int((exp - datetime.now(timezone.utc)).total_seconds()))
        attach_sandbox_cookie(response, request, existing.id, exp)
        tokens = (
            await _issue_demo_tokens(db, tenant_id=existing.id, rolle_key=data.rolle)
            if (data and data.rolle)
            else None
        )
        await db.commit()
        return DemoSandboxResponse(
            sandbox_id=existing.id,
            sandbox_slug=existing.slug,
            sandbox_expires_at=exp,
            sandbox_ttl_sec=ttl,
            clone_duration_ms=0.0,
            privacy_notice=SANDBOX_PRIVACY_NOTICE,
            tokens=tokens,
        )

    try:
        sandbox, elapsed_ms = await clone_sandbox_from_template(db, DEMO_TEMPLATE_SLUG)
        tokens = (
            await _issue_demo_tokens(db, tenant_id=sandbox.id, rolle_key=data.rolle)
            if (data and data.rolle)
            else None
        )
        await db.commit()
    except DemoSandboxCapacityError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except DemoTemplateMissingError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    exp = sandbox.sandbox_expires_at or datetime.now(timezone.utc)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    attach_sandbox_cookie(response, request, sandbox.id, exp)
    return DemoSandboxResponse(
        sandbox_id=sandbox.id,
        sandbox_slug=sandbox.slug,
        sandbox_expires_at=exp,
        sandbox_ttl_sec=SANDBOX_TTL_SECONDS,
        clone_duration_ms=elapsed_ms,
        privacy_notice=SANDBOX_PRIVACY_NOTICE,
        tokens=tokens,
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

    verified = verify_sandbox_cookie(request.cookies.get(SANDBOX_COOKIE_NAME))
    try:
        if verified is not None:
            await delete_sandbox_tenant(db, verified[0])
        sandbox, elapsed_ms = await clone_sandbox_from_template(db, DEMO_TEMPLATE_SLUG)
        tokens = (
            await _issue_demo_tokens(db, tenant_id=sandbox.id, rolle_key=data.rolle)
            if (data and data.rolle)
            else None
        )
        await db.commit()
    except DemoSandboxCapacityError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except DemoTemplateMissingError as exc:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    exp = sandbox.sandbox_expires_at or datetime.now(timezone.utc)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    attach_sandbox_cookie(response, request, sandbox.id, exp)
    return DemoSandboxResponse(
        sandbox_id=sandbox.id,
        sandbox_slug=sandbox.slug,
        sandbox_expires_at=exp,
        sandbox_ttl_sec=SANDBOX_TTL_SECONDS,
        clone_duration_ms=elapsed_ms,
        privacy_notice=SANDBOX_PRIVACY_NOTICE,
        tokens=tokens,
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
@limiter.limit(RATE_LIMITS["login"])
async def demo_login(
    request: Request,
    response: Response,
    data: DemoLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """1-click role login for DEMO_MODE=true only (404 in production)."""
    if not settings.DEMO_MODE:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    target_rolle = _DEMO_ROLLE_MAP[data.rolle]
    sandbox = await resolve_active_sandbox(db, request)
    if sandbox is None and settings.ENVIRONMENT != "production":
        try:
            sandbox, _ = await clone_sandbox_from_template(db, DEMO_TEMPLATE_SLUG)
            await db.commit()
            exp = sandbox.sandbox_expires_at or datetime.now(timezone.utc)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            attach_sandbox_cookie(response, request, sandbox.id, exp)
        except (DemoSandboxCapacityError, DemoTemplateMissingError, Exception):
            try:
                await db.rollback()
            except Exception:
                pass
            sandbox = None

    target_tenant_id = sandbox.id if sandbox is not None else None

    if target_tenant_id is not None:
        tokens = await _issue_demo_tokens(db, tenant_id=target_tenant_id, rolle_key=data.rolle)
        if tokens is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Demo-Sandbox enthält diese Rolle nicht.",
            )
        return tokens

    mitarbeiter = await _find_demo_mitarbeiter(db, rolle_key=data.rolle, tenant_slug=DEMO_TEMPLATE_SLUG)
    if mitarbeiter is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demo-Mandant ist noch nicht initialisiert.",
        )

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=_user_response(mitarbeiter))


async def _authenticate_credentials(
    db: AsyncSession,
    data: LoginRequest,
) -> Mitarbeiter:
    """Verify email/password/active status before any role-specific portal gate
    so unauthenticated callers cannot enumerate admin vs employee emails."""
    mitarbeiter_liste = await auth_service.find_by_email(
        db, data.email, tenant_slug=data.tenant_slug
    )
    if not mitarbeiter_liste:
        raise _invalid_credentials()

    if len(mitarbeiter_liste) > 1:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Email exists in multiple tenants — provide tenant_slug",
        )

    mitarbeiter = mitarbeiter_liste[0]

    if not mitarbeiter.password_hash:
        # No password login configured for this account
        raise _invalid_credentials()

    if not _verify_password_or_500(data.password, mitarbeiter.password_hash):
        raise _invalid_credentials()

    if not mitarbeiter.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Employee profile is deactivated",
        )

    return mitarbeiter


async def _complete_login_response(db: AsyncSession, mitarbeiter: Mitarbeiter):
    """Shared MFA challenge + token-pair issue after portal authorization."""
    # Pflicht-2FA (MS 7): trifft die Policy zu, gibt es KEINE Tokens —
    # stattdessen die Challenge (setup_required/totp) + 5-Minuten-mfa-Token.
    challenge = await mfa_router.login_herausforderung(db, mitarbeiter)
    if challenge is not None:
        return challenge

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=_user_response(mitarbeiter))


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
    mitarbeiter = await _authenticate_credentials(db, data)
    if settings.ADMIN_LOGIN_SEPARATE and mitarbeiter.rolle == "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Administratoren melden sich ausschließlich über das separate Admin-Portal an.",
                "code": "admin_portal_required",
                "admin_login_path": settings.ADMIN_LOGIN_PATH,
            },
        )
    return await _complete_login_response(db, mitarbeiter)


@router.post("/admin/login", tags=[PUBLIC_TAG])
@limiter.limit(RATE_LIMITS["login"])
async def admin_login(
    request: Request,
    data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Dedicated Admin-Portal login (/admin/login). Rejects non-admin accounts
    with 403 after credential check to prevent account enumeration."""
    mitarbeiter = await _authenticate_credentials(db, data)
    if mitarbeiter.rolle != "admin":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={
                "message": "Dieser Zugang ist ausschließlich für Administratoren reserviert.",
                "code": "admin_role_required",
            },
        )
    return await _complete_login_response(db, mitarbeiter)


# =============================================================================
# REFRESH (rotation) & LOGOUT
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
        raise _invalid_refresh()

    try:
        sub = UUID(str(payload.get("sub")))
    except (TypeError, ValueError):
        raise _invalid_refresh()

    mitarbeiter = await auth_service.load_by_sub(db, sub)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise _invalid_refresh()

    token_version = payload.get("token_version", 0)
    if (
        isinstance(token_version, bool)
        or not isinstance(token_version, int)
        or token_version != (mitarbeiter.token_version or 0)
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Refresh token was revoked"
        )

    # Rotation: fresh pair with the current version (no bump — a bump
    # only happens on logout/password change/reset).
    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=_user_response(mitarbeiter))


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


# =============================================================================
# CURRENT USER
# =============================================================================


@router.get("/me", response_model=AuthUserResponse)
@limiter.limit(RATE_LIMITS["history"])
async def get_me(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
):
    """Current identity from the DB row resolved by get_current_user."""
    return _user_response(current_user.mitarbeiter)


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
    if not mitarbeiter.password_hash or not _verify_password_or_500(
        data.old_password, mitarbeiter.password_hash
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Old password is incorrect"
        )

    try:
        await auth_service.set_password(db, mitarbeiter, data.new_password)
        await AuditRepo(db).log(
            tenant_id=mitarbeiter.tenant_id,
            user_id=current_user.user_id,
            aktion="change_password",
            entitaet_typ="mitarbeiter",
            entitaet_id=mitarbeiter.id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "change_password_persist_failed", user_id=str(current_user.user_id)
        )
        raise

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=_user_response(mitarbeiter))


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

    # Defense in depth: strictly enforce admin role for password resets.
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

    try:
        had_password = target.password_hash is not None
        await auth_service.set_password(db, target, data.new_password)
        await AuditRepo(db).log(
            tenant_id=tenant_id,
            user_id=current_user.user_id,
            aktion="reset_password",
            entitaet_typ="mitarbeiter",
            entitaet_id=target.id,
            alt_wert={"had_password": had_password},
            neuer_wert={"password_hash": "[redacted]"},
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "reset_password_persist_failed",
            tenant_id=str(tenant_id),
            target_user_id=str(data.user_id),
        )
        raise

    logger.info(
        "admin_reset_password",
        tenant_id=str(tenant_id),
        target_user_id=str(data.user_id),
        admin_user_id=str(current_user.user_id),
    )
    return LogoutResponse(message="Password has been reset")
