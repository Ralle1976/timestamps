"""Frontend client-error telemetry intake (rate-limited, strict schema, PII-scrubbed)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
import structlog

from app.core.auth import AuthService
from app.core.limiter import limiter
from app.core.public_paths import PUBLIC_TAG
from app.core.rate_limits import RATE_LIMITS

router = APIRouter(prefix="/telemetry", tags=[PUBLIC_TAG, "Telemetry"])
logger = structlog.get_logger()

_CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]*")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_SENSITIVE_KV_RE = re.compile(
    r"(?i)([?&,\s]|^)(password|passwort|token|secret|api_key|apikey|key|authorization)=([^&\s,;]+)"
)


def sanitize_telemetry_text(
    value: Optional[str],
    *,
    max_len: int,
    single_line: bool = True,
) -> Optional[str]:
    """Strip control characters, line breaks (when single_line) and common PII/secrets."""
    if value is None:
        return None
    cleaned = _CTRL_RE.sub("", str(value))
    if single_line:
        cleaned = cleaned.replace("\r", " ").replace("\n", " ").strip()
    else:
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return None
    cleaned = _BEARER_RE.sub("Bearer [redacted]", cleaned)
    cleaned = _JWT_RE.sub("[jwt]", cleaned)
    cleaned = _EMAIL_RE.sub("[email]", cleaned)
    cleaned = _SENSITIVE_KV_RE.sub(r"\1\2=***", cleaned)
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len]
    return cleaned


def sanitize_route_path(route: Optional[str]) -> Optional[str]:
    """Keep only route pathname without query/hash tokens, scrubbed and capped."""
    if route is None:
        return None
    base = str(route).split("?", 1)[0].split("#", 1)[0]
    return sanitize_telemetry_text(base, max_len=200, single_line=True)


class TelemetryBreadcrumb(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ts: str = Field(..., min_length=1, max_length=40)
    kind: Literal["route", "click", "api_error", "info"]
    target: str = Field(..., min_length=1, max_length=200)
    detail: Optional[str] = Field(default=None, max_length=300)
    status_code: Optional[int] = Field(default=None, ge=100, le=599)
    request_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("ts", "target", mode="before")
    @classmethod
    def _strip_required(cls, v: Any) -> Any:
        if isinstance(v, str):
            return _CTRL_RE.sub("", v).strip()
        return v


class ClientErrorReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "react_error_boundary",
        "window_error",
        "unhandled_rejection",
        "api_error",
    ] = "window_error"
    message: str = Field(..., min_length=1, max_length=500)
    name: Optional[str] = Field(default=None, max_length=120)
    stack: Optional[str] = Field(default=None, max_length=4000)
    component_stack: Optional[str] = Field(default=None, max_length=2000)
    route: Optional[str] = Field(default=None, max_length=200)
    request_id: Optional[str] = Field(default=None, max_length=64)
    release: Optional[str] = Field(default=None, max_length=64)
    user_agent: Optional[str] = Field(default=None, max_length=256)
    breadcrumbs: List[TelemetryBreadcrumb] = Field(default_factory=list, max_length=50)

    @field_validator("message", mode="before")
    @classmethod
    def _strip_message(cls, v: Any) -> Any:
        if isinstance(v, str):
            return _CTRL_RE.sub("", v).strip()
        return v


class ClientErrorAck(BaseModel):
    accepted: bool = True
    request_id: Optional[str] = None


def _optional_auth_context(
    request: Request,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    auth_header = request.headers.get("Authorization") or ""
    parts = auth_header.split()
    if len(parts) == 2 and parts[0] == "Bearer" and parts[1]:
        try:
            payload = AuthService.decode_token(parts[1])
            return (
                str(payload.tenant_id) if payload.tenant_id else None,
                str(payload.user_id) if payload.user_id else None,
                str(payload.role) if payload.role else None,
            )
        except Exception:
            return (None, None, None)
    return (None, None, None)


@router.post(
    "/client-errors",
    response_model=ClientErrorAck,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit(RATE_LIMITS["telemetry"])
async def report_client_error(
    request: Request,
    report: ClientErrorReport,
) -> ClientErrorAck:
    """Receive sanitized frontend crash/error reports with breadcrumbs."""
    server_request_id = (
        getattr(getattr(request, "state", None), "request_id", None)
        or structlog.contextvars.get_contextvars().get("request_id")
    )
    tenant_id, user_id, role = _optional_auth_context(request)

    sanitized_breadcrumbs: List[Dict[str, Any]] = []
    for bc in report.breadcrumbs[-50:]:
        item: Dict[str, Any] = {
            "ts": sanitize_telemetry_text(bc.ts, max_len=40, single_line=True),
            "kind": bc.kind,
            "target": (
                sanitize_route_path(bc.target)
                if bc.kind == "route"
                else sanitize_telemetry_text(bc.target, max_len=200, single_line=True)
            ),
        }
        if bc.detail is not None:
            item["detail"] = sanitize_telemetry_text(bc.detail, max_len=300, single_line=True)
        if bc.status_code is not None:
            item["status_code"] = bc.status_code
        if bc.request_id is not None:
            item["request_id"] = sanitize_telemetry_text(bc.request_id, max_len=64, single_line=True)
        sanitized_breadcrumbs.append(item)

    log_kwargs: Dict[str, Any] = {
        "error_kind": report.kind,
        "error_name": sanitize_telemetry_text(report.name, max_len=120, single_line=True),
        "error_message": sanitize_telemetry_text(report.message, max_len=500, single_line=True),
        "route": sanitize_route_path(report.route),
        "client_request_id": sanitize_telemetry_text(report.request_id, max_len=64, single_line=True),
        "release": sanitize_telemetry_text(report.release, max_len=64, single_line=True),
        "user_agent": sanitize_telemetry_text(
            report.user_agent or request.headers.get("User-Agent"),
            max_len=256,
            single_line=True,
        ),
        "stack": sanitize_telemetry_text(report.stack, max_len=4000, single_line=False),
        "component_stack": sanitize_telemetry_text(
            report.component_stack, max_len=2000, single_line=False
        ),
        "breadcrumb_count": len(sanitized_breadcrumbs),
        "breadcrumbs": sanitized_breadcrumbs,
        "client": request.client.host if request.client else None,
    }
    if tenant_id is not None:
        log_kwargs["tenant_id"] = tenant_id
    if user_id is not None:
        log_kwargs["user_id"] = user_id
    if role is not None:
        log_kwargs["role"] = role

    logger.error("frontend_client_error", **log_kwargs)
    return ClientErrorAck(accepted=True, request_id=server_request_id)
