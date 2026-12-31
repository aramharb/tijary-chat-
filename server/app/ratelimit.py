"""Limits per device, per internet address and for everyone, kept in memory (one server
process): they start again from zero when the server restarts."""
import ipaddress
import threading
import time
from array import array
from bisect import bisect_left
from collections import OrderedDict
from collections.abc import Callable, Iterator

MINUTE = 60
DAY = 86400
# Callers remembered by each limit. When it is full, the one seen longest ago is forgotten,
# so invented device ids cannot fill the memory. Devices and addresses are kept apart: a
# flood of device ids never makes the server forget an address.
MAX_KEYS = 5000


class RateLimiter:
    """At most per_minute and per_day requests for one key. None: no such limit."""

    def __init__(self, per_minute: int | None, per_day: int | None, clock=time.monotonic, max_keys: int = MAX_KEYS):
        self.per_minute = per_minute
        self.per_day = per_day
        self.max_keys = max_keys
        self._clock = clock
        self._window = MINUTE if per_day is None else DAY
        self._hits: OrderedDict[str, array] = OrderedDict()  # times, the key seen longest ago first
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._hits)

    def allow(self, key: str) -> bool:
        """Counts the request if there is room for it. A refused one is not counted."""
        now = self._clock()
        with self._lock:
            if not self.has_room(key, now):
                return False
            self.count(key, now)
            return True

    def has_room(self, key: str, now: float) -> bool:
        if 0 in (self.per_minute, self.per_day):
            return False
        hits = self._hits.get(key)
        if hits is None:
            return True
        self._hits.move_to_end(key)
        del hits[: bisect_left(hits, now - self._window)]
        if self.per_day is not None and len(hits) >= self.per_day:
            return False
        return self.per_minute is None or len(hits) - bisect_left(hits, now - MINUTE) < self.per_minute

    def count(self, key: str, now: float) -> None:
        if self.per_minute is None and self.per_day is None:
            return
        while self._hits:
            oldest = next(iter(self._hits))
            hits = self._hits[oldest]
            expired = not hits or hits[-1] < now - self._window
            if not expired and (key in self._hits or len(self._hits) < self.max_keys):
                break
            del self._hits[oldest]
        self._hits.setdefault(key, array("d")).append(now)
        self._hits.move_to_end(key)


class UsageLimits:
    """Several limits that a request must all respect. It is counted in all of them or, when
    one refuses it, in none."""

    def __init__(self, *limiters: RateLimiter, clock=time.monotonic):
        self._limiters = limiters
        self._clock = clock
        self._lock = threading.Lock()

    def allow(self, *keys: str) -> bool:
        """One key for each limiter, in the same order."""
        now = self._clock()
        with self._lock:
            pairs = list(zip(self._limiters, keys, strict=True))
            if not all(limiter.has_room(key, now) for limiter, key in pairs):
                return False
            for limiter, key in pairs:
                limiter.count(key, now)
            return True


class AtOnce:
    """At most `limit` requests of one key at the same time. None: no such limit."""

    def __init__(self, limit: int | None):
        self.limit = limit
        self._busy: dict[str, int] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        """Places taken now, all keys together."""
        return sum(self._busy.values())

    def take(self, key: str) -> Callable[[], None] | None:
        """None if every place is taken, else what gives the place back. Calling it twice
        gives back one place only."""
        with self._lock:
            if self.limit is not None and self._busy.get(key, 0) >= self.limit:
                return None
            self._busy[key] = self._busy.get(key, 0) + 1
        taken = [key]

        def give_back() -> None:
            with self._lock:
                if taken:
                    taken.clear()
                    self._busy[key] -= 1
                    if not self._busy[key]:
                        del self._busy[key]

        return give_back


class Held:
    """A streamed answer that keeps its place until it ends, fails or is closed, even before
    its first piece."""

    def __init__(self, pieces: Iterator, give_back: Callable[[], None]):
        self._pieces = pieces
        self._give_back = give_back

    def __iter__(self) -> "Held":
        return self

    def __next__(self):
        try:
            return next(self._pieces)
        except BaseException:  # the end too
            self._give_back()
            raise

    def close(self) -> None:
        """Called by the web server in every case, also when the caller has left."""
        try:
            if close := getattr(self._pieces, "close", None):
                close()
        finally:
            self._give_back()


def caller_address(remote_addr: str | None, forwarded_for: str | None, from_end: int = 0) -> str:
    """The address that the address limits count.

    from_end is which entry of X-Forwarded-For the host in front of this server wrote,
    counted from the end (1: the last one). Whatever the caller puts in the header stays
    before it, so it changes nothing. 0: the header is not trusted, only the connection is.

    A home or a phone gets a whole IPv6 /64, so its addresses count as one.
    """
    entries = [e.strip() for e in (forwarded_for or "").split(",")]
    candidates = [entries[-from_end]] if 0 < from_end <= len(entries) else []
    for text in (*candidates, remote_addr or ""):
        try:
            ip = ipaddress.ip_address(text)
        except ValueError:
            continue
        if ip.version == 6:
            if ip.ipv4_mapped:
                return str(ip.ipv4_mapped)
            return f"{ipaddress.IPv6Address(int(ip) >> 64 << 64)}/64"
        return str(ip)
    return "unknown"
