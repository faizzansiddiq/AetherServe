from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, for `tests.*` imports

from aetherserve.core.config import AetherServeConfig
from aetherserve.core.exceptions import RateLimitExceeded
from aetherserve.core.wrapper import AetherServer
from aetherserve.ratelimit.policies import RateLimitScope
from tests.fakes.fake_fastmcp import FakeFastMCP


def _quiet_config(**overrides: object) -> AetherServeConfig:
    """A config that avoids noisy stdout during tests unless explicitly needed."""

    defaults: dict[str, object] = {"log_level": "CRITICAL"}
    defaults.update(overrides)
    return AetherServeConfig(**defaults)


class ToolRegistrationTests(unittest.TestCase):
    def test_sync_tool_is_forwarded_to_underlying_server(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool()
        def add(a: int, b: int) -> int:
            return a + b

        self.assertIn("add", fake.tools)
        self.assertEqual(fake.tools["add"](2, 3), 5)

    def test_async_tool_is_forwarded_and_awaitable(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool()
        async def add_async(a: int, b: int) -> int:
            return a + b

        result = asyncio.run(fake.tools["add_async"](2, 3))
        self.assertEqual(result, 5)

    def test_tool_kwargs_forwarded_to_underlying_decorator(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool(name="custom_name")
        def whatever() -> str:
            return "ok"

        self.assertIn("custom_name", fake.tools)


class MetricsIntegrationTests(unittest.TestCase):
    def test_successful_call_is_recorded_as_success(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool()
        def echo(value: str) -> str:
            return value

        fake.tools["echo"]("hi")
        self.assertEqual(
            server.metrics.tool_calls_total.value(labels={"tool": "echo", "outcome": "success"}),
            1.0,
        )

    def test_failed_call_is_recorded_as_error_and_reraised(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool()
        def boom() -> None:
            raise ValueError("kaboom")

        with self.assertRaises(ValueError):
            fake.tools["boom"]()

        self.assertEqual(
            server.metrics.tool_calls_total.value(labels={"tool": "boom", "outcome": "error"}),
            1.0,
        )

    def test_in_flight_gauge_returns_to_zero_after_call(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())

        @server.tool()
        def echo(value: str) -> str:
            return value

        fake.tools["echo"]("hi")
        self.assertEqual(server.metrics.tool_calls_in_flight.value(), 0)


class RateLimitIntegrationTests(unittest.TestCase):
    def test_default_policy_eventually_rejects_calls(self) -> None:
        fake = FakeFastMCP()
        config = _quiet_config()
        # Shrink the default bucket so the test doesn't need to make
        # hundreds of calls to observe a rejection.
        object.__setattr__(config.rate_limit_defaults, "capacity", 1)
        object.__setattr__(config.rate_limit_defaults, "refill_rate", 0.001)
        server = AetherServer(fake, config)

        @server.tool()
        def echo(value: str) -> str:
            return value

        fake.tools["echo"]("first call ok")
        with self.assertRaises(RateLimitExceeded):
            fake.tools["echo"]("second call rejected")

    def test_per_tool_policy_overrides_default(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        server.set_rate_limit("strict_tool", capacity=1, refill_rate=0.001, scope=RateLimitScope.GLOBAL)

        @server.tool(name="strict_tool")
        def strict() -> str:
            return "ok"

        fake.tools["strict_tool"]()
        with self.assertRaises(RateLimitExceeded):
            fake.tools["strict_tool"]()

    def test_per_client_scope_isolates_buckets_by_client_key(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        server.set_rate_limit(
            "per_client_tool", capacity=1, refill_rate=0.001, scope=RateLimitScope.PER_CLIENT
        )

        @server.tool(name="per_client_tool", client_key=lambda client_id: client_id)
        def per_client(client_id: str) -> str:
            return client_id

        fake.tools["per_client_tool"]("client-a")
        # A different client should get its own bucket and not be rejected.
        result = fake.tools["per_client_tool"]("client-b")
        self.assertEqual(result, "client-b")
        with self.assertRaises(RateLimitExceeded):
            fake.tools["per_client_tool"]("client-a")


class LifecycleIntegrationTests(unittest.TestCase):
    def test_run_fires_startup_and_shutdown_hooks(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        events: list[str] = []
        server.hooks.register("startup", lambda server: events.append("startup"))
        server.hooks.register("shutdown", lambda server: events.append("shutdown"))

        server.run()

        self.assertEqual(events, ["startup", "shutdown"])
        self.assertEqual(len(fake.run_calls), 1)

    def test_shutdown_hook_fires_even_if_run_raises(self) -> None:
        class ExplodingServer(FakeFastMCP):
            def run(self, *args: object, **kwargs: object) -> None:
                raise RuntimeError("transport crashed")

        fake = ExplodingServer()
        server = AetherServer(fake, _quiet_config())
        events: list[str] = []
        server.hooks.register("shutdown", lambda server: events.append("shutdown"))

        with self.assertRaises(RuntimeError):
            server.run()

        self.assertEqual(events, ["shutdown"])

    def test_before_and_after_tool_call_hooks_fire(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        events: list[str] = []
        server.hooks.register("before_tool_call", lambda tool_name, server: events.append(f"before:{tool_name}"))
        server.hooks.register("after_tool_call", lambda tool_name, server: events.append(f"after:{tool_name}"))

        @server.tool()
        def echo(value: str) -> str:
            return value

        fake.tools["echo"]("hi")
        self.assertEqual(events, ["before:echo", "after:echo"])

    def test_tool_call_error_hook_fires_on_exception(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        errors_seen: list[BaseException] = []
        server.hooks.register(
            "tool_call_error",
            lambda tool_name, server, error: errors_seen.append(error),
        )

        @server.tool()
        def boom() -> None:
            raise ValueError("nope")

        with self.assertRaises(ValueError):
            fake.tools["boom"]()

        self.assertEqual(len(errors_seen), 1)
        self.assertIsInstance(errors_seen[0], ValueError)


class HealthCheckIntegrationTests(unittest.TestCase):
    def test_add_health_check_is_reflected_in_report(self) -> None:
        fake = FakeFastMCP()
        server = AetherServer(fake, _quiet_config())
        server.add_health_check("always_ok", lambda: None)
        report = server.health.run_all()
        self.assertEqual(report.status.value, "healthy")


if __name__ == "__main__":
    unittest.main()
