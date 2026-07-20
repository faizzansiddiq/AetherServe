"""Per-tool rate limit policy configuration.

A :class:`PolicyRegistry` maps tool names to :class:`RateLimitPolicy`
objects. Tools without an explicit entry fall back to whatever default
policy the caller supplies (typically derived from
:class:`aetherserve.core.config.AetherServeConfig`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RateLimitScope(str, Enum):
    """How callers should be bucketed for a given tool."""

    GLOBAL = "global"
    """One shared bucket for every caller of this tool."""

    PER_CLIENT = "per_client"
    """One bucket per distinct client id calling this tool."""


@dataclass(frozen=True, slots=True)
class RateLimitPolicy:
    """Rate limit parameters for a single tool.

    Attributes:
        capacity: Maximum burst size (tokens in the bucket).
        refill_rate: Steady-state tokens replenished per second.
        scope: Whether the bucket is shared globally or split per client.
    """

    capacity: float
    refill_rate: float
    scope: RateLimitScope = RateLimitScope.PER_CLIENT


class PolicyRegistry:
    """Maps tool names to :class:`RateLimitPolicy` overrides."""

    def __init__(self) -> None:
        self._policies: dict[str, RateLimitPolicy] = {}

    def set_policy(self, tool_name: str, policy: RateLimitPolicy) -> None:
        self._policies[tool_name] = policy

    def get_policy(self, tool_name: str) -> RateLimitPolicy | None:
        return self._policies.get(tool_name)

    def __contains__(self, tool_name: str) -> bool:
        return tool_name in self._policies
