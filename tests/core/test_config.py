from __future__ import annotations

import os
import unittest

from aetherserve.core.config import AetherServeConfig, RateLimitDefaults
from aetherserve.core.exceptions import ConfigurationError


class RateLimitDefaultsTests(unittest.TestCase):
    def test_rejects_non_positive_capacity(self) -> None:
        with self.assertRaises(ConfigurationError):
            RateLimitDefaults(capacity=0, refill_rate=1)

    def test_rejects_non_positive_refill_rate(self) -> None:
        with self.assertRaises(ConfigurationError):
            RateLimitDefaults(capacity=1, refill_rate=0)


class AetherServeConfigTests(unittest.TestCase):
    def test_defaults_are_valid(self) -> None:
        config = AetherServeConfig()
        self.assertEqual(config.service_name, "aetherserve-server")
        self.assertEqual(config.log_level, "INFO")

    def test_rejects_empty_service_name(self) -> None:
        with self.assertRaises(ConfigurationError):
            AetherServeConfig(service_name="   ")

    def test_rejects_invalid_log_level(self) -> None:
        with self.assertRaises(ConfigurationError):
            AetherServeConfig(log_level="VERBOSE")

    def test_from_env_reads_environment_variables(self) -> None:
        env_backup = dict(os.environ)
        try:
            os.environ["AETHERSERVE_SERVICE_NAME"] = "env-service"
            os.environ["AETHERSERVE_LOG_LEVEL"] = "DEBUG"
            os.environ["AETHERSERVE_JSON_LOGS"] = "true"
            config = AetherServeConfig.from_env()
            self.assertEqual(config.service_name, "env-service")
            self.assertEqual(config.log_level, "DEBUG")
            self.assertTrue(config.json_logs)
        finally:
            os.environ.clear()
            os.environ.update(env_backup)

    def test_from_env_overrides_take_precedence(self) -> None:
        env_backup = dict(os.environ)
        try:
            os.environ["AETHERSERVE_SERVICE_NAME"] = "env-service"
            config = AetherServeConfig.from_env(service_name="explicit-service")
            self.assertEqual(config.service_name, "explicit-service")
        finally:
            os.environ.clear()
            os.environ.update(env_backup)

    def test_from_env_rejects_unparseable_boolean(self) -> None:
        env_backup = dict(os.environ)
        try:
            os.environ["AETHERSERVE_JSON_LOGS"] = "maybe"
            with self.assertRaises(ConfigurationError):
                AetherServeConfig.from_env()
        finally:
            os.environ.clear()
            os.environ.update(env_backup)


if __name__ == "__main__":
    unittest.main()
