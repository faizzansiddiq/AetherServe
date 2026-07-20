"""A fuller example wiring AetherServe's health and metrics data into a
tiny Starlette app, alongside an MCP tool server.

This shows the intended integration pattern: AetherServe stays
framework-agnostic (it hands back plain ``(status_code, dict)`` tuples
and Prometheus text), and you wire that into whatever HTTP framework
your deployment already uses.

Run with:
    pip install aetherserve mcp starlette uvicorn
    uvicorn examples.full_observability_demo:http_app --port 8080

Then, in another terminal:
    curl http://localhost:8080/healthz
    curl http://localhost:8080/metrics
"""

from __future__ import annotations

import random

from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route

from aetherserve import AetherServeConfig, AetherServer
from aetherserve.health.endpoint import health_response

raw_server = FastMCP("inventory-server")
server = AetherServer(
    raw_server,
    AetherServeConfig(service_name="inventory-server", json_logs=True),
)


def _database_reachable() -> None:
    """Stand-in for a real dependency check (e.g. a DB ping).

    Raises to signal failure; returning normally signals success, per the
    contract documented on ``HealthRegistry.register``.
    """
    if random.random() < 0.0:  # replace with a real connectivity check
        raise ConnectionError("database unreachable")


server.add_health_check("database", _database_reachable, critical=True)


@server.tool()
def check_stock(sku: str) -> str:
    """Look up (a fake) stock level for ``sku``."""
    return f"{sku}: 42 units in stock"


async def healthz(_request: object) -> JSONResponse:
    status_code, body = health_response(server.health)
    return JSONResponse(body, status_code=status_code)


async def metrics(_request: object) -> PlainTextResponse:
    return PlainTextResponse(server.metrics.render_prometheus())


http_app = Starlette(
    routes=[
        Route("/healthz", healthz),
        Route("/metrics", metrics),
    ]
)


if __name__ == "__main__":
    # The MCP tool server and the HTTP observability app run as separate
    # processes/entry points in most deployments; this block only starts
    # the MCP side for local experimentation.
    server.run()
