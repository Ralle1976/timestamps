"""Per-Session Isolierte Demo-Sandbox (§ 10.4).

Erzeugt fuer jeden Besucher im DEMO_MODE=true in < 300 ms eine eigene
geklonte Template-Sandbox (eigene tenant_id + signiertes HttpOnly-Cookie +
60-Minuten-TTL + automatische Bereinigung), sodass sich Demo-Nutzer nie
gegenseitig Daten ueberschreiben oder fremde Test-Eingaben sehen.
"""
from __future__ import annotations

import hashlib
import hmac
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID, uuid4

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import delete, func, inspect as sa_inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.config import settings
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.services.bauakte_service import bauakte_root
from app.services.demo_sandbox_bulk import (
    clone_sandbox_bulk_postgres,
    delete_sandbox_bulk_dependencies,
)
from app.services.demo_sandbox_orm import clone_sandbox_orm, delete_sandbox_orm

logger = structlog.get_logger()

DEMO_TEMPLATE_SLUG = "mustermann-bau"
_SUEDWERK_FALLBACK_SLUG = "suedwerk-technik-bau"
SANDBOX_COOKIE_NAME = "timestamps_demo_sandbox"
SANDBOX_TTL_SECONDS = 3600
MAX_ACTIVE_SANDBOXES = 50
SANDBOX_PRIVACY_NOTICE = (
    "Ihre private Test-Sandbox zur Visualisierung — bitte keine echten "
    "personenbezogenen Daten eingeben; automatische Löschung nach 60 Min."
)


class DemoSandboxCapacityError(Exception):
    """Zu viele aktive Sandboxes (Missbrauchsschutz)."""


class DemoTemplateMissingError(Exception):
    """Master-Demo-Template fehlt."""


def _sandbox_hmac_secret() -> bytes:
    return hashlib.sha256(
        f"demo-sandbox:{settings.JWT_SECRET}".encode("utf-8")
    ).digest()


def sign_sandbox_cookie(tenant_id: UUID, expires_at: datetime) -> str:
    exp_ts = int(expires_at.timestamp())
    payload = f"{tenant_id}.{exp_ts}"
    sig = hmac.new(
        _sandbox_hmac_secret(), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{payload}.{sig}"


def verify_sandbox_cookie(raw_cookie: Optional[str]) -> Optional[Tuple[UUID, datetime]]:
    if not raw_cookie or raw_cookie.count(".") != 2:
        return None
    tid_str, exp_str, sig = raw_cookie.split(".", 2)
    try:
        tid = UUID(tid_str)
        exp_ts = int(exp_str)
    except (ValueError, TypeError):
        return None
    expected = hmac.new(
        _sandbox_hmac_secret(), f"{tid}.{exp_ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc)
    if exp_dt <= datetime.now(timezone.utc):
        return None
    return tid, exp_dt


def _normalize_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def attach_sandbox_cookie(
    response: Response, request: Request, tenant_id: UUID, expires_at: datetime
) -> None:
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").lower()
    is_https = request.url.scheme == "https" or forwarded_proto == "https"
    exp_utc = _normalize_utc(expires_at)
    remaining = max(0, int((exp_utc - datetime.now(timezone.utc)).total_seconds()))
    response.set_cookie(
        key=SANDBOX_COOKIE_NAME,
        value=sign_sandbox_cookie(tenant_id, exp_utc),
        max_age=min(SANDBOX_TTL_SECONDS, remaining),
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )


def clear_sandbox_cookie(response: Response) -> None:
    response.delete_cookie(key=SANDBOX_COOKIE_NAME, path="/")


def _dialect_name(db: AsyncSession) -> str:
    bind = getattr(db, "bind", None)
    if bind is None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
    return str(getattr(getattr(bind, "dialect", None), "name", "") or "")


def _is_real_postgres_session(db: AsyncSession) -> bool:
    return isinstance(db, AsyncSession) and _dialect_name(db) == "postgresql"


async def apply_demo_tenant_rls(db: AsyncSession, tenant_id: UUID) -> None:
    """Bindet PostgreSQL-Session-Variable app.current_tenant_id fuer Sandbox-Isolation."""
    if _dialect_name(db) == "postgresql":
        await db.execute(
            select(func.set_config("app.current_tenant_id", str(tenant_id), True))
        )


def _clone_attrs(obj: Any, overrides: Dict[str, Any]) -> Dict[str, Any]:
    data: Dict[str, Any] = {}
    for attr in sa_inspect(type(obj)).mapper.column_attrs:
        col = attr.columns[0]
        if getattr(col, "computed", None) is not None:
            continue
        key = attr.key
        data[key] = overrides[key] if key in overrides else getattr(obj, key)
    return data


async def delete_sandbox_tenant(db: AsyncSession, tenant_id: UUID) -> None:
    """Entfernt einen isolierten Sandbox-Mandanten sauber (nur in DEMO_MODE != production)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise RuntimeError("delete_sandbox_tenant ist ausserhalb von DEMO_MODE gesperrt")

    tenant_row = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalar_one_or_none()
    if tenant_row is None or not tenant_row.is_demo_sandbox:
        return

    if _is_real_postgres_session(db):
        await delete_sandbox_bulk_dependencies(db, tenant_id)
        await db.execute(delete(Tenant).where(Tenant.id == tenant_id))
        await db.flush()
    else:
        await delete_sandbox_orm(db, tenant_id, _dialect_name(db))

    for base_dir in (
        Path(settings.EXPORT_DIR) / str(tenant_id),
        bauakte_root() / str(tenant_id),
    ):
        shutil.rmtree(base_dir, ignore_errors=True)


async def ensure_sandbox_not_expired(
    db: AsyncSession, tenant_id: UUID
) -> Optional[datetime]:
    """Enforce server-side expiry for demo sandbox tenants regardless of cookie state.

    Returns the UTC ``sandbox_expires_at`` deadline for an active sandbox,
    ``None`` for non-sandbox tenants, and raises HTTP 401 when a sandbox
    tenant is deactivated or expired.
    """
    result = await db.execute(
        select(Tenant.is_demo_sandbox, Tenant.is_active, Tenant.sandbox_expires_at).where(
            Tenant.id == tenant_id
        )
    )
    first_fn = getattr(result, "first", None)
    row = first_fn() if callable(first_fn) else None
    if row is None or row[0] is not True:
        return None
    is_active, expires_at = row[1], row[2]
    if not is_active or expires_at is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Demo-Sandbox abgelaufen — bitte Demo neu starten.",
        )
    exp_utc = _normalize_utc(expires_at)
    if exp_utc <= datetime.now(timezone.utc):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Demo-Sandbox abgelaufen — bitte Demo neu starten.",
        )
    return exp_utc


async def cleanup_expired_sandboxes(db: AsyncSession, *, limit: int = 10) -> int:
    """Bereinigt abgelaufene Demo-Sandboxes sperrfrei (Advisory-Lock + SKIP LOCKED)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        return 0
    dialect_name = _dialect_name(db)
    if dialect_name == "postgresql":
        got_lock = (
            await db.execute(text("SELECT pg_try_advisory_xact_lock(72839104)"))
        ).scalar()
        if not got_lock:
            return 0
    now = datetime.now(timezone.utc)
    stmt = (
        select(Tenant.id)
        .where(
            Tenant.is_demo_sandbox.is_(True),
            Tenant.sandbox_expires_at.isnot(None),
            Tenant.sandbox_expires_at <= now,
        )
        .order_by(Tenant.sandbox_expires_at.asc())
        .limit(limit)
    )
    if dialect_name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)
    expired_ids = list((await db.execute(stmt)).scalars().all())
    for tid in expired_ids:
        await delete_sandbox_tenant(db, tid)
    return len(expired_ids)


async def run_expired_sandbox_cleanup_once(session_factory, *, limit: int = 25) -> int:
    """Run one standalone cleanup pass in its own transaction (background scheduler)."""
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        return 0
    async with session_factory() as db:
        try:
            removed = await cleanup_expired_sandboxes(db, limit=limit)
            await db.commit()
            if removed:
                logger.info("demo_sandboxes_cleaned_up", count=removed)
            return removed
        except Exception as exc:
            await db.rollback()
            logger.warning("demo_sandbox_cleanup_failed", error=str(exc))
            return 0


async def resolve_active_sandbox(
    db: AsyncSession, request: Request
) -> Optional[Tenant]:
    if not settings.DEMO_MODE:
        return None
    verified = verify_sandbox_cookie(request.cookies.get(SANDBOX_COOKIE_NAME))
    if verified is None:
        return None
    tid, _ = verified
    now = datetime.now(timezone.utc)
    return (
        await db.execute(
            select(Tenant).where(
                Tenant.id == tid,
                Tenant.is_demo_sandbox.is_(True),
                Tenant.is_active.is_(True),
                Tenant.sandbox_expires_at > now,
            )
        )
    ).scalar_one_or_none()


async def _resolve_template(
    db: AsyncSession, template_slug: Optional[str]
) -> Tuple[Tenant, str]:
    if template_slug is not None:
        candidates = [template_slug]
    else:
        candidates: List[str] = []
        for slug in (
            settings.DEMO_DEFAULT_TENANT_SLUG,
            DEMO_TEMPLATE_SLUG,
            _SUEDWERK_FALLBACK_SLUG,
        ):
            if slug and slug not in candidates:
                candidates.append(slug)
    for slug in candidates:
        tpl = (
            await db.execute(select(Tenant).where(Tenant.slug == slug))
        ).scalar_one_or_none()
        if tpl is not None:
            return tpl, slug
    raise DemoTemplateMissingError("Demo-Vorlage ist noch nicht initialisiert.")


async def clone_sandbox_from_template(
    db: AsyncSession, template_slug: Optional[str] = None
) -> Tuple[Tenant, float]:
    """Klont die Template-Firma inkl. vorgehashter Passwoerter in < 300 ms."""
    t0 = time.perf_counter()
    if not settings.DEMO_MODE or settings.ENVIRONMENT == "production":
        raise RuntimeError("clone_sandbox_from_template ist nur im DEMO_MODE erlaubt")

    try:
        await cleanup_expired_sandboxes(db, limit=5)
    except Exception as exc:
        # An expired sandbox this role may not remove (hardened role: no DELETE
        # on audit_log) must not cost the next caller its own sandbox. The
        # scheduler keeps trying and logs the same event.
        await db.rollback()
        logger.warning("demo_sandbox_cleanup_failed", error=str(exc))

    now = datetime.now(timezone.utc)
    active_count = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Tenant)
                .where(
                    Tenant.is_demo_sandbox.is_(True),
                    Tenant.sandbox_expires_at > now,
                )
            )
        ).scalar()
        or 0
    )
    if active_count >= MAX_ACTIVE_SANDBOXES:
        raise DemoSandboxCapacityError(
            "Derzeit sind zu viele Demo-Sandboxes aktiv — bitte in einigen Minuten erneut versuchen."
        )

    tpl, resolved_slug = await _resolve_template(db, template_slug)
    new_tid = uuid4()
    expires_at = now + timedelta(seconds=SANDBOX_TTL_SECONDS)
    sandbox_slug = f"sandbox-{uuid4().hex[:12]}"
    sandbox_name = f"{tpl.name} (Sandbox)"
    kolonne_mitglied_fks = ("kolonne_id", "user_id")

    if _is_real_postgres_session(db):
        sandbox = await clone_sandbox_bulk_postgres(
            db,
            template=tpl,
            new_tid=new_tid,
            slug=sandbox_slug,
            name=sandbox_name,
            now=now,
            expires_at=expires_at,
        )
        await apply_demo_tenant_rls(db, new_tid)
        actor_id = (
            await db.execute(
                text("SELECT id FROM mitarbeiter WHERE tenant_id = :tid LIMIT 1"),
                {"tid": new_tid},
            )
        ).scalar_one_or_none()
        await AuditRepo(db).log(
            tenant_id=new_tid,
            user_id=actor_id,
            aktion="demo_sandbox_created",
            entitaet_typ="tenant",
            entitaet_id=new_tid,
            neuer_wert={"template": resolved_slug, "expires_at": expires_at.isoformat()},
        )
        await db.flush()
    else:
        sandbox = Tenant(
            id=new_tid,
            name=sandbox_name,
            slug=sandbox_slug,
            is_active=True,
            max_users=tpl.max_users,
            subscription_tier=tpl.subscription_tier,
            is_demo_sandbox=True,
            sandbox_expires_at=expires_at,
        )
        db.add(sandbox)
        await db.flush()
        await apply_demo_tenant_rls(db, new_tid)
        await clone_sandbox_orm(
            db,
            tpl=tpl,
            sandbox=sandbox,
            now=now,
            expires_at=expires_at,
            template_slug=resolved_slug,
            dialect_name=_dialect_name(db),
            clone_attrs_fn=_clone_attrs,
            kolonne_mitglied_fks=kolonne_mitglied_fks,
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    logger.info(
        "demo_sandbox_cloned",
        sandbox_id=str(new_tid),
        template_slug=resolved_slug,
        duration_ms=elapsed_ms,
    )
    return sandbox, elapsed_ms
