"""
AetherServe
===========

An operations layer for Model Context Protocol (MCP) servers: metrics,
health checks, rate limiting, structured logging and lifecycle hooks —
wrapped around any MCP server built with the official Model Context
Protocol Python SDK (``mcp`` on PyPI).

AetherServe does not reimplement or fork the protocol itself. It composes
around a server instance you already built with the ``mcp`` SDK and adds
the operational concerns that production deployments need.

Author: Faizan Siddiq
"""

from importlib import metadata as _metadata

from aetherserve.core.config import AetherServeConfig
from aetherserve.core.exceptions import (
    AetherServeError,
    ConfigurationError,
    HealthCheckFailed,
    RateLimitExceeded,
)
from aetherserve.core.wrapper import AetherServer

try:
    __version__ = _metadata.version("aetherserve")
except _metadata.PackageNotFoundError:  # pragma: no cover - local/dev checkout
    __version__ = "0.0.0.dev0"

__author__ = "Faizan Siddiq"

__all__ = [
    "AetherServer",
    "AetherServeConfig",
    "AetherServeError",
    "ConfigurationError",
    "HealthCheckFailed",
    "RateLimitExceeded",
    "__version__",
]
