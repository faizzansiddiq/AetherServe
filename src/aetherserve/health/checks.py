"""Health checks for AetherServe-wrapped servers.

A health check is any callable that returns quickly and either succeeds
or raises. :class:`HealthRegistry` runs every registered check and
aggregates the results into a single, well-defined status suitable for
a Kubernetes liveness/readiness probe or an ops dashboard.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

CheckCallable = Callable[[], object]


class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class CheckResult:
    """Outcome of a single health check run."""

    name: str
    status: HealthStatus
    detail: str = ""
    duration_seconds: float = 0.0


@dataclass
class HealthReport:
    """Aggregate outcome across every registered check."""

    status: HealthStatus
    checks: list[CheckResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "checks": [
                {
                    "name": c.name,
                    "status": c.status.value,
                    "detail": c.detail,
                    "duration_seconds": round(c.duration_seconds, 6),
                }
                for c in self.checks
            ],
        }


class HealthCheck:
    """Wraps a plain callable as a named, non-critical-by-default health
    check.

    Args:
        name: Identifier shown in health reports.
        check_fn: A zero-argument callable. Returning normally (any value,
            including ``None``) counts as healthy. Raising counts as
            unhealthy, with the exception message used as the detail.
        critical: When ``True``, this check failing forces the aggregate
            report to :attr:`HealthStatus.UNHEALTHY` rather than
            :attr:`HealthStatus.DEGRADED`.
    """

    def __init__(self, name: str, check_fn: CheckCallable, critical: bool = True) -> None:
        self.name = name
        self.check_fn = check_fn
        self.critical = critical

    def run(self) -> CheckResult:
        start = time.perf_counter()
        try:
            self.check_fn()
        except Exception as exc:  # noqa: BLE001 - any failure marks unhealthy
            duration = time.perf_counter() - start
            return CheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                detail=str(exc),
                duration_seconds=duration,
            )
        duration = time.perf_counter() - start
        return CheckResult(name=self.name, status=HealthStatus.HEALTHY, duration_seconds=duration)


class HealthRegistry:
    """Owns the set of health checks for a wrapped server and produces
    aggregate :class:`HealthReport` objects on demand."""

    def __init__(self) -> None:
        self._checks: dict[str, HealthCheck] = {}

    def register(self, name: str, check_fn: CheckCallable, critical: bool = True) -> None:
        """Register a new health check under ``name``, replacing any
        existing check with the same name."""

        self._checks[name] = HealthCheck(name=name, check_fn=check_fn, critical=critical)

    def unregister(self, name: str) -> None:
        self._checks.pop(name, None)

    def run_all(self) -> HealthReport:
        """Execute every registered check and return the aggregate report.

        Aggregation rule: if any *critical* check is unhealthy, the overall
        status is :attr:`HealthStatus.UNHEALTHY`. Otherwise, if any
        *non-critical* check is unhealthy, the overall status is
        :attr:`HealthStatus.DEGRADED`. Otherwise the server is
        :attr:`HealthStatus.HEALTHY`.
        """

        results = [check.run() for check in self._checks.values()]
        overall = HealthStatus.HEALTHY
        for check, result in zip(self._checks.values(), results):
            if result.status is HealthStatus.UNHEALTHY:
                overall = HealthStatus.UNHEALTHY if check.critical else HealthStatus.DEGRADED
                if check.critical:
                    break
        return HealthReport(status=overall, checks=results)
