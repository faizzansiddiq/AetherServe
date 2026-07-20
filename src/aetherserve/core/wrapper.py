"""The AetherServer orchestration layer.

:class:`AetherServer` wraps *any* MCP server object that exposes a
``.tool()`` registration decorator and a ``.run()`` entry point — which
matches ``mcp.server.fastmcp.FastMCP`` from the official Model Context
Protocol Python SDK. It does not subclass or copy that SDK; it composes
around an instance of it, the same way a WSGI middleware wraps a WSGI
app.

For every tool registered through :meth:`AetherServer.tool`, AetherServer
transparently adds, in order:

1. A rate-limit check (:mod:`aetherserve.ratelimit`).
2. A trace span and request-id binding (:mod:`aetherserve.observability.tracing`,
   :mod:`aetherserve.observability.logging_setup`).
3. Call-duration and outcome metrics (:mod:`aetherserve.observability.metrics`).
4. ``before_tool_call`` / ``after_tool_call`` / ``tool_call_error`` lifecycle
   hooks (:mod:`aetherserve.hooks.lifecycle`).

The underlying MCP server never has to know any of this instrumentation
exists; it just sees an ordinary (possibly async) callable.
"""

from __future__ import annotations

import functools
import inspect
import logging
from typing import Any, Callable, Protocol, TypeVar

from aetherserve.core.config import AetherServeConfig
from aetherserve.core.exceptions import RateLimitExceeded
from aetherserve.health.checks import HealthRegistry
from aetherserve.hooks.lifecycle import LifecycleHooks
from aetherserve.observability import tracing
from aetherserve.observability.logging_setup import (
    bind_request_id,
    configure_logging,
    reset_request_id,
)
from aetherserve.observability.metrics import MetricsRegistry
from aetherserve.ratelimit.limiter import TokenBucketLimiter
from aetherserve.ratelimit.policies import PolicyRegistry, RateLimitScope

F = TypeVar("F", bound=Callable[..., Any])


class SupportsToolRegistration(Protocol):
    """The minimal shape AetherServer needs from an underlying MCP server.

    ``mcp.server.fastmcp.FastMCP`` satisfies this protocol; so does any
    test double used in AetherServe's own test suite.
    """

    def tool(self, *args: Any, **kwargs: Any) -> Callable[[F], F]: ...

    def run(self, *args: Any, **kwargs: Any) -> Any: ...


class AetherServer:
    """Wraps an MCP server instance with metrics, health checks, rate
    limiting, structured logging, and lifecycle hooks.

    Args:
        mcp_server: An already-constructed MCP server (e.g.
            ``mcp.server.fastmcp.FastMCP("my-server")``) satisfying
            :class:`SupportsToolRegistration`.
        config: Behavioral configuration. Defaults to
            ``AetherServeConfig()`` if omitted.

    Example:
        >>> from mcp.server.fastmcp import FastMCP
        >>> from aetherserve import AetherServer, AetherServeConfig
        >>>
        >>> raw_server = FastMCP("weather-server")
        >>> server = AetherServer(raw_server, AetherServeConfig(service_name="weather-server"))
        >>>
        >>> @server.tool()
        ... def get_forecast(city: str) -> str:
        ...     return f"Sunny in {city}"
        >>>
        >>> server.run()
    """

    def __init__(
        self,
        mcp_server: SupportsToolRegistration,
        config: AetherServeConfig | None = None,
    ) -> None:
        self.mcp_server = mcp_server
        self.config = config or AetherServeConfig()

        self.metrics = MetricsRegistry()
        self.health = HealthRegistry()
        self.hooks = LifecycleHooks()
        self.policies = PolicyRegistry()
        self.rate_limiter = TokenBucketLimiter(
            capacity=self.config.rate_limit_defaults.capacity,
            refill_rate=self.config.rate_limit_defaults.refill_rate,
        )
        self._policy_limiters: dict[str, TokenBucketLimiter] = {}

        self.logger: logging.Logger = configure_logging(
            service_name=self.config.service_name,
            level=self.config.log_level,
            json_logs=self.config.json_logs,
        )

    # -- Tool registration -------------------------------------------------

    def tool(
        self,
        *tool_args: Any,
        client_key: Callable[..., str] | None = None,
        **tool_kwargs: Any,
    ) -> Callable[[F], F]:
        """Drop-in replacement for the underlying server's ``.tool()``
        decorator that layers in AetherServe's instrumentation.

        Args:
            *tool_args, **tool_kwargs: Forwarded verbatim to the underlying
                MCP server's ``.tool()`` decorator (e.g. ``name``,
                ``description``).
            client_key: Optional callable, given the same arguments the
                tool was called with, that returns a string identifying the
                caller for ``PER_CLIENT`` rate-limit scoping. Defaults to a
                constant key, which effectively makes per-client policies
                behave like a single shared bucket unless supplied.
        """

        def decorator(fn: F) -> F:
            tool_name = tool_kwargs.get("name", getattr(fn, "__name__", "tool"))
            instrumented = self._instrument(fn, tool_name=tool_name, client_key=client_key)
            register = self.mcp_server.tool(*tool_args, **tool_kwargs)
            return register(instrumented)

        return decorator

    def _instrument(
        self,
        fn: F,
        *,
        tool_name: str,
        client_key: Callable[..., str] | None,
    ) -> F:
        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                with self._call_context(tool_name, client_key, args, kwargs):
                    return await fn(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            with self._call_context(tool_name, client_key, args, kwargs):
                return fn(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    def _call_context(
        self,
        tool_name: str,
        client_key: Callable[..., str] | None,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> "_ToolCallContext":
        key = client_key(*args, **kwargs) if client_key else "global"
        return _ToolCallContext(server=self, tool_name=tool_name, client_key=key)

    # -- Health & rate limit configuration ----------------------------------

    def set_rate_limit(
        self,
        tool_name: str,
        capacity: float,
        refill_rate: float,
        scope: RateLimitScope = RateLimitScope.PER_CLIENT,
    ) -> None:
        """Override the rate-limit policy for a specific tool."""

        from aetherserve.ratelimit.policies import RateLimitPolicy

        self.policies.set_policy(
            tool_name,
            RateLimitPolicy(capacity=capacity, refill_rate=refill_rate, scope=scope),
        )

    def add_health_check(
        self, name: str, check_fn: Callable[[], object], critical: bool = True
    ) -> None:
        """Register an additional health check beyond the built-in ones."""

        self.health.register(name, check_fn, critical=critical)

    # -- Lifecycle -----------------------------------------------------------

    def run(self, *args: Any, **kwargs: Any) -> Any:
        """Fire ``startup`` hooks, delegate to the underlying server's
        ``run()``, and fire ``shutdown`` hooks once it returns (including
        when it raises)."""

        self.hooks.dispatch("startup", server=self)
        self.logger.info("starting server", extra={"service": self.config.service_name})
        try:
            return self.mcp_server.run(*args, **kwargs)
        finally:
            self.hooks.dispatch("shutdown", server=self)
            self.logger.info("server stopped", extra={"service": self.config.service_name})


class _ToolCallContext:
    """Internal context manager applied around every instrumented tool
    call. Not part of the public API."""

    __slots__ = ("server", "tool_name", "client_key", "_span_cm", "_request_token", "_timer")

    def __init__(self, server: AetherServer, tool_name: str, client_key: str) -> None:
        self.server = server
        self.tool_name = tool_name
        self.client_key = client_key
        self._span_cm: tracing.span | None = None
        self._request_token: Any = None

    def __enter__(self) -> None:
        server = self.server

        policy = server.policies.get_policy(self.tool_name)
        capacity = policy.capacity if policy else server.config.rate_limit_defaults.capacity
        refill_rate = policy.refill_rate if policy else server.config.rate_limit_defaults.refill_rate
        scope_key = (
            self.client_key
            if (policy is None or policy.scope is RateLimitScope.PER_CLIENT)
            else "global"
        )

        limiter = server.rate_limiter
        # Honor a per-tool policy even when it differs from the server-wide
        # default bucket parameters by using a dedicated, lazily-cached
        # limiter for that tool.
        policy_diverges = policy is not None and (
            policy.capacity != server.config.rate_limit_defaults.capacity
            or policy.refill_rate != server.config.rate_limit_defaults.refill_rate
        )
        if policy_diverges:
            limiter = _make_policy_limiter(server, self.tool_name, capacity, refill_rate)

        allowed, retry_after = limiter.try_acquire(self.tool_name, scope_key)
        if not allowed:
            server.metrics.rate_limit_rejections_total.inc(labels={"tool": self.tool_name})
            raise RateLimitExceeded(scope=self.tool_name, retry_after=retry_after)

        self._request_token = bind_request_id()
        server.hooks.dispatch("before_tool_call", tool_name=self.tool_name, server=server)
        server.metrics.tool_calls_in_flight.inc()

        self._span_cm = tracing.span(self.tool_name, attributes={"tool": self.tool_name})
        self._span_cm.__enter__()
        self._timer = server.metrics.time_tool_call(self.tool_name)
        self._timer.__enter__()

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: object) -> bool:
        server = self.server
        self._timer.__exit__(exc_type, exc, tb)
        assert self._span_cm is not None
        self._span_cm.__exit__(exc_type, exc, tb)
        server.metrics.tool_calls_in_flight.dec()

        outcome = "error" if exc_type is not None else "success"
        server.metrics.record_call(self.tool_name, outcome)

        if exc_type is not None and not issubclass(exc_type, RateLimitExceeded):
            server.hooks.dispatch(
                "tool_call_error", tool_name=self.tool_name, server=server, error=exc
            )
            server.logger.error(
                "tool call failed",
                extra={"tool": self.tool_name, "error": str(exc)},
            )
        else:
            server.hooks.dispatch("after_tool_call", tool_name=self.tool_name, server=server)

        reset_request_id(self._request_token)
        return False  # never suppress exceptions


def _make_policy_limiter(
    server: AetherServer, tool_name: str, capacity: float, refill_rate: float
) -> TokenBucketLimiter:
    """Lazily create and cache a dedicated limiter for a tool whose policy
    diverges from the server-wide default bucket parameters."""

    cache = server._policy_limiters
    if tool_name not in cache:
        cache[tool_name] = TokenBucketLimiter(capacity, refill_rate)
    return cache[tool_name]
