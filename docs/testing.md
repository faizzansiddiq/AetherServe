# Testing

## Running the suite

```bash
pip install -e ".[dev]"
pytest
```

The suite is also runnable with plain `unittest` (no `pytest` install
required) since every test module is written as a `unittest.TestCase`:

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

## Layout

`tests/` mirrors `src/aetherserve/` one-to-one:

```
tests/
├── core/            # config, exceptions, and the AetherServer wrapper itself
├── observability/    # metrics, logging, tracing
├── health/           # health-check registry and HTTP mapping
├── ratelimit/         # token bucket and policy registry
├── hooks/             # lifecycle event dispatch
└── fakes/
    └── fake_fastmcp.py
```

## Why a fake MCP server instead of the real SDK

AetherServe's test suite is concerned with *its own* orchestration logic
— does the rate limiter reject the right calls, do lifecycle hooks fire
in the right order, does the metrics registry record the right outcome —
not with the Model Context Protocol wire format itself. That is already
covered by the official SDK's own extensive test suite.

`tests/fakes/fake_fastmcp.py` implements just enough of
`mcp.server.fastmcp.FastMCP`'s public surface — a `.tool()` registration
decorator and a `.run()` entry point — for `AetherServer` to wrap it and
for tests to invoke registered tools directly:

```python
from tests.fakes.fake_fastmcp import FakeFastMCP
from aetherserve import AetherServer, AetherServeConfig

fake = FakeFastMCP()
server = AetherServer(fake, AetherServeConfig(log_level="CRITICAL"))

@server.tool()
def echo(value: str) -> str:
    return value

fake.tools["echo"]("hi")  # invoke the instrumented function directly
```

This keeps the unit tests fast, deterministic, and independent of network
access or a running MCP client — while `examples/` shows the real SDK in
use for anyone who wants to exercise AetherServe against an actual
`FastMCP` instance end to end.

## Coverage

```bash
pytest --cov --cov-report=term-missing
```

CI runs this on every push and pull request across Python 3.10–3.13 (see
`.github/workflows/ci.yml`).
