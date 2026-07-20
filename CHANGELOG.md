# Changelog

All notable changes to AetherServe are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Nothing yet.

## [0.1.0] - 2026-07-18

### Added
- Initial public release.
- `AetherServer`: composition-based wrapper around any MCP server exposing
  `.tool()` and `.run()` (matches `mcp.server.fastmcp.FastMCP`).
- `aetherserve.observability`: dependency-free `Counter` / `Gauge` /
  `Histogram` metrics with Prometheus text exposition, JSON/text structured
  logging with automatic request-id correlation, and lightweight nested
  tracing spans with a pluggable exporter hook.
- `aetherserve.health`: named health checks with critical/non-critical
  aggregation into `healthy` / `degraded` / `unhealthy`, and a
  framework-agnostic HTTP status mapping.
- `aetherserve.ratelimit`: thread-safe token-bucket limiter, global or
  per-client scoping, and per-tool policy overrides via
  `AetherServer.set_rate_limit`.
- `aetherserve.hooks`: `startup` / `shutdown` / `before_tool_call` /
  `after_tool_call` / `tool_call_error` lifecycle event dispatch.
- `aetherserve` CLI entry point (`aetherserve run <module>:<attribute>`).
- Examples: `basic_server.py`, `rate_limited_server.py`,
  `full_observability_demo.py` (Starlette `/healthz` and `/metrics`).
- Full unit test suite (69 tests) covering every subsystem, including an
  in-repo `FakeFastMCP` test double so tests do not require a live MCP
  connection.

[Unreleased]: https://github.com/faizansiddiq/aetherserve/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/faizansiddiq/aetherserve/releases/tag/v0.1.0
