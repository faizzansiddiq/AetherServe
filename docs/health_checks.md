# Health Checks

`aetherserve.health` lets you register named checks and aggregate them
into a single status suitable for a Kubernetes liveness/readiness probe
or an internal ops dashboard.

## Registering a check

```python
def database_ping() -> None:
    connection.execute("SELECT 1")  # raise on failure

server.add_health_check("database", database_ping, critical=True)
```

A check is any zero-argument callable:

- Returning normally (any value, including `None`) means **healthy**.
- Raising any exception means **unhealthy**; the exception's message
  becomes the check's `detail`.

## Critical vs. non-critical

Each check has a `critical` flag (default `True`):

- A failing **critical** check forces the aggregate status to
  `unhealthy`.
- A failing **non-critical** check only downgrades the aggregate status
  to `degraded` (unless a critical check has also failed).
- If nothing fails, the aggregate status is `healthy`.

```python
server.add_health_check("database", database_ping, critical=True)
server.add_health_check("optional_cache", cache_ping, critical=False)
```

If `database_ping` fails, the server reports `unhealthy` regardless of
the cache's status. If only `cache_ping` fails, the server reports
`degraded` — still serving traffic, just running without that
optional dependency.

## Running checks

```python
report = server.health.run_all()
report.status        # HealthStatus.HEALTHY / DEGRADED / UNHEALTHY
report.to_dict()      # JSON-serializable summary, including per-check detail
```

## HTTP mapping

`aetherserve.health.endpoint.health_response` maps a `HealthRegistry`
straight to an `(http_status_code, json_body)` pair:

| Aggregate status | HTTP status |
|---|---|
| `healthy` | 200 |
| `degraded` | 200 |
| `unhealthy` | 503 |

A degraded server still returns 200 because it is serving traffic, just
with reduced capability; an unhealthy server returns 503 so load
balancers and orchestrators stop routing traffic to it. See
`examples/full_observability_demo.py` for wiring this into Starlette;
the same tuple maps just as directly onto Flask, FastAPI, or a bare
`http.server` handler.
