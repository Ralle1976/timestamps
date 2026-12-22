"""
Helper functions for the self-hosted /auth router.

Separated from app/routers/auth.py to keep the router module concise
while preserving all endpoint contracts and module-level test hooks.
"""
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional
from uuid import UUID

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.berechtigungen import resolve_berechtigungen
from app.core.config import settings
from app.core.security import PasswordHashError, verify_password
from app.models.auth_schemas import (
    AuthUserResponse,
    DemoSandboxResponse,
    DemoSandboxStartRequest,
    DemoStatusResponse,
    LoginRequest,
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
    verify_sandbox_cookie,
)

logger = structlog.get_logger()

DEMO_ROLLE_MAP = {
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

DEMO_MODUS_MAP = {
    "mitarbeiter": "kommen_gehen",
    "mitarbeiter_auftrag": "auftragsbezogen",
    "kolonnenfuehrer": "kolonne",
    "kolonnenführer": "kolonne",
    "kolonnenfuehrer_multi": "multikolonne",
}


def user_response(m: Mitarbeiter) -> AuthUserResponse:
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
        effektive_berechtigungen=resolve_berechtigungen(m).model_dump(),
    )


def verify_password_or_500(
    plain: str,
    hashed: str,
    verify_fn: Callable[[str, str], bool] = verify_password,
) -> bool:
    """Wrong password -> False; broken hash/backend -> explicit 500
    (a silent False would disguise a broken login backend)."""
    try:
        return verify_fn(plain, hashed)
    except PasswordHashError as e:
        logger.error("login_password_verification_broken", error=str(e))
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password verification failed",
        ) from e


def invalid_credentials() -> HTTPException:
    # Same message for unknown email and wrong password (no user enumeration)
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        detail="Ungültige Anmeldedaten. Bitte E-Mail-Adresse und Passwort prüfen.",
    )


def invalid_refresh() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")


def normalize_utc(dt: Optional[datetime]) -> datetime:
    resolved = dt or datetime.now(timezone.utc)
    if resolved.tzinfo is None:
        return resolved.replace(tzinfo=timezone.utc)
    return resolved


async def find_demo_mitarbeiter(
    db: AsyncSession,
    *,
    rolle_key: str,
    tenant_id: Optional[UUID] = None,
    tenant_slug: Optional[str] = None,
) -> Optional[Mitarbeiter]:
    target_rolle = DEMO_ROLLE_MAP.get(rolle_key)
    if not target_rolle:
        return None
    rolle_candidates = (
        ("disponent", "projektleiter") if target_rolle == "disponent" else (target_rolle,)
    )
    filters = [Mitarbeiter.rolle.in_(rolle_candidates), Mitarbeiter.is_active.is_(True)]
    if tenant_id is not None:
        filters.append(Mitarbeiter.tenant_id == tenant_id)
    preferred_modus = DEMO_MODUS_MAP.get(rolle_key)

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


async def issue_demo_tokens(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    rolle_key: str,
    find_demo_fn: Callable[..., Awaitable[Optional[Mitarbeiter]]] = find_demo_mitarbeiter,
    max_expires_at: Optional[datetime] = None,
) -> Optional[TokenPairResponse]:
    mitarbeiter = await find_demo_fn(db, rolle_key=rolle_key, tenant_id=tenant_id)
    if mitarbeiter is None:
        return None
    tokens = auth_service.build_token_pair(mitarbeiter, max_expires_at=max_expires_at)
    return TokenPairResponse(**tokens, user=user_response(mitarbeiter))


async def build_demo_status_response(
    request: Request,
    db: AsyncSession,
    *,
    resolve_sandbox_fn: Callable[[AsyncSession, Request], Awaitable[Any]],
) -> DemoStatusResponse:
    shared_slug = settings.DEMO_DEFAULT_TENANT_SLUG or DEMO_TEMPLATE_SLUG
    shared_name: Optional[str] = None
    if hasattr(db, "execute"):
        try:
            resolved_name = (
                await db.execute(select(Tenant.name).where(Tenant.slug == shared_slug))
            ).scalar_one_or_none()
            if isinstance(resolved_name, str) and resolved_name:
                shared_name = resolved_name
        except Exception:
            shared_name = None

    sandbox = await resolve_sandbox_fn(db, request) if hasattr(db, "execute") else None
    if sandbox is None or sandbox.sandbox_expires_at is None:
        return DemoStatusResponse(
            demo_mode=True,
            reset_interval=(
                "60 Min. (private Sandbox)"
                if settings.DEMO_AUTO_SANDBOX_ON_LOGIN
                else "Geteilte Firmendemo + 60-Min.-Sandbox"
            ),
            shared_tenant_slug=shared_slug,
            shared_tenant_name=shared_name,
            sandbox_active=False,
            privacy_notice=SANDBOX_PRIVACY_NOTICE,
        )
    now = datetime.now(timezone.utc)
    exp = normalize_utc(sandbox.sandbox_expires_at)
    ttl = max(0, int((exp - now).total_seconds()))
    return DemoStatusResponse(
        demo_mode=True,
        reset_interval="60 Min. (private Sandbox)",
        shared_tenant_slug=shared_slug,
        shared_tenant_name=shared_name,
        sandbox_active=True,
        sandbox_slug=sandbox.slug,
        sandbox_expires_at=exp,
        sandbox_ttl_sec=ttl,
        privacy_notice=SANDBOX_PRIVACY_NOTICE,
    )


async def provision_demo_sandbox(
    request: Request,
    response: Response,
    db: AsyncSession,
    data: Optional[DemoSandboxStartRequest],
    *,
    reset_existing: bool,
    clone_fn: Callable[[AsyncSession], Awaitable[tuple[Any, float]]],
    delete_fn: Callable[[AsyncSession, UUID], Awaitable[Any]],
    find_demo_fn: Callable[..., Awaitable[Optional[Mitarbeiter]]],
) -> DemoSandboxResponse:
    verified = verify_sandbox_cookie(request.cookies.get(SANDBOX_COOKIE_NAME)) if reset_existing else None
    try:
        if reset_existing and verified is not None:
            await delete_fn(db, verified[0])
        sandbox, elapsed_ms = await clone_fn(db)
        exp = normalize_utc(sandbox.sandbox_expires_at)
        tokens = (
            await issue_demo_tokens(
                db,
                tenant_id=sandbox.id,
                rolle_key=data.rolle,
                find_demo_fn=find_demo_fn,
                max_expires_at=exp,
            )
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

    attach_sandbox_cookie(response, request, sandbox.id, exp)
    remaining_ttl = max(0, min(SANDBOX_TTL_SECONDS, int((exp - datetime.now(timezone.utc)).total_seconds())))
    return DemoSandboxResponse(
        sandbox_id=sandbox.id,
        sandbox_slug=sandbox.slug,
        sandbox_name=sandbox.name,
        sandbox_expires_at=exp,
        sandbox_ttl_sec=remaining_ttl,
        clone_duration_ms=elapsed_ms,
        privacy_notice=SANDBOX_PRIVACY_NOTICE,
        tokens=tokens,
    )


async def authenticate_credentials(
    db: AsyncSession,
    data: LoginRequest,
    *,
    verify_fn: Callable[[str, str], bool] = verify_password,
) -> Mitarbeiter:
    """Verify email/password/active status before any role-specific portal gate
    so unauthenticated callers cannot enumerate admin vs employee emails."""
    mitarbeiter_liste = await auth_service.find_by_email(
        db, data.email, tenant_slug=data.tenant_slug
    )
    if not mitarbeiter_liste:
        raise invalid_credentials()

    if len(mitarbeiter_liste) > 1:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Email exists in multiple tenants — provide tenant_slug",
        )

    mitarbeiter = mitarbeiter_liste[0]

    if not mitarbeiter.password_hash:
        # No password login configured for this account
        raise invalid_credentials()

    if not verify_password_or_500(data.password, mitarbeiter.password_hash, verify_fn=verify_fn):
        raise invalid_credentials()

    if not mitarbeiter.is_active:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Employee profile is deactivated",
        )

    return mitarbeiter


async def complete_login_response(db: AsyncSession, mitarbeiter: Mitarbeiter):
    """Shared MFA challenge + token-pair issue after portal authorization."""
    # Pflicht-2FA (MS 7): trifft die Policy zu, gibt es KEINE Tokens —
    # stattdessen die Challenge (setup_required/totp) + 5-Minuten-mfa-Token.
    challenge = await mfa_router.login_herausforderung(db, mitarbeiter)
    if challenge is not None:
        return challenge

    tokens = auth_service.build_token_pair(mitarbeiter)
    return TokenPairResponse(**tokens, user=user_response(mitarbeiter))


async def persist_password_change(
    request: Request,
    db: AsyncSession,
    mitarbeiter: Mitarbeiter,
    user_id: UUID,
    new_password: str,
    *,
    audit_repo_cls: type[AuditRepo] = AuditRepo,
) -> None:
    try:
        await auth_service.set_password(db, mitarbeiter, new_password)
        await audit_repo_cls(db).log(
            tenant_id=mitarbeiter.tenant_id,
            user_id=user_id,
            aktion="change_password",
            entitaet_typ="mitarbeiter",
            entitaet_id=mitarbeiter.id,
            ip_adresse=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("change_password_persist_failed", user_id=str(user_id))
        raise


async def persist_admin_password_reset(
    request: Request,
    db: AsyncSession,
    tenant_id: UUID,
    admin_user_id: UUID,
    target: Mitarbeiter,
    new_password: str,
    *,
    audit_repo_cls: type[AuditRepo] = AuditRepo,
) -> None:
    try:
        had_password = target.password_hash is not None
        await auth_service.set_password(db, target, new_password)
        await audit_repo_cls(db).log(
            tenant_id=tenant_id,
            user_id=admin_user_id,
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
            target_user_id=str(target.id),
        )
        raise
