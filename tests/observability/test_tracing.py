from __future__ import annotations

import unittest

from aetherserve.observability import tracing


class TracingTests(unittest.TestCase):
    def tearDown(self) -> None:
        tracing.set_span_exporter(None)

    def test_span_records_duration_and_ok_status(self) -> None:
        with tracing.span("do_work") as sp:
            self.assertEqual(sp.name, "do_work")
            self.assertEqual(sp.status, "ok")
        self.assertIsNotNone(sp.duration_seconds)
        self.assertGreaterEqual(sp.duration_seconds, 0)

    def test_span_marks_error_on_exception(self) -> None:
        with self.assertRaises(ValueError):
            with tracing.span("failing_work") as sp:
                raise ValueError("boom")
        self.assertEqual(sp.status, "error")

    def test_nested_spans_share_trace_id(self) -> None:
        with tracing.span("outer") as outer:
            with tracing.span("inner") as inner:
                self.assertEqual(inner.trace_id, outer.trace_id)
                self.assertEqual(inner.parent_span_id, outer.span_id)

    def test_exporter_receives_finished_span(self) -> None:
        exported = []
        tracing.set_span_exporter(exported.append)
        with tracing.span("exported_work"):
            pass
        self.assertEqual(len(exported), 1)
        self.assertEqual(exported[0].name, "exported_work")


if __name__ == "__main__":
    unittest.main()
