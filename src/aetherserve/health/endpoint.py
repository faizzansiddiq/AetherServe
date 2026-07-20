"""A framework-agnostic health endpoint handler.

AetherServe does not force a particular web framework on you. This module
produces a plain ``(status_code, json_body)`` pair from a
:class:`~aetherserve.health.checks.HealthRegistry`; wiring that into
Starlette, FastAPI, Flask, or a bare ``http.server`` handler is a couple of
lines, shown in ``examples/full_observability_demo.py``.
"""

from __future__ import annotations

from aetherserve.health.checks import HealthRegistry, HealthStatus

_STATUS_TO_HTTP_CODE = {
    HealthStatus.HEALTHY: 200,
    HealthStatus.DEGRADED: 200,
    HealthStatus.UNHEALTHY: 503,
}


def health_response(registry: HealthRegistry) -> tuple[int, dict[str, object]]:
    """Run all checks in ``registry`` and return ``(http_status_code, body)``.

    A degraded server still returns HTTP 200 (it is serving traffic, just
    with reduced capability); an unhealthy server returns HTTP 503 so load
    balancers and orchestrators stop routing traffic to it.
    """

    report = registry.run_all()
    return _STATUS_TO_HTTP_CODE[report.status], report.to_dict()
