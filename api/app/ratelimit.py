"""Token-bucket rate limiting, held in memory.

Each API replica limits on its own, so the effective limit is (limit x replicas).
That is enough to slow password guessing; a shared Redis bucket is the upgrade path.
"""

import time
from collections import OrderedDict

from app.errors import Problem


class RateLimiter:
    def __init__(self, max_keys: int = 10_000) -> None:
        self._buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()
        self._max_keys = max_keys

    def check(self, key: str, per_minute: int, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        rate = per_minute / 60
        tokens, last = self._buckets.pop(key, (float(per_minute), now))
        tokens = min(float(per_minute), tokens + (now - last) * rate)
        if tokens < 1:
            self._buckets[key] = (tokens, now)
            retry_after = max(1, int((1 - tokens) / rate) + 1)
            raise Problem(
                429, "rate_limited", "Too many requests", {"Retry-After": str(retry_after)}
            )
        self._buckets[key] = (tokens - 1, now)
        while len(self._buckets) > self._max_keys:
            self._buckets.popitem(last=False)


limiter = RateLimiter()
