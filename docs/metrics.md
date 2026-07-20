# Metrics

`aetherserve.observability.metrics` is a small, dependency-free metrics
registry: `Counter`, `Gauge`, and `Histogram`, plus a `MetricsRegistry`
that owns the specific metrics AetherServe emits automatically.

## Built-in metrics

Every `AetherServer` instance exposes `server.metrics` with these
pre-registered metrics:

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `aetherserve_tool_calls_total` | Counter | `tool`, `outcome` | Total tool invocations, split by `success`/`error` |
| `aetherserve_tool_call_duration_seconds` | Histogram | `tool` | Distribution of call durations |
| `aetherserve_tool_calls_in_flight` | Gauge | — | Calls currently executing |
| `aetherserve_rate_limit_rejections_total` | Counter | `tool` | Calls rejected by the rate limiter |

## Reading metrics

```python
text = server.metrics.render_prometheus()
```

`render_prometheus()` returns the standard Prometheus text exposition
format, ready to be returned from an HTTP `/metrics` endpoint (see
`examples/full_observability_demo.py` for a Starlette wiring).

For non-Prometheus consumers, `server.metrics.snapshot()` returns a flat
JSON-serializable dict of a few headline gauges, useful for a lightweight
status page.

## Adding your own metrics

Nothing stops you from creating additional `Counter` / `Gauge` /
`Histogram` instances alongside the built-in ones:

```python
from aetherserve.observability.metrics import Counter

cache_hits = Counter("myapp_cache_hits_total", "Cache hits by cache name")

@server.tool()
def lookup(key: str) -> str:
    if key in cache:
        cache_hits.inc(labels={"cache": "lookup"})
    ...
```

You are responsible for including custom metrics in whatever text you
serve from `/metrics` — concatenate `"\n".join(cache_hits.render())` with
`server.metrics.render_prometheus()`.

## Design note

This registry intentionally does not depend on `prometheus_client`. The
text-exposition format is simple enough to implement directly, and doing
so keeps AetherServe's only required dependency at `mcp`. If your
application already uses `prometheus_client`, you can either use its
`Counter`/`Histogram` types directly instead of AetherServe's (both
implementations are safe to run side by side), or read AetherServe's
values via `MetricsRegistry.snapshot()` and re-emit them through your
existing client.
