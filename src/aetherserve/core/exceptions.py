"""Exception hierarchy for AetherServe.

Every error raised by this package inherits from :class:`AetherServeError`
so callers can catch a single base class when they don't need to
distinguish the failure mode.
"""

from __future__ import annotations


class AetherServeError(Exception):
    """Base class for all AetherServe errors."""


class ConfigurationError(AetherServeError):
    """Raised when :class:`~aetherserve.core.config.AetherServeConfig` is
    constructed with an invalid or contradictory set of values."""


class RateLimitExceeded(AetherServeError):
    """Raised when a caller has exceeded the configured rate limit for a
    tool, resource, or the server as a whole.

    Attributes:
        scope: The rate-limit scope that was violated (e.g. a tool name,
            client id, or ``"global"``).
        retry_after: Suggested number of seconds the caller should wait
            before retrying, if known.
    """

    def __init__(self, scope: str, retry_after: float | None = None) -> None:
        self.scope = scope
        self.retry_after = retry_after
        message = f"rate limit exceeded for scope '{scope}'"
        if retry_after is not None:
            message += f" (retry after {retry_after:.2f}s)"
        super().__init__(message)


class HealthCheckFailed(AetherServeError):
    """Raised by strict health-check consumers when one or more registered
    checks report an unhealthy status.

    Attributes:
        failing_checks: Names of the health checks that did not pass.
    """

    def __init__(self, failing_checks: list[str]) -> None:
        self.failing_checks = failing_checks
        joined = ", ".join(failing_checks) if failing_checks else "<unknown>"
        super().__init__(f"health check(s) failed: {joined}")
