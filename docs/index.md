# AetherServe Documentation

- [`quickstart.md`](quickstart.md) — install AetherServe and wrap your
  first MCP server.
- [`metrics.md`](metrics.md) — Counters, gauges, histograms, and
  Prometheus exposition.
- [`health_checks.md`](health_checks.md) — registering checks and
  understanding the healthy/degraded/unhealthy aggregation rule.
- [`rate_limiting.md`](rate_limiting.md) — token buckets, scopes, and
  per-tool policy overrides.
- [`testing.md`](testing.md) — how the test suite is structured, and why
  it uses an in-repo fake MCP server instead of the real SDK.

For the internal design (the request-lifecycle pipeline, module map,
extensibility points), see [`../ARCHITECTURE.md`](../ARCHITECTURE.md) at
the repository root.
