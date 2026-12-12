"""
TimeStamps Backend - Metrics Endpoint
Exposes security and application metrics for monitoring.
Security event & summary routes require tenant admin authorization.
"""
from fastapi import APIRouter, Depends, Query, Response

from app.core.auth import TokenPayload, require_tenant_admin
from app.core.security_metrics import SecurityMetrics, get_prometheus_metrics

router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("/prometheus", response_class=Response)
async def prometheus_metrics():
    """Prometheus metrics endpoint (numeric counters only, no PII)."""
    metrics_text = get_prometheus_metrics()
    return Response(content=metrics_text, media_type="text/plain")


@router.get("/security/summary")
async def security_metrics_summary(
    _admin: TokenPayload = Depends(require_tenant_admin),
):
    """Get security metrics summary (tenant admin only)."""
    return {
        "metrics": SecurityMetrics.get_metrics_summary(),
        "recent_events": SecurityMetrics.get_recent_events(limit=50),
    }


@router.get("/security/events")
async def security_events(
    limit: int = Query(100, ge=1, le=500),
    _admin: TokenPayload = Depends(require_tenant_admin),
):
    """Get recent security events (tenant admin only)."""
    events = SecurityMetrics.get_recent_events(limit=limit)
    return {
        "events": events,
        "count": len(events),
    }
