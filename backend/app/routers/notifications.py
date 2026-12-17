"""§12.1 Active Alerts (VAPID Web-Push + Email Fallback + In-App) & §12.5 Locale Preferences."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.core.rate_limits import RATE_LIMITS
from app.core.ssrf import SSRFValidationError, validate_public_https_url
from app.db.database import get_db
from app.models.mitarbeiter import Mitarbeiter
from app.models.wave2a import SUPPORTED_LOCALES, WebPushSubscription
from app.models.zeiteintrag import Zeiteintrag
from app.services.webpush_service import compute_live_alerts, dispatch_alert_with_fallback
from app.utils.schichtpaarung import paare_pausen, paare_schichten

router = APIRouter(prefix="/notifications", tags=["Benachrichtigungen & i18n (§12.1 / §12.5)"])
BERLIN_TZ = ZoneInfo("Europe/Berlin")


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=8, max_length=2048)
    p256dh: str = Field(..., min_length=8, max_length=512)
    auth: str = Field(..., min_length=4, max_length=256)

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint_ssrf(cls, value: str) -> str:
        try:
            return validate_public_https_url(
                value, resolve_dns=True, allow_unresolvable_dns=True
            )
        except SSRFValidationError as exc:
            raise ValueError(str(exc)) from exc


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=8, max_length=2048)


class AlertPreferencesUpdate(BaseModel):
    preferred_locale: Optional[str] = Field(default=None, pattern=r"^(de|en|pl|tr|el|ar)$")
    notify_target_reached: Optional[bool] = None
    notify_arbzg_warning: Optional[bool] = None
    notify_forgot_clockout: Optional[bool] = None
    notify_forgot_clockout_hours: Optional[int] = Field(default=None, ge=1, le=24)


class TestDispatchRequest(BaseModel):
    alert_code: str = Field(..., min_length=3, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    body: str = Field(..., min_length=2, max_length=500)


@router.get("/vapid-public-key")
@limiter.limit(RATE_LIMITS["history"])
async def get_vapid_public_key(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
):
    """Return configured VAPID public key (never exposes private key)."""
    pub = settings.VAPID_PUBLIC_KEY
    return {
        "configured": bool(pub and settings.VAPID_PRIVATE_KEY),
        "public_key": pub or None,
    }


@router.post("/push-subscribe", status_code=status.HTTP_201_CREATED)
@limiter.limit(RATE_LIMITS["create"])
async def register_push_subscription(
    request: Request,
    data: PushSubscribeRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Register or reactivate browser Web-Push subscription for current user."""
    existing = (
        await db.execute(
            select(WebPushSubscription).where(
                WebPushSubscription.tenant_id == current_user.tenant_id,
                WebPushSubscription.user_id == current_user.user_id,
                WebPushSubscription.endpoint == data.endpoint,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.p256dh = data.p256dh
        existing.auth = data.auth
        existing.is_active = True
        await db.commit()
        return {"id": str(existing.id), "is_active": True}

    sub = WebPushSubscription(
        tenant_id=current_user.tenant_id,
        user_id=current_user.user_id,
        endpoint=data.endpoint,
        p256dh=data.p256dh,
        auth=data.auth,
        user_agent=request.headers.get("User-Agent"),
        is_active=True,
    )
    db.add(sub)
    await db.commit()
    return {"id": str(sub.id), "is_active": True}


@router.post("/push-unsubscribe")
@limiter.limit(RATE_LIMITS["update"])
async def unregister_push_subscription(
    request: Request,
    data: PushUnsubscribeRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate Web-Push subscription (never deletes history silently)."""
    sub = (
        await db.execute(
            select(WebPushSubscription).where(
                WebPushSubscription.tenant_id == current_user.tenant_id,
                WebPushSubscription.user_id == current_user.user_id,
                WebPushSubscription.endpoint == data.endpoint,
            )
        )
    ).scalar_one_or_none()
    if sub is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SUBSCRIPTION_NOT_FOUND")
    sub.is_active = False
    await db.commit()
    return {"id": str(sub.id), "is_active": False}


@router.get("/preferences")
@limiter.limit(RATE_LIMITS["history"])
async def get_preferences(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = current_user.mitarbeiter
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "USER_NOT_FOUND")
    return {
        "preferred_locale": getattr(m, "preferred_locale", "de") or "de",
        "supported_locales": list(SUPPORTED_LOCALES),
        "notify_target_reached": bool(getattr(m, "notify_target_reached", False)),
        "notify_arbzg_warning": bool(getattr(m, "notify_arbzg_warning", True)),
        "notify_forgot_clockout": bool(getattr(m, "notify_forgot_clockout", True)),
        "notify_forgot_clockout_hours": int(getattr(m, "notify_forgot_clockout_hours", 11)),
    }


@router.put("/preferences")
@limiter.limit(RATE_LIMITS["update"])
async def update_preferences(
    request: Request,
    data: AlertPreferencesUpdate,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = (
        await db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.id == current_user.user_id,
                Mitarbeiter.tenant_id == current_user.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "USER_NOT_FOUND")

    if data.preferred_locale is not None:
        m.preferred_locale = data.preferred_locale
    if data.notify_target_reached is not None:
        m.notify_target_reached = data.notify_target_reached
    if data.notify_arbzg_warning is not None:
        m.notify_arbzg_warning = data.notify_arbzg_warning
    if data.notify_forgot_clockout is not None:
        m.notify_forgot_clockout = data.notify_forgot_clockout
    if data.notify_forgot_clockout_hours is not None:
        m.notify_forgot_clockout_hours = data.notify_forgot_clockout_hours

    await db.commit()
    return {
        "preferred_locale": m.preferred_locale,
        "notify_target_reached": bool(m.notify_target_reached),
        "notify_arbzg_warning": bool(m.notify_arbzg_warning),
        "notify_forgot_clockout": bool(m.notify_forgot_clockout),
        "notify_forgot_clockout_hours": int(m.notify_forgot_clockout_hours),
    }


@router.get("/live-alerts")
@limiter.limit(RATE_LIMITS["history"])
async def get_live_alerts(
    request: Request,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Evaluate active §12.1 alerts (Target reached opt-in, 9:30/9:45/10:00 ArbZG, open punch)."""
    m = current_user.mitarbeiter
    if m is None:
        return {"alerts": []}

    now_utc = datetime.now(timezone.utc)
    today_local = now_utc.astimezone(BERLIN_TZ).date()
    start_window = datetime.combine(today_local, datetime.min.time(), tzinfo=BERLIN_TZ).astimezone(timezone.utc)

    entries = list(
        (
            await db.execute(
                select(Zeiteintrag)
                .where(
                    Zeiteintrag.tenant_id == current_user.tenant_id,
                    Zeiteintrag.user_id == current_user.user_id,
                    Zeiteintrag.is_storniert.is_(False),
                    Zeiteintrag.timestamp >= start_window,
                )
                .order_by(Zeiteintrag.timestamp.asc())
            )
        )
        .scalars()
        .all()
    )

    schichten, _ = paare_schichten(entries)
    pausen = paare_pausen(entries)
    pause_min = sum(
        int(((pe or now_utc) - ps).total_seconds() // 60)
        for ps, pe in pausen
    )
    gross_min = 0
    open_elapsed: Optional[int] = None
    for s, e in schichten:
        end_dt = e or now_utc
        gross_min += max(0, int((end_dt - s).total_seconds() // 60))
        if e is None:
            open_elapsed = max(0, int((now_utc - s).total_seconds() // 60))
    worked_net_min = max(0, gross_min - pause_min)

    alerts = compute_live_alerts(
        worked_today_min=worked_net_min,
        target_today_min=480,
        open_punch_elapsed_min=open_elapsed,
        notify_target_reached=bool(getattr(m, "notify_target_reached", False)),
        notify_arbzg_warning=bool(getattr(m, "notify_arbzg_warning", True)),
        notify_forgot_clockout=bool(getattr(m, "notify_forgot_clockout", True)),
        notify_forgot_clockout_hours=int(getattr(m, "notify_forgot_clockout_hours", 11)),
    )
    return {
        "worked_today_min": worked_net_min,
        "alerts": [
            {
                "code": a.code,
                "severity": a.severity,
                "elapsed_min": a.elapsed_min,
                "threshold_min": a.threshold_min,
                "metadata": a.metadata,
            }
            for a in alerts
        ],
    }


@router.post("/test-dispatch")
@limiter.limit(RATE_LIMITS["create"])
async def dispatch_test_notification(
    request: Request,
    data: TestDispatchRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Trigger test Web-Push or Email fallback (emails strictly blocked in DEMO_MODE)."""
    subs = list(
        (
            await db.execute(
                select(WebPushSubscription).where(
                    WebPushSubscription.tenant_id == current_user.tenant_id,
                    WebPushSubscription.user_id == current_user.user_id,
                    WebPushSubscription.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    email = current_user.mitarbeiter.email if current_user.mitarbeiter else None
    return await dispatch_alert_with_fallback(
        subscriptions=subs,
        user_email=email,
        alert_code=data.alert_code,
        title=data.title,
        body=data.body,
    )
