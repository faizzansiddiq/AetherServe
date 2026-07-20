"""Runtime configuration for AetherServe.

Configuration is a plain :func:`dataclasses.dataclass` rather than a
third-party settings library, so the only hard runtime dependency this
package carries is the ``mcp`` SDK itself. Values can be supplied directly
in code or loaded from environment variables prefixed with
``AETHERSERVE_``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from aetherserve.core.exceptions import ConfigurationError

_ENV_PREFIX = "AETHERSERVE_"

_VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@dataclass(frozen=True, slots=True)
class RateLimitDefaults:
    """Default token-bucket parameters applied when a tool has no
    tool-specific policy registered.

    Attributes:
        capacity: Maximum number of tokens (requests) the bucket can hold.
        refill_rate: Tokens replenished per second.
    """

    capacity: float = 20.0
    refill_rate: float = 5.0

    def __post_init__(self) -> None:
        if self.capacity <= 0:
            raise ConfigurationError("rate limit capacity must be positive")
        if self.refill_rate <= 0:
            raise ConfigurationError("rate limit refill_rate must be positive")


@dataclass(frozen=True, slots=True)
class AetherServeConfig:
    """Top-level configuration object passed to :class:`~aetherserve.core.wrapper.AetherServer`.

    Attributes:
        service_name: Human-readable identifier used in logs, metrics
            labels, and health-check payloads.
        environment: Deployment environment label (e.g. ``"development"``,
            ``"staging"``, ``"production"``).
        log_level: Standard library logging level name.
        json_logs: Whether structured log lines should be emitted as JSON
            (recommended for production) or human-readable text (useful
            during local development).
        metrics_enabled: Whether tool invocations should be timed and
            counted in the metrics registry.
        health_check_enabled: Whether the health-check subsystem is active.
        tracing_enabled: Whether lightweight in-process spans are recorded
            around tool calls.
        rate_limit_defaults: Fallback rate-limit policy for tools that do
            not have an explicit policy registered.
    """

    service_name: str = "aetherserve-server"
    environment: str = "development"
    log_level: str = "INFO"
    json_logs: bool = False
    metrics_enabled: bool = True
    health_check_enabled: bool = True
    tracing_enabled: bool = True
    rate_limit_defaults: RateLimitDefaults = field(default_factory=RateLimitDefaults)

    def __post_init__(self) -> None:
        if not self.service_name.strip():
            raise ConfigurationError("service_name must not be empty")
        if self.log_level.upper() not in _VALID_LOG_LEVELS:
            raise ConfigurationError(
                f"log_level must be one of {sorted(_VALID_LOG_LEVELS)}, "
                f"got {self.log_level!r}"
            )

    @classmethod
    def from_env(cls, **overrides: object) -> "AetherServeConfig":
        """Build a config from ``AETHERSERVE_*`` environment variables.

        Explicit keyword ``overrides`` always win over environment values,
        which in turn win over the dataclass defaults. This mirrors the
        precedence order most twelve-factor deployments expect.
        """

        env_values: dict[str, object] = {}

        if (val := os.environ.get(f"{_ENV_PREFIX}SERVICE_NAME")) is not None:
            env_values["service_name"] = val
        if (val := os.environ.get(f"{_ENV_PREFIX}ENVIRONMENT")) is not None:
            env_values["environment"] = val
        if (val := os.environ.get(f"{_ENV_PREFIX}LOG_LEVEL")) is not None:
            env_values["log_level"] = val
        if (val := os.environ.get(f"{_ENV_PREFIX}JSON_LOGS")) is not None:
            env_values["json_logs"] = _as_bool(val)
        if (val := os.environ.get(f"{_ENV_PREFIX}METRICS_ENABLED")) is not None:
            env_values["metrics_enabled"] = _as_bool(val)
        if (val := os.environ.get(f"{_ENV_PREFIX}HEALTH_CHECK_ENABLED")) is not None:
            env_values["health_check_enabled"] = _as_bool(val)
        if (val := os.environ.get(f"{_ENV_PREFIX}TRACING_ENABLED")) is not None:
            env_values["tracing_enabled"] = _as_bool(val)

        merged = {**env_values, **overrides}
        return cls(**merged)  # type: ignore[arg-type]


def _as_bool(raw: str) -> bool:
    """Parse a permissive set of truthy/falsy environment variable strings."""

    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"cannot interpret {raw!r} as a boolean")
