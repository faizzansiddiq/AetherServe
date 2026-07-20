from __future__ import annotations

import unittest

from aetherserve.hooks.lifecycle import LifecycleHooks


class LifecycleHooksTests(unittest.TestCase):
    def test_dispatch_calls_registered_hook(self) -> None:
        hooks = LifecycleHooks()
        calls: list[str] = []
        hooks.register("startup", lambda: calls.append("started"))
        hooks.dispatch("startup")
        self.assertEqual(calls, ["started"])

    def test_decorator_registration(self) -> None:
        hooks = LifecycleHooks()
        calls: list[str] = []

        @hooks.on("shutdown")
        def _on_shutdown() -> None:
            calls.append("stopped")

        hooks.dispatch("shutdown")
        self.assertEqual(calls, ["stopped"])

    def test_multiple_hooks_run_in_order(self) -> None:
        hooks = LifecycleHooks()
        order: list[int] = []
        hooks.register("startup", lambda: order.append(1))
        hooks.register("startup", lambda: order.append(2))
        hooks.dispatch("startup")
        self.assertEqual(order, [1, 2])

    def test_dispatch_passes_kwargs(self) -> None:
        hooks = LifecycleHooks()
        received = {}
        hooks.register("before_tool_call", lambda tool_name, server: received.update(
            tool_name=tool_name, server=server
        ))
        hooks.dispatch("before_tool_call", tool_name="echo", server="fake-server-obj")
        self.assertEqual(received, {"tool_name": "echo", "server": "fake-server-obj"})

    def test_failing_hook_does_not_stop_others(self) -> None:
        hooks = LifecycleHooks()
        calls: list[str] = []

        def _bad_hook() -> None:
            raise RuntimeError("boom")

        hooks.register("startup", _bad_hook)
        hooks.register("startup", lambda: calls.append("still ran"))
        hooks.dispatch("startup")  # should not raise
        self.assertEqual(calls, ["still ran"])

    def test_dispatch_unknown_event_is_a_no_op(self) -> None:
        hooks = LifecycleHooks()
        hooks.dispatch("nonexistent_event")  # should not raise


if __name__ == "__main__":
    unittest.main()
