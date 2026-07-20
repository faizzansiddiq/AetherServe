"""A minimal, dependency-free metrics registry.

This is intentionally small and self-contained rather than pulling in the
full ``prometheus_client`` package: AetherServe only needs counters,
gauges, and histograms, and exposing them in the Prometheus text
exposition format is a handful of lines. Projects that already run a
Prometheus client can bridge these values into it via
:meth:`MetricsRegistry.snapshot`.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

_DEFAULT_HISTOGRAM_BUCKETS: tuple[float, ...] = (
    0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10,
)


def _label_key(labels: dict[str, str] | None) -> tuple[tuple[str, str], ...]:
    if not labels:
        return ()
    return tuple(sorted(labels.items()))


def _format_labels(labels: tuple[tuple[str, str], ...]) -> str:
    if not labels:
        return ""
    body = ",".join(f'{key}="{value}"' for key, value in labels)
    return f"{{{body}}}"


class Counter:
    """A monotonically increasing value, e.g. total tool invocations."""

    def __init__(self, name: str, help_text: str) -> None:
        self.name = name
        self.help_text = help_text
        self._lock = threading.Lock()
        self._values: dict[tuple[tuple[str, str], ...], float] = {}

    def inc(self, amount: float = 1.0, labels: dict[str, str] | None = None) -> None:
        if amount < 0:
            raise ValueError("Counter.inc() amount must be non-negative")
        key = _label_key(labels)
        with self._lock:
            self._values[key] = self._values.get(key, 0.0) + amount

    def value(self, labels: dict[str, str] | None = None) -> float:
        with self._lock:
            return self._values.get(_label_key(labels), 0.0)

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help_text}", f"# TYPE {self.name} counter"]
        with self._lock:
            items = list(self._values.items())
        for label_key, value in items:
            lines.append(f"{self.name}{_format_labels(label_key)} {value}")
        return lines


class Gauge:
    """A value that can rise and fall, e.g. in-flight requests."""

    def __init__(self, name: str, help_text: str) -> None:
        self.name = name
        self.help_text = help_text
        self._lock = threading.Lock()
        self._values: dict[tuple[tuple[str, str], ...], float] = {}

    def set(self, value: float, labels: dict[str, str] | None = None) -> None:
        key = _label_key(labels)
        with self._lock:
            self._values[key] = value

    def inc(self, amount: float = 1.0, labels: dict[str, str] | None = None) -> None:
        key = _label_key(labels)
        with self._lock:
            self._values[key] = self._values.get(key, 0.0) + amount

    def dec(self, amount: float = 1.0, labels: dict[str, str] | None = None) -> None:
        self.inc(-amount, labels)

    def value(self, labels: dict[str, str] | None = None) -> float:
        with self._lock:
            return self._values.get(_label_key(labels), 0.0)

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help_text}", f"# TYPE {self.name} gauge"]
        with self._lock:
            items = list(self._values.items())
        for label_key, value in items:
            lines.append(f"{self.name}{_format_labels(label_key)} {value}")
        return lines


@dataclass
class _HistogramState:
    bucket_counts: list[int]
    total_count: int = 0
    total_sum: float = 0.0


class Histogram:
    """Tracks the distribution of observed values, e.g. tool call latency."""

    def __init__(
        self,
        name: str,
        help_text: str,
        buckets: tuple[float, ...] = _DEFAULT_HISTOGRAM_BUCKETS,
    ) -> None:
        if list(buckets) != sorted(buckets):
            raise ValueError("Histogram buckets must be sorted ascending")
        self.name = name
        self.help_text = help_text
        self.buckets = buckets
        self._lock = threading.Lock()
        self._states: dict[tuple[tuple[str, str], ...], _HistogramState] = {}

    def observe(self, value: float, labels: dict[str, str] | None = None) -> None:
        key = _label_key(labels)
        with self._lock:
            state = self._states.setdefault(
                key, _HistogramState(bucket_counts=[0] * len(self.buckets))
            )
            state.total_count += 1
            state.total_sum += value
            for i, upper_bound in enumerate(self.buckets):
                if value <= upper_bound:
                    state.bucket_counts[i] += 1

    def render(self) -> list[str]:
        lines = [f"# HELP {self.name} {self.help_text}", f"# TYPE {self.name} histogram"]
        with self._lock:
            items = list(self._states.items())
        for label_key, state in items:
            # state.bucket_counts[i] already holds the cumulative count of
            # observations <= self.buckets[i], since observe() increments
            # every bucket whose upper bound the value falls under.
            for upper_bound, count in zip(self.buckets, state.bucket_counts):
                bucket_labels = label_key + (("le", str(upper_bound)),)
                lines.append(f"{self.name}_bucket{_format_labels(bucket_labels)} {count}")
            inf_labels = label_key + (("le", "+Inf"),)
            lines.append(f"{self.name}_bucket{_format_labels(inf_labels)} {state.total_count}")
            lines.append(f"{self.name}_sum{_format_labels(label_key)} {state.total_sum}")
            lines.append(f"{self.name}_count{_format_labels(label_key)} {state.total_count}")
        return lines


class Timer:
    """Context manager that observes elapsed wall-clock time into a
    :class:`Histogram` on exit, regardless of whether the block raised."""

    __slots__ = ("_histogram", "_labels", "_start")

    def __init__(self, histogram: Histogram, labels: dict[str, str] | None = None) -> None:
        self._histogram = histogram
        self._labels = labels
        self._start = 0.0

    def __enter__(self) -> "Timer":
        self._start = time.perf_counter()
        return self

    def __exit__(self, *_exc_info: object) -> None:
        elapsed = time.perf_counter() - self._start
        self._histogram.observe(elapsed, self._labels)


class MetricsRegistry:
    """Central registry that owns every metric AetherServe emits.

    A single instance is normally created per :class:`~aetherserve.core.wrapper.AetherServer`
    and shared across all wrapped tools, so callers rarely construct this
    directly.
    """

    def __init__(self) -> None:
        self.tool_calls_total = Counter(
            "aetherserve_tool_calls_total",
            "Total number of MCP tool invocations, by tool and outcome.",
        )
        self.tool_call_duration_seconds = Histogram(
            "aetherserve_tool_call_duration_seconds",
            "Distribution of MCP tool call durations in seconds.",
        )
        self.tool_calls_in_flight = Gauge(
            "aetherserve_tool_calls_in_flight",
            "Number of tool calls currently executing.",
        )
        self.rate_limit_rejections_total = Counter(
            "aetherserve_rate_limit_rejections_total",
            "Total number of calls rejected due to rate limiting, by scope.",
        )

    def time_tool_call(self, tool_name: str) -> Timer:
        """Return a context manager that records call duration for ``tool_name``."""

        return Timer(self.tool_call_duration_seconds, labels={"tool": tool_name})

    def record_call(self, tool_name: str, outcome: str) -> None:
        """Increment the call counter for ``tool_name`` with the given outcome
        (typically ``"success"`` or ``"error"``)."""

        self.tool_calls_total.inc(labels={"tool": tool_name, "outcome": outcome})

    def render_prometheus(self) -> str:
        """Render every registered metric in Prometheus text exposition format."""

        lines: list[str] = []
        for metric in (
            self.tool_calls_total,
            self.tool_call_duration_seconds,
            self.tool_calls_in_flight,
            self.rate_limit_rejections_total,
        ):
            lines.extend(metric.render())
        return "\n".join(lines) + "\n"

    def snapshot(self) -> dict[str, float]:
        """Return a flat, JSON-serializable snapshot suitable for a status
        endpoint or ad-hoc debugging (as opposed to Prometheus scraping)."""

        return {
            "tool_calls_in_flight": self.tool_calls_in_flight.value(),
        }
