from __future__ import annotations

import unittest

from aetherserve.health.checks import HealthRegistry, HealthStatus


class HealthRegistryTests(unittest.TestCase):
    def test_all_healthy_by_default(self) -> None:
        registry = HealthRegistry()
        registry.register("ping", lambda: None)
        report = registry.run_all()
        self.assertEqual(report.status, HealthStatus.HEALTHY)
        self.assertEqual(report.checks[0].status, HealthStatus.HEALTHY)

    def test_critical_failure_marks_unhealthy(self) -> None:
        registry = HealthRegistry()
        registry.register("db", lambda: (_ for _ in ()).throw(RuntimeError("db down")), critical=True)
        report = registry.run_all()
        self.assertEqual(report.status, HealthStatus.UNHEALTHY)
        self.assertEqual(report.checks[0].detail, "db down")

    def test_non_critical_failure_marks_degraded(self) -> None:
        registry = HealthRegistry()
        registry.register(
            "cache", lambda: (_ for _ in ()).throw(RuntimeError("cache miss")), critical=False
        )
        report = registry.run_all()
        self.assertEqual(report.status, HealthStatus.DEGRADED)

    def test_critical_failure_overrides_degraded(self) -> None:
        registry = HealthRegistry()
        registry.register(
            "cache", lambda: (_ for _ in ()).throw(RuntimeError("cache miss")), critical=False
        )
        registry.register(
            "db", lambda: (_ for _ in ()).throw(RuntimeError("db down")), critical=True
        )
        report = registry.run_all()
        self.assertEqual(report.status, HealthStatus.UNHEALTHY)

    def test_unregister_removes_check(self) -> None:
        registry = HealthRegistry()
        registry.register("temp", lambda: None)
        registry.unregister("temp")
        report = registry.run_all()
        self.assertEqual(report.checks, [])

    def test_to_dict_shape(self) -> None:
        registry = HealthRegistry()
        registry.register("ping", lambda: None)
        payload = registry.run_all().to_dict()
        self.assertEqual(payload["status"], "healthy")
        self.assertEqual(payload["checks"][0]["name"], "ping")


if __name__ == "__main__":
    unittest.main()
