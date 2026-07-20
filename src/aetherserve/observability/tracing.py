"""A minimal in-process tracer.

This is deliberately not an OpenTelemetry integration: it is a small,
dependency-free span tree that AetherServe uses internally to time and
attribute nested work (e.g. a tool call that fans out into sub-steps),
and that can be bridged into a real tracing backend via
:func:`set_span_exporter` if one is available.
"""

from __future__ import annotations

import time
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Callable, Optional

SpanExporter = Callable[["Span"], None]

_current_span: ContextVar[Optional["Span"]] = ContextVar("aetherserve_current_span", default=None)
_exporter: SpanExporter | None = None


def set_span_exporter(exporter: SpanExporter | None) -> None:
    """Register a callback invoked with each :class:`Span` when it finishes.

    Pass ``None`` to disable exporting (the default). This is the seam a
    consumer would use to forward spans into OpenTelemetry, Datadog, or a
    simple log line, without AetherServe depending on any of them
    directly.
    """

    global _exporter
    _exporter = exporter


@dataclass
class Span:
    """A single unit of traced work."""

    name: str
    trace_id: str
    span_id: str
    parent_span_id: str | None
    start_time: float = field(default_factory=time.perf_counter)
    end_time: float | None = None
    attributes: dict[str, object] = field(default_factory=dict)
    status: str = "ok"

    @property
    def duration_seconds(self) -> float | None:
        if self.end_time is None:
            return None
        return self.end_time - self.start_time

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def set_error(self) -> None:
        self.status = "error"


class span:
    """Context manager that starts a :class:`Span`, nesting it under the
    currently active span (if any), and exports it on exit.

    Example:
        >>> with span("resolve_weather", attributes={"city": "Lahore"}):
        ...     ...  # do work
    """

    __slots__ = ("_span", "_token", "_name", "_attributes")

    def __init__(self, name: str, attributes: dict[str, object] | None = None) -> None:
        self._name = name
        self._attributes = attributes or {}
        self._span: Span | None = None
        self._token = None

    def __enter__(self) -> Span:
        parent = _current_span.get()
        trace_id = parent.trace_id if parent else uuid.uuid4().hex
        new_span = Span(
            name=self._name,
            trace_id=trace_id,
            span_id=uuid.uuid4().hex[:16],
            parent_span_id=parent.span_id if parent else None,
            attributes=dict(self._attributes),
        )
        self._span = new_span
        self._token = _current_span.set(new_span)
        return new_span

    def __exit__(self, exc_type: type[BaseException] | None, *_rest: object) -> None:
        assert self._span is not None
        self._span.end_time = time.perf_counter()
        if exc_type is not None:
            self._span.set_error()
        _current_span.reset(self._token)  # type: ignore[arg-type]
        if _exporter is not None:
            _exporter(self._span)
