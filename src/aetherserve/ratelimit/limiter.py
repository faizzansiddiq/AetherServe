"""Token-bucket rate limiting.

A separate bucket is maintained per ``(scope, key)`` pair, where ``scope``
is typically a tool name and ``key`` is typically a client identifier.
This lets a policy say "5 calls/second per client, per tool" without
tracking every client/tool pair up front: buckets are created lazily on
first use.
"""

from __future__ import annotations

import threading
import time


class TokenBucket:
    """A single token bucket: holds up to ``capacity`` tokens, refilled at
    ``refill_rate`` tokens per second, consumed by :meth:`try_acquire`."""

    __slots__ = ("capacity", "refill_rate", "_tokens", "_last_refill", "_lock")

    def __init__(self, capacity: float, refill_rate: float) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if refill_rate <= 0:
            raise ValueError("refill_rate must be positive")
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._tokens = capacity
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def _refill_locked(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        if elapsed <= 0:
            return
        self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_rate)
        self._last_refill = now

    def try_acquire(self, cost: float = 1.0) -> tuple[bool, float]:
        """Attempt to consume ``cost`` tokens.

        Returns:
            A ``(allowed, retry_after_seconds)`` tuple. When ``allowed`` is
            ``True``, ``retry_after_seconds`` is ``0.0``. When ``False``,
            it is the estimated number of seconds until enough tokens will
            have been refilled.
        """

        with self._lock:
            self._refill_locked()
            if self._tokens >= cost:
                self._tokens -= cost
                return True, 0.0
            shortfall = cost - self._tokens
            retry_after = shortfall / self.refill_rate
            return False, retry_after


class TokenBucketLimiter:
    """A registry of :class:`TokenBucket` instances, keyed by
    ``(scope, key)``, created lazily from a default capacity/refill rate.
    """

    def __init__(self, capacity: float, refill_rate: float) -> None:
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._buckets: dict[tuple[str, str], TokenBucket] = {}
        self._lock = threading.Lock()

    def _bucket_for(self, scope: str, key: str) -> TokenBucket:
        bucket_key = (scope, key)
        with self._lock:
            bucket = self._buckets.get(bucket_key)
            if bucket is None:
                bucket = TokenBucket(self.capacity, self.refill_rate)
                self._buckets[bucket_key] = bucket
            return bucket

    def try_acquire(self, scope: str, key: str = "global", cost: float = 1.0) -> tuple[bool, float]:
        """Attempt to consume ``cost`` tokens from the bucket identified by
        ``(scope, key)``, creating that bucket on first use."""

        return self._bucket_for(scope, key).try_acquire(cost)
