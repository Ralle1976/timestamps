"""Schemas and GDPR/secret redaction helpers for client error telemetry."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ClientErrorSeverity = Literal["fatal", "error", "warn", "info"]
ClientErrorSource = Literal[
    "window_error",
    "unhandled_rejection",
    "native_bridge",
    "react_boundary",
    "network",
    "manual",
]
ClientErrorPlatform = Literal["ios", "android", "web"]

_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]*\b")
_BEARER_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{6,}")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_KV_RE = re.compile(
    r"(?i)\b(password|passwort|passwd|pin|secret|token|access_token|refresh_token|api_key|apikey|authorization|cookie)\s*([:=])\s*([^\s,&;\"']+)"
)
_QUERY_SECRET_RE = re.compile(
    r"(?i)([?&](?:token|access_token|refresh_token|code|secret|password|pin|key|auth)=)[^&#\s]+"
)
_USER_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\[^\\\s]+|/(?:home|Users)/[^/\s]+)"
)


def redact_client_text(value: str | None, *, max_len: int | None = None) -> str | None:
    """Redact credentials, JWTs, emails, and local user paths before logging."""
    if value is None:
        return None
    cleaned = _BEARER_RE.sub(r"\1 [REDACTED]", value)
    cleaned = _JWT_RE.sub("[REDACTED_JWT]", cleaned)
    cleaned = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _SECRET_KV_RE.sub(r"\1\2[REDACTED]", cleaned)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _USER_PATH_RE.sub("[REDACTED_PATH]", cleaned)
    if max_len is not None and len(cleaned) > max_len:
        return cleaned[:max_len]
    return cleaned


def sanitize_route(route: str | None) -> str | None:
    """Strip query/fragment parameters and redact sensitive segments from a route."""
    if not route:
        return None
    base = route.split("?", 1)[0].split("#", 1)[0]
    return redact_client_text(base, max_len=256)


class ClientDeviceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: ClientErrorPlatform
    os_version: str | None = Field(default=None, max_length=64)
    app_version: str | None = Field(default=None, max_length=64)
    build_number: str | None = Field(default=None, max_length=64)
    device_model: str | None = Field(default=None, max_length=96)
    network_type: str | None = Field(default=None, max_length=32)
    is_online: bool | None = None
    locale: str | None = Field(default=None, max_length=32)


class ClientErrorBreadcrumb(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ts: str = Field(..., min_length=1, max_length=64)
    category: str = Field(..., min_length=1, max_length=48)
    message: str = Field(..., min_length=1, max_length=300)


class ClientErrorItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str | None = Field(default=None, max_length=64)
    occurred_at: str = Field(..., min_length=1, max_length=64)
    source: ClientErrorSource
    severity: ClientErrorSeverity = "error"
    message: str = Field(..., min_length=1, max_length=1000)
    name: str | None = Field(default=None, max_length=128)
    stack: str | None = Field(default=None, max_length=4000)
    route: str | None = Field(default=None, max_length=256)
    component: str | None = Field(default=None, max_length=128)
    release_channel: str | None = Field(default=None, max_length=64)
    breadcrumbs: list[ClientErrorBreadcrumb] = Field(default_factory=list, max_length=20)


class ClientErrorBatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device: ClientDeviceInfo
    events: list[ClientErrorItem] = Field(..., min_length=1, max_length=20)


class ClientErrorIngestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["accepted"]
    accepted_count: int
