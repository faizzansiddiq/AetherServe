"""A minimal AetherServe example: wrap an MCP server and register one tool.

Run with:
    pip install aetherserve mcp
    python examples/basic_server.py

This wires nothing beyond the defaults: default rate limits, JSON-off
text logging, and in-process metrics you could inspect via
``server.metrics.render_prometheus()`` if you wanted to.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from aetherserve import AetherServeConfig, AetherServer

raw_server = FastMCP("greeting-server")
server = AetherServer(raw_server, AetherServeConfig(service_name="greeting-server"))


@server.tool()
def greet(name: str) -> str:
    """Return a friendly greeting for ``name``."""
    return f"Hello, {name}! This tool call was metered by AetherServe."


if __name__ == "__main__":
    server.run()
