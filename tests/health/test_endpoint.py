from __future__ import annotations

import unittest

from aetherserve.health.checks import HealthRegistry
from aetherserve.health.endpoint import health_response


class HealthEndpointTests(unittest.TestCase):
    def test_healthy_maps_to_200(self) -> None:
        registry = HealthRegistry()
        registry.register("ping", lambda: None)
        status_code, body = health_response(registry)
        self.assertEqual(status_code, 200)
        self.assertEqual(body["status"], "healthy")

    def test_unhealthy_maps_to_503(self) -> None:
        registry = HealthRegistry()
        registry.register("db", lambda: (_ for _ in ()).throw(RuntimeError("down")))
        status_code, body = health_response(registry)
        self.assertEqual(status_code, 503)
        self.assertEqual(body["status"], "unhealthy")

    def test_degraded_still_maps_to_200(self) -> None:
        registry = HealthRegistry()
        registry.register(
            "cache", lambda: (_ for _ in ()).throw(RuntimeError("miss")), critical=False
        )
        status_code, body = health_response(registry)
        self.assertEqual(status_code, 200)
        self.assertEqual(body["status"], "degraded")


if __name__ == "__main__":
    unittest.main()
