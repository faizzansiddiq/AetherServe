# Rate Limiting

`aetherserve.ratelimit` implements a thread-safe
[token bucket](https://en.wikipedia.org/wiki/Token_bucket) limiter. Every
tool registered through `AetherServer.tool()` is rate-limited
automatically.

## Why token buckets

A token bucket allows short bursts (a client legitimately firing off a
handful of related calls) while still enforcing a steady-state rate over
time. Tokens refill continuously based on elapsed wall-clock time, so
there is no background sweep task and no per-key expiry to manage —
`TokenBucket._refill_locked()` computes the refill lazily on each
`try_acquire()` call.

## Default policy

Every `AetherServeConfig` carries a `rate_limit_defaults` (capacity=20,
refill_rate=5/sec by default) applied to any tool without an explicit
policy:

```python
from aetherserve import AetherServeConfig
from aetherserve.core.config import RateLimitDefaults

config = AetherServeConfig(
    rate_limit_defaults=RateLimitDefaults(capacity=50, refill_rate=10),
)
```

## Per-tool overrides

```python
from aetherserve.ratelimit.policies import RateLimitScope

server.set_rate_limit(
    "generate_image",
    capacity=2,
    refill_rate=0.1,          # roughly one token every ten seconds
    scope=RateLimitScope.PER_CLIENT,
)
```

## Scopes

- `RateLimitScope.GLOBAL` — one shared bucket for every caller of the
  tool. Use this for a tool that hits a shared resource with a hard
  global ceiling (e.g. a third-party API with an account-wide quota).
- `RateLimitScope.PER_CLIENT` — one bucket per distinct client identity.
  Requires a `client_key` callable so AetherServe knows how to derive
  that identity from the tool's arguments:

```python
@server.tool(client_key=lambda client_id, prompt: client_id)
def generate_image(client_id: str, prompt: str) -> str:
    ...
```

If no `client_key` is supplied, `PER_CLIENT` tools effectively share a
single `"global"` bucket, since every caller resolves to the same key —
supply `client_key` whenever you actually want per-caller isolation.

## What happens on rejection

A rejected call raises `aetherserve.core.exceptions.RateLimitExceeded`,
which carries:

- `scope` — the tool name that was rate-limited.
- `retry_after` — estimated seconds until enough tokens will have
  refilled.

```python
from aetherserve.core.exceptions import RateLimitExceeded

try:
    result = generate_image(client_id="abc", prompt="a cat")
except RateLimitExceeded as exc:
    print(f"try again in {exc.retry_after:.1f}s")
```

The `aetherserve_rate_limit_rejections_total` counter (see
[`metrics.md`](metrics.md)) is incremented on every rejection, labeled by
tool name.
