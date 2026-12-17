"""Per-device limits kept in memory (one server process)."""
import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_minute: int, per_day: int, clock=time.monotonic):
        self.per_minute = per_minute
        self.per_day = per_day
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > 86400:
                hits.popleft()
            last_minute = sum(1 for t in hits if now - t <= 60)
            if last_minute >= self.per_minute or len(hits) >= self.per_day:
                return False
            hits.append(now)
            return True
