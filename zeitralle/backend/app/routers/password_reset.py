"""
TimeStamps Backend - Self-Service Password Reset Router (S7)

Forgot-password flow: request a reset link by email (generic answer,
no user enumeration), confirm with the token from the mail and set a
new password. The admin reset (/auth/admin/reset-password in auth.py)
stays separate.

Token: generate_password_reset_token (type="password_reset", TTL via
PASSWORD_RESET_TOKEN_EXPIRE_MINUTES). It additionally carries
mid=<mitarbeiter.id>, so the confirm step hits exactly one account
even when the same email exists in several tenants — each account
then receives its own mail with its own token.

Email delivery is best-effort AFTER the audit commit: the response
must stay identical whether the address exists or SMTP fails (a
differing answer would enumerate users); failures surface in the log.
"""
from typing import Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.security import generate_password_reset_token, verify_token
from app.db.database import get_db
from app.models.auth_schemas import (
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetResponse,
)
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.services import auth_service
from app.services.email_service import EmailError, send_email
from app.services.password_reset_service import build_reset_url, render_reset_email
from app.services.tenant_settings_service import MailSettingsService

logger = structlog.get_logger()

# Both routes of this router are token-free by definition (the user has no
# session when requesting a reset link) -> tagged public, which
# test_public_paths.py enforces against the middleware's list.
router = APIRouter(prefix="/auth", tags=["Auth", "public"])

GENERIC_REQUEST_MESSAGE = (
    "If the email address is registered, you will receive a link to reset your password."
)
INVALID_TOKEN_DETAIL = "Invalid or expired reset token"


def _display_name(m: Mitarbeiter) -> str:
    name = f"{m.vorname or ''} {m.nachname or ''}".strip()
    return name or m.email


def _uuid_or_none(value: object) -> Optional[UUID]:
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None


async def _tenant_names(db: AsyncSession, tenant_ids: List[UUID]) -> Dict[UUID, str]:
    """Tenant names for the mail body ("... für Kolonne Nord"), one
    query for all candidates."""
    unique_ids = list(set(tenant_ids))
    result = await db.execute(select(Tenant.id, Tenant.name).where(Tenant.id.in_(unique_ids)))
    return {row.id: row.name for row in result.all()}


def _client_ip(request: Request) -> Optional[str]:
    return request.client.host if request.client else None


# =============================================================================
# REQUEST RESET LINK
# =============================================================================


@router.post(
    "/password-reset-request",
    response_model=PasswordResetResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit(RATE_LIMITS["password_reset"])
async def request_password_reset(
    request: Request,
    data: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a reset link. Always the same 202 answer (no user
    enumeration). Inactive accounts are silently skipped; the audit
    entry never contains token or hash."""
    matches = await auth_service.find_by_email(
        db, data.email, tenant_slug=data.tenant_slug
    )
    candidates = [m for m in matches if m.is_active]
    if not candidates:
        return PasswordResetResponse(message=GENERIC_REQUEST_MESSAGE)

    tenant_names = await _tenant_names(db, [m.tenant_id for m in candidates])
    mail_service = MailSettingsService(db)
    try:
        audit = AuditRepo(db)
        pending_mails = []
        mailserver: Dict[UUID, tuple] = {}
        for m in candidates:
            token = generate_password_reset_token(m.email, user_id=str(m.id))
            pending_mails.append((m, token))
            # each account gets the mail server of its own tenant (settings),
            # else the server defaults - read here, so that the SMTP dialogue
            # later runs without an open database transaction
            if m.tenant_id not in mailserver:
                mailserver[m.tenant_id] = await mail_service.smtp_for(m.tenant_id)
            await audit.log(
                tenant_id=m.tenant_id,
                user_id=None,
                aktion="password_reset_requested",
                entitaet_typ="mitarbeiter",
                entitaet_id=m.id,
                ip_adresse=_client_ip(request),
                user_agent=request.headers.get("User-Agent"),
            )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error(
            "password_reset_request_persist_failed",
            tenant_ids=[str(m.tenant_id) for m in candidates],
        )
        raise

    # Queued, not sent in the request: the answer comes at once for every
    # address. A mail dialogue inside the request took seconds for existing
    # accounts only - and so told whether an address exists.
    # The tasks run after the response, i.e. only after the successful commit.
    for m, token in pending_mails:
        smtp, sender = mailserver[m.tenant_id]
        background_tasks.add_task(
            _reset_mail_versenden,
            m.email,
            m.id,
            m.tenant_id,
            render_reset_email(
                user_name=_display_name(m),
                tenant_name=tenant_names.get(m.tenant_id, ""),
                reset_url=build_reset_url(token),
                expires_minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
            ),
            smtp,
            sender,
        )

    return PasswordResetResponse(message=GENERIC_REQUEST_MESSAGE)


async def _reset_mail_versenden(
    an: str, mitarbeiter_id: UUID, tenant_id: UUID, content, smtp, sender
) -> None:
    try:
        await send_email(
            to=an,
            subject=content.subject,
            html_body=content.html,
            text_body=content.text,
            smtp=smtp,
            sender=sender,
        )
    except EmailError as e:
        # Anti-enumeration: the answer stays generic; ops sees the error.
        logger.error(
            "password_reset_email_failed",
            tenant_id=str(tenant_id),
            mitarbeiter_id=str(mitarbeiter_id),
            error=str(e),
        )


# =============================================================================
# CONFIRM RESET (set new password)
# =============================================================================


@router.post("/password-reset-confirm", response_model=PasswordResetResponse)
@limiter.limit(RATE_LIMITS["password_reset"])
async def confirm_password_reset(
    request: Request,
    data: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    """Set the new password with the token from the mail. verify_token
    enforces type="password_reset" — access/refresh tokens are rejected
    (S7). set_password bumps token_version, revoking all refresh
    tokens; the audit entry is written atomically in the same
    transaction and never contains the hash."""
    if settings.DEMO_MODE:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Im Demo-Modus können Demo-Passwörter nicht zurückgesetzt werden.",
        )
    payload = verify_token(data.token, expected_type="password_reset")
    if payload is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=INVALID_TOKEN_DETAIL)

    mid = _uuid_or_none(payload.get("mid"))
    if mid is None:
        # Not issued by our request endpoint (e.g. foreign shape)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=INVALID_TOKEN_DETAIL)

    mitarbeiter = await auth_service.load_by_sub(db, mid)
    if mitarbeiter is None or not mitarbeiter.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=INVALID_TOKEN_DETAIL)

    try:
        had_password = mitarbeiter.password_hash is not None
        await auth_service.set_password(db, mitarbeiter, data.new_password)
        await AuditRepo(db).log(
            tenant_id=mitarbeiter.tenant_id,
            user_id=mitarbeiter.id,
            aktion="password_reset_completed",
            entitaet_typ="mitarbeiter",
            entitaet_id=mitarbeiter.id,
            alt_wert={"had_password": had_password},
            neuer_wert={"password_hash": "[redacted]"},
            ip_adresse=_client_ip(request),
            user_agent=request.headers.get("User-Agent"),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.error("password_reset_confirm_persist_failed", mitarbeiter_id=str(mid))
        raise

    logger.info(
        "password_reset_completed",
        tenant_id=str(mitarbeiter.tenant_id),
        mitarbeiter_id=str(mid),
    )
    return PasswordResetResponse(
        message="Password has been set. You can now log in with the new password."
    )
