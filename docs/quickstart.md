# Quickstart

## Install

```bash
pip install aetherserve
```

This installs `mcp` (the official Model Context Protocol Python SDK) as
its only required dependency.

## Wrap an existing FastMCP server

If you already have a server:

```python
from mcp.server.fastmcp import FastMCP

raw_server = FastMCP("weather-server")

@raw_server.tool()
def get_forecast(city: str) -> str:
    return f"Sunny in {city}"
```

Wrapping it takes two lines and does not require touching the tool
functions themselves — move the `@raw_server.tool()` calls to
`@server.tool()` and construct the wrapper:

```python
from aetherserve import AetherServer, AetherServeConfig

server = AetherServer(raw_server, AetherServeConfig(service_name="weather-server"))

@server.tool()
def get_forecast(city: str) -> str:
    return f"Sunny in {city}"

server.run()
```

## What you get immediately

With zero further configuration:

- **Metrics** — `server.metrics.render_prometheus()` returns call counts
  and latency histograms per tool.
- **Rate limiting** — every tool is governed by
  `AetherServeConfig.rate_limit_defaults` (20 calls burst, 5/sec
  steady-state, by default) until you override it per tool.
- **Structured logs** — every tool call is bound to a request id that
  appears on every log line emitted during that call.
- **Tracing** — each tool call opens a span you can export via
  `aetherserve.observability.tracing.set_span_exporter`.

## Next steps

- Tune rate limits per tool: see [`rate_limiting.md`](rate_limiting.md).
- Add health checks for your dependencies: see
  [`health_checks.md`](health_checks.md).
- Expose `/healthz` and `/metrics` over HTTP: see
  [`../examples/full_observability_demo.py`](../examples/full_observability_demo.py).
