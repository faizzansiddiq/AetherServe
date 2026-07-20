from __future__ import annotations

import io
import json
import logging
import unittest

from aetherserve.observability.logging_setup import (
    bind_request_id,
    configure_logging,
    current_request_id,
    reset_request_id,
)


class LoggingSetupTests(unittest.TestCase):
    def test_json_logs_are_valid_json_with_request_id(self) -> None:
        logger = configure_logging("test-service", level="INFO", json_logs=True)
        stream = io.StringIO()
        logger.handlers[0].stream = stream

        token = bind_request_id("abc123")
        try:
            logger.info("hello world", extra={"custom_field": "value"})
        finally:
            reset_request_id(token)

        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["message"], "hello world")
        self.assertEqual(payload["request_id"], "abc123")
        self.assertEqual(payload["level"], "INFO")
        self.assertEqual(payload["extra"]["custom_field"], "value")

    def test_text_logs_include_request_id(self) -> None:
        logger = configure_logging("test-service-text", level="INFO", json_logs=False)
        stream = io.StringIO()
        logger.handlers[0].stream = stream

        token = bind_request_id("req-42")
        try:
            logger.info("plain text line")
        finally:
            reset_request_id(token)

        output = stream.getvalue()
        self.assertIn("req=req-42", output)
        self.assertIn("plain text line", output)

    def test_repeated_configure_does_not_duplicate_handlers(self) -> None:
        logger_a = configure_logging("idempotent-service")
        logger_b = configure_logging("idempotent-service")
        self.assertIs(logger_a, logger_b)
        self.assertEqual(len(logger_b.handlers), 1)

    def test_request_id_defaults_to_none_outside_context(self) -> None:
        self.assertIsNone(current_request_id())


if __name__ == "__main__":
    unittest.main()
