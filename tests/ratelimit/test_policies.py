from __future__ import annotations

import unittest

from aetherserve.ratelimit.policies import PolicyRegistry, RateLimitPolicy, RateLimitScope


class PolicyRegistryTests(unittest.TestCase):
    def test_unregistered_tool_returns_none(self) -> None:
        registry = PolicyRegistry()
        self.assertIsNone(registry.get_policy("unknown"))
        self.assertNotIn("unknown", registry)

    def test_set_and_get_policy(self) -> None:
        registry = PolicyRegistry()
        policy = RateLimitPolicy(capacity=10, refill_rate=2, scope=RateLimitScope.GLOBAL)
        registry.set_policy("expensive_tool", policy)
        self.assertIn("expensive_tool", registry)
        self.assertEqual(registry.get_policy("expensive_tool"), policy)

    def test_policy_defaults_to_per_client_scope(self) -> None:
        policy = RateLimitPolicy(capacity=5, refill_rate=1)
        self.assertEqual(policy.scope, RateLimitScope.PER_CLIENT)


if __name__ == "__main__":
    unittest.main()
