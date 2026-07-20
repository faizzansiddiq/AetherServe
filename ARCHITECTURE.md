# Architecture

## Design goal

AetherServe adds operational instrumentation to an MCP server **by
composition, not inheritance or forking.** `AetherServer` holds a
reference to an underlying server object and re-exposes a `.tool()`
decorator and a `.run()` method with the same shape as the SDK's, so
switching a project from raw `FastMCP` to `AetherServer` is a two-line
change:

```diff
- server = FastMCP("my-server")
+ raw_server = FastMCP("my-server")
+ server = AetherServer(raw_server, AetherServeConfig(service_name="my-server"))
```

## Request lifecycle

Every call to a tool registered through `AetherServer.tool()` passes
through a single ordered pipeline before reaching your function:

```
                     ┌────────────────────────────────────────────┐
 caller ─────────────▶  1. Rate limit check (ratelimit.limiter)   │
                     │     └─ raises RateLimitExceeded on reject  │
                     ├────────────────────────────────────────────┤
                     │  2. Bind request id (observability.logging) │
                     │  3. before_tool_call hook (hooks.lifecycle) │
                     │  4. Open trace span   (observability.tracing)
                     │  5. Start duration timer (observability.metrics)
                     ├────────────────────────────────────────────┤
                     │        >>> your tool function runs <<<     │
                     ├────────────────────────────────────────────┤
                     │  6. Stop timer, close span                  │
                     │  7. Record outcome counter (success/error)  │
                     │  8. after_tool_call / tool_call_error hook  │
                     │  9. Reset request id                        │
                     └────────────────────────────────────────────┘
                                       │
                                       ▼
                          underlying mcp_server.tool()
                          (the real FastMCP registration)
```

This pipeline lives in `aetherserve/core/wrapper.py`, specifically the
`_ToolCallContext` context manager, so the ordering above is enforced in
one place rather than scattered across the codebase.

## Module map

```
src/aetherserve/
├── core/
│   ├── config.py       # AetherServeConfig — dataclass, no third-party settings lib
│   ├── exceptions.py   # AetherServeError and its subclasses
│   └── wrapper.py       # AetherServer — the composition root described above
├── observability/
│   ├── metrics.py       # Counter / Gauge / Histogram / MetricsRegistry
│   ├── logging_setup.py # JSON/text logging + request-id correlation
│   └── tracing.py       # Lightweight nested spans, pluggable exporter
├── health/
│   ├── checks.py        # HealthCheck / HealthRegistry / HealthReport
│   └── endpoint.py       # HealthReport -> (http_status_code, json_body)
├── ratelimit/
│   ├── limiter.py        # TokenBucket / TokenBucketLimiter
│   └── policies.py       # RateLimitPolicy / PolicyRegistry / RateLimitScope
├── hooks/
│   └── lifecycle.py      # LifecycleHooks — startup/shutdown/tool-call pub/sub
└── cli.py                 # `aetherserve run <module>:<attribute>`
```

## Why no third-party settings/metrics libraries?

`AetherServeConfig` is a plain `dataclasses.dataclass` rather than a
Pydantic `BaseSettings` model, and the metrics registry is a from-scratch
Counter/Gauge/Histogram implementation rather than `prometheus_client`.
Both choices keep AetherServe's only hard runtime dependency at `mcp`
itself — a deliberate trade-off so adopting AetherServe never means
resolving a second settings/metrics library's transitive dependencies
against whatever your host application already uses. Bridging the
in-process metrics into a real Prometheus client, if you already run one,
is a few lines using `MetricsRegistry.snapshot()` or by reading the
individual `Counter`/`Gauge`/`Histogram` values directly.

## Why the rate limiter is a token bucket

Token buckets allow short bursts (useful for interactive tool calls where
a client might legitimately fire off a handful of related requests) while
still enforcing a steady-state rate over time, and they are cheap to keep
per-key without needing a background sweep/cleanup task — refill is
computed lazily on each `try_acquire()` call based on elapsed wall-clock
time (see `TokenBucket._refill_locked`).

## Extensibility points

- **Tracing exporter** — `aetherserve.observability.tracing.set_span_exporter`
  lets you forward finished spans into OpenTelemetry, a log sink, or
  anywhere else, without AetherServe depending on any tracing backend
  directly.
- **Lifecycle hooks** — `server.hooks.register(event, callback)` or the
  `@server.hooks.on(event)` decorator let you attach arbitrary behavior to
  `startup`, `shutdown`, `before_tool_call`, `after_tool_call`, and
  `tool_call_error` without modifying `AetherServer` itself.
- **Health checks** — `server.add_health_check(name, fn, critical=...)`
  accepts any zero-argument callable; there is no required base class.
