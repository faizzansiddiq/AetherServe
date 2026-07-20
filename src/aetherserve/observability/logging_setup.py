"""Structured logging for AetherServe-wrapped servers.

Provides a JSON log formatter and a context variable used to correlate
every log line emitted during a single tool invocation with a request id,
without callers having to thread that id through every function
signature by hand.
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from contextvars import ContextVar, Token
from datetime import datetime, timezone

_request_id_var: ContextVar[str | None] = ContextVar("aetherserve_request_id", default=None)

_RESERVED_LOG_RECORD_ATTRS = {
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "taskName", "message",
}


def new_request_id() -> str:
    """Generate a short, sortable-enough request id for log correlation."""

    return uuid.uuid4().hex[:16]


def bind_request_id(request_id: str | None = None) -> Token[str | None]:
    """Bind ``request_id`` (or a freshly generated one) to the current
    context. Returns a token that must be passed to
    :func:`reset_request_id` to restore the previous value."""

    return _request_id_var.set(request_id or new_request_id())


def reset_request_id(token: Token[str | None]) -> None:
    """Undo a previous call to :func:`bind_request_id`."""

    _request_id_var.reset(token)


def current_request_id() -> str | None:
    """Return the request id bound to the current context, if any."""

    return _request_id_var.get()


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current_request_id() or "-"
        return True


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        extras = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _RESERVED_LOG_RECORD_ATTRS and not key.startswith("_")
            and key not in payload
        }
        if extras:
            payload["extra"] = extras
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class _TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | req=%(request_id)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )


def configure_logging(
    service_name: str,
    level: str = "INFO",
    json_logs: bool = False,
) -> logging.Logger:
    """Configure and return the root AetherServe logger.

    This attaches a single stream handler to a logger named after
    ``service_name`` (under the ``aetherserve`` namespace) so repeated calls
    from tests or hot-reloads don't accumulate duplicate handlers.
    """

    logger = logging.getLogger(f"aetherserve.{service_name}")
    logger.setLevel(level.upper())
    logger.propagate = False

    # Idempotent: clear any handlers from a previous configure_logging call.
    for handler in list(logger.handlers):
        logger.removeHandler(handler)

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.addFilter(_RequestIdFilter())
    handler.setFormatter(_JsonFormatter() if json_logs else _TextFormatter())
    logger.addHandler(handler)

    return logger
