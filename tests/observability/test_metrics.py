from __future__ import annotations

import unittest

from aetherserve.observability.metrics import Counter, Gauge, Histogram, MetricsRegistry


class CounterTests(unittest.TestCase):
    def test_increments_accumulate(self) -> None:
        counter = Counter("requests_total", "help text")
        counter.inc()
        counter.inc(2.0)
        self.assertEqual(counter.value(), 3.0)

    def test_labels_are_independent(self) -> None:
        counter = Counter("requests_total", "help text")
        counter.inc(labels={"tool": "a"})
        counter.inc(5.0, labels={"tool": "b"})
        self.assertEqual(counter.value(labels={"tool": "a"}), 1.0)
        self.assertEqual(counter.value(labels={"tool": "b"}), 5.0)

    def test_negative_increment_rejected(self) -> None:
        counter = Counter("requests_total", "help text")
        with self.assertRaises(ValueError):
            counter.inc(-1.0)

    def test_render_contains_help_and_type(self) -> None:
        counter = Counter("requests_total", "total requests")
        counter.inc()
        rendered = "\n".join(counter.render())
        self.assertIn("# HELP requests_total total requests", rendered)
        self.assertIn("# TYPE requests_total counter", rendered)
        self.assertIn("requests_total 1.0", rendered)


class GaugeTests(unittest.TestCase):
    def test_set_and_adjust(self) -> None:
        gauge = Gauge("in_flight", "help")
        gauge.set(5)
        gauge.inc()
        gauge.dec(2)
        self.assertEqual(gauge.value(), 4)


class HistogramTests(unittest.TestCase):
    def test_bucket_counts_are_cumulative(self) -> None:
        histogram = Histogram("latency", "help", buckets=(0.1, 0.5, 1.0))
        histogram.observe(0.05)
        histogram.observe(0.3)
        histogram.observe(0.9)
        rendered = "\n".join(histogram.render())
        self.assertIn('latency_bucket{le="0.1"} 1', rendered)
        self.assertIn('latency_bucket{le="0.5"} 2', rendered)
        self.assertIn('latency_bucket{le="1.0"} 3', rendered)
        self.assertIn("latency_count 3", rendered)

    def test_rejects_unsorted_buckets(self) -> None:
        with self.assertRaises(ValueError):
            Histogram("latency", "help", buckets=(1.0, 0.5))


class MetricsRegistryTests(unittest.TestCase):
    def test_time_tool_call_records_duration(self) -> None:
        registry = MetricsRegistry()
        with registry.time_tool_call("echo"):
            pass
        rendered = registry.render_prometheus()
        self.assertIn("aetherserve_tool_call_duration_seconds_count", rendered)
        self.assertIn('tool="echo"', rendered)

    def test_record_call_increments_by_outcome(self) -> None:
        registry = MetricsRegistry()
        registry.record_call("echo", "success")
        registry.record_call("echo", "error")
        self.assertEqual(
            registry.tool_calls_total.value(labels={"tool": "echo", "outcome": "success"}), 1.0
        )
        self.assertEqual(
            registry.tool_calls_total.value(labels={"tool": "echo", "outcome": "error"}), 1.0
        )

    def test_snapshot_reports_in_flight(self) -> None:
        registry = MetricsRegistry()
        registry.tool_calls_in_flight.inc()
        self.assertEqual(registry.snapshot()["tool_calls_in_flight"], 1.0)


if __name__ == "__main__":
    unittest.main()
