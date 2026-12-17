"""Structured logging configuration (structlog + stdlib/uvicorn bridge)."""
from __future__ import annotations

import logging
import sys
from typing import Any, Optional, TextIO

import structlog

from app.core.config import settings

VALID_LOG_LEVELS: dict[str, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "WARN": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

JSON_ENVIRONMENTS = frozenset({"production", "prod", "staging", "demo"})


def resolve_log_level_name(log_level: Optional[str] = None) -> str:
    """Normalize LOG_LEVEL string to a supported level name (default INFO)."""
    raw = (log_level if log_level is not None else settings.LOG_LEVEL) or "INFO"
    normalized = str(raw).strip().upper()
    if normalized == "WARN":
        return "WARNING"
    if normalized in VALID_LOG_LEVELS:
        return normalized
    return "INFO"


def resolve_log_level(log_level: Optional[str] = None) -> int:
    """Resolve LOG_LEVEL string to a Python stdlib logging integer level."""
    name = resolve_log_level_name(log_level)
    return VALID_LOG_LEVELS.get(name, logging.INFO)


def is_json_logging(environment: Optional[str] = None) -> bool:
    """Use JSON logs in production/staging/demo, Console logs in dev/test."""
    raw = environment if environment is not None else settings.ENVIRONMENT
    env = str(raw or "development").strip().lower()
    return env in JSON_ENVIRONMENTS


def configure_logging(
    log_level: Optional[str] = None,
    environment: Optional[str] = None,
    stream: Optional[TextIO] = None,
) -> None:
    """Configure structlog and bridge stdlib/uvicorn logs through ProcessorFormatter."""
    level = resolve_log_level(log_level)
    use_json = is_json_logging(environment)

    foreign_pre_chain: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.ExtraAdder(),
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
        structlog.processors.format_exc_info,
    ]

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.UnicodeDecoder(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )

    renderer: Any = (
        structlog.processors.JSONRenderer()
        if use_json
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=foreign_pre_chain,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    preserved_handlers = [
        h
        for h in root_logger.handlers
        if type(h).__name__ in {"LogCaptureHandler", "_LiveLoggingNullHandler"}
    ]
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(formatter)
    handler.setLevel(level)
    root_logger.handlers = [*preserved_handlers, handler]

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(logger_name)
        uv_logger.handlers.clear()
        uv_logger.propagate = True
        uv_logger.setLevel(level)
