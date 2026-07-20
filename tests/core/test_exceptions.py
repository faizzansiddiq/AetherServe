from __future__ import annotations

import unittest

from aetherserve.core.exceptions import (
    AetherServeError,
    ConfigurationError,
    HealthCheckFailed,
    RateLimitExceeded,
)


class ExceptionHierarchyTests(unittest.TestCase):
    def test_all_errors_inherit_base(self) -> None:
        self.assertTrue(issubclass(ConfigurationError, AetherServeError))
        self.assertTrue(issubclass(RateLimitExceeded, AetherServeError))
        self.assertTrue(issubclass(HealthCheckFailed, AetherServeError))

    def test_rate_limit_exceeded_message_includes_retry_after(self) -> None:
        error = RateLimitExceeded(scope="my_tool", retry_after=1.5)
        self.assertIn("my_tool", str(error))
        self.assertIn("1.50s", str(error))
        self.assertEqual(error.scope, "my_tool")
        self.assertEqual(error.retry_after, 1.5)

    def test_rate_limit_exceeded_without_retry_after(self) -> None:
        error = RateLimitExceeded(scope="my_tool")
        self.assertNotIn("retry after", str(error))

    def test_health_check_failed_lists_failing_checks(self) -> None:
        error = HealthCheckFailed(failing_checks=["db", "cache"])
        self.assertIn("db", str(error))
        self.assertIn("cache", str(error))
        self.assertEqual(error.failing_checks, ["db", "cache"])


if __name__ == "__main__":
    unittest.main()
