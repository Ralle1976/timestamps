"""Client crash and error telemetry ingest router (GDPR-redacted, rate-limited)."""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Request, status

from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS
from app.schemas.client_errors import (
    ClientErrorBatchIn,
    ClientErrorIngestResponse,
    redact_client_text,
    sanitize_route,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/client-errors", tags=[PUBLIC_TAG, "Client Telemetry"])


@router.post(
    "",
    response_model=ClientErrorIngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Batch-Ingest fuer Client- und Mobile-Wrapper-Fehlerberichte",
)
@limiter.limit(RATE_LIMITS["create"])
async def ingest_client_errors(
    request: Request,
    payload: ClientErrorBatchIn,
) -> ClientErrorIngestResponse:
    """Nimmt anonymisierte/PII-bereinigte Crash- & Fehlerberichte entgegen."""
    device_meta = {
        "platform": payload.device.platform,
        "os_version": redact_client_text(payload.device.os_version, max_len=64),
        "app_version": redact_client_text(payload.device.app_version, max_len=64),
        "build_number": redact_client_text(payload.device.build_number, max_len=64),
        "device_model": redact_client_text(payload.device.device_model, max_len=96),
        "network_type": redact_client_text(payload.device.network_type, max_len=32),
        "is_online": payload.device.is_online,
        "locale": redact_client_text(payload.device.locale, max_len=32),
    }

    for item in payload.events:
        log_fn = logger.error if item.severity == "fatal" else logger.warning
        redacted_breadcrumbs = [
            {
                "ts": bc.ts,
                "category": redact_client_text(bc.category, max_len=48),
                "message": redact_client_text(bc.message, max_len=300),
            }
            for bc in item.breadcrumbs
        ]
        log_fn(
            "client_error_reported",
            event_id=redact_client_text(item.event_id, max_len=64),
            occurred_at=item.occurred_at,
            source=item.source,
            severity=item.severity,
            error_name=redact_client_text(item.name, max_len=128),
            message=redact_client_text(item.message, max_len=1000),
            stack=redact_client_text(item.stack, max_len=2000),
            route=sanitize_route(item.route),
            component=redact_client_text(item.component, max_len=128),
            release_channel=redact_client_text(item.release_channel, max_len=64),
            breadcrumbs=redacted_breadcrumbs,
            device=device_meta,
        )

    return ClientErrorIngestResponse(
        status="accepted",
        accepted_count=len(payload.events),
    )
