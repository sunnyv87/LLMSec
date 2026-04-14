"""Structured logging with tenant + request context binding.

Every log line includes ``tenant_id``, ``request_id``, ``service`` and
``cell_id`` when they are set in the logging context.
"""

from __future__ import annotations

import logging
import sys

import structlog

from .config import settings


def configure_logging(service_name: str) -> None:
    """Configure structlog + stdlib logging for a service entrypoint.

    Idempotent — safe to call multiple times.
    """
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.EventRenamer("msg"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    # Seed static fields every log will inherit.
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        service=service_name,
        env=settings.env,
        cell_id=settings.cell_id,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
