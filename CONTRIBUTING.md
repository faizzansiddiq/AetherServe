# Contributing to AetherServe

Thanks for your interest in improving AetherServe. This document covers
the practical workflow; see [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) for
community expectations.

## Getting set up

```bash
git clone https://github.com/faizansiddiq/aetherserve.git
cd aetherserve
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,examples]"
```

## Before you open a pull request

1. **Tests pass.** Run `pytest` from the repository root. New behavior
   needs new tests; bug fixes need a regression test that fails before
   the fix and passes after.
2. **Types check.** Run `mypy src/aetherserve`. AetherServe's public API
   is fully type-hinted; please keep it that way.
3. **Lint is clean.** Run `ruff check .`.
4. **Docs stay in sync.** If you change public behavior, update the
   relevant file under `docs/` and, if it affects the module map or
   request lifecycle, `ARCHITECTURE.md`.

## Project layout

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the module map and the
request-lifecycle diagram. In short:

- `src/aetherserve/core/` — configuration, exceptions, and the
  `AetherServer` composition root.
- `src/aetherserve/observability/` — metrics, logging, tracing.
- `src/aetherserve/health/` — health-check registry and HTTP mapping.
- `src/aetherserve/ratelimit/` — token-bucket limiter and policies.
- `src/aetherserve/hooks/` — lifecycle event pub/sub.
- `tests/` mirrors `src/aetherserve/` one-to-one; `tests/fakes/` holds the
  in-repo `FakeFastMCP` test double used so the suite doesn't need a live
  MCP connection.

## Commit style

Small, focused commits with an imperative summary line (`Add per-tool
rate limit override`, not `Added` or `Adding`) are preferred over large
mixed commits. Reference an issue number when one exists.

## Reporting bugs

Open an issue using the bug report template
(`.github/ISSUE_TEMPLATE/bug_report.md`) and include a minimal
reproduction if at all possible — a failing test is the fastest path to a
fix.

## Security issues

Please do not open a public issue for a security vulnerability. See
[`SECURITY.md`](SECURITY.md) for the reporting process.
