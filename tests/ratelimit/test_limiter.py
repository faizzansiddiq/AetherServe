from __future__ import annotations

import time
import unittest

from aetherserve.ratelimit.limiter import TokenBucket, TokenBucketLimiter


class TokenBucketTests(unittest.TestCase):
    def test_allows_up_to_capacity(self) -> None:
        bucket = TokenBucket(capacity=3, refill_rate=1)
        for _ in range(3):
            allowed, retry_after = bucket.try_acquire()
            self.assertTrue(allowed)
            self.assertEqual(retry_after, 0.0)

    def test_rejects_beyond_capacity(self) -> None:
        bucket = TokenBucket(capacity=1, refill_rate=0.001)
        allowed, _ = bucket.try_acquire()
        self.assertTrue(allowed)
        allowed, retry_after = bucket.try_acquire()
        self.assertFalse(allowed)
        self.assertGreater(retry_after, 0)

    def test_refills_over_time(self) -> None:
        bucket = TokenBucket(capacity=1, refill_rate=100)  # fast refill for a quick test
        bucket.try_acquire()
        time.sleep(0.02)
        allowed, _ = bucket.try_acquire()
        self.assertTrue(allowed)

    def test_rejects_invalid_parameters(self) -> None:
        with self.assertRaises(ValueError):
            TokenBucket(capacity=0, refill_rate=1)
        with self.assertRaises(ValueError):
            TokenBucket(capacity=1, refill_rate=0)


class TokenBucketLimiterTests(unittest.TestCase):
    def test_separate_buckets_per_scope_and_key(self) -> None:
        limiter = TokenBucketLimiter(capacity=1, refill_rate=0.001)
        allowed_a, _ = limiter.try_acquire("tool_a", "client_1")
        allowed_b, _ = limiter.try_acquire("tool_b", "client_1")
        self.assertTrue(allowed_a)
        self.assertTrue(allowed_b)

    def test_second_call_same_scope_and_key_is_limited(self) -> None:
        limiter = TokenBucketLimiter(capacity=1, refill_rate=0.001)
        limiter.try_acquire("tool_a", "client_1")
        allowed, retry_after = limiter.try_acquire("tool_a", "client_1")
        self.assertFalse(allowed)
        self.assertGreater(retry_after, 0)

    def test_default_key_is_global(self) -> None:
        limiter = TokenBucketLimiter(capacity=1, refill_rate=0.001)
        allowed_first, _ = limiter.try_acquire("tool_a")
        allowed_second, _ = limiter.try_acquire("tool_a")
        self.assertTrue(allowed_first)
        self.assertFalse(allowed_second)


if __name__ == "__main__":
    unittest.main()
