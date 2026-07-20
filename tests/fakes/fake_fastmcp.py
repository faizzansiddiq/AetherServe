"""A tiny test double standing in for ``mcp.server.fastmcp.FastMCP``.

AetherServe's unit tests exercise the wrapping/orchestration logic in
:mod:`aetherserve.core.wrapper`, not the Model Context Protocol wire
format itself — that is the responsibility of the official SDK's own
test suite. This fake implements just enough of the SDK's public surface
(``.tool()`` as a registration decorator, ``.run()`` as an entry point)
for AetherServer to wrap it and for tests to call registered tools
directly.
"""

from __future__ import annotations

from typing import Any, Callable


class FakeFastMCP:
    """Minimal stand-in for ``FastMCP`` used only in AetherServe's test suite."""

    def __init__(self, name: str = "fake-server") -> None:
        self.name = name
        self.tools: dict[str, Callable[..., Any]] = {}
        self.run_calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def tool(self, *_args: Any, name: str | None = None, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.tools[name or fn.__name__] = fn
            return fn

        return decorator

    def run(self, *args: Any, **kwargs: Any) -> str:
        self.run_calls.append((args, kwargs))
        return "ran"
