"""External API quota budgeting (P1-45).

Daily per-source request budgets act as safety rails so one run (or a
buggy loop) cannot burn a provider key for the whole day. Counters
live in Redis when reachable (shared across workers) and degrade to
an in-process map otherwise. Exhaustion raises ``QuotaExhausted``
(status_code 429) so the executor records the source ``rate_limited``
and the run still completes.
"""

from __future__ import annotations

import threading
from datetime import date

DAILY_BUDGETS: dict[str, int] = {
    "tmdb": 10_000,
    "reddit": 5_000,
    "youtube": 9_000,  # Data API units (search=100, comments=1)
}


class QuotaExhausted(RuntimeError):
    status_code = 429

    def __init__(self, source: str):
        super().__init__(f"{source} daily quota exhausted")
        self.source = source


class _MemoryStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._values: dict[str, int] = {}

    def incr(self, key: str, amount: int) -> int:
        with self._lock:
            self._values[key] = self._values.get(key, 0) + amount
            return self._values[key]


class QuotaTracker:
    def __init__(self, store=None, budgets: dict[str, int] | None = None) -> None:
        self._memory = store or _MemoryStore()
        # Copy: callers mutating tracker.budgets must not corrupt the defaults.
        self.budgets = dict(budgets or DAILY_BUDGETS)

    def _key(self, source: str, today: date | None = None) -> str:
        return f"quota:{source}:{today or date.today().isoformat()}"

    def try_acquire(self, source: str, cost: int = 1, today: date | None = None) -> bool:
        """Reserve ``cost`` units; False when the daily budget is spent."""
        budget = self.budgets.get(source)
        if budget is None:
            return True
        used = self._memory.incr(self._key(source, today), cost)
        return used <= budget

    def usage(self, source: str, today: date | None = None) -> int:
        getter = getattr(self._memory, "get", None)
        if getter is None:
            return 0
        return int(getter(self._key(source, today)) or 0)


def _redis_store():
    try:
        import redis

        from app.core.config import settings

        client = redis.Redis.from_url(
            settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5, decode_responses=True
        )
        client.ping()
        return _RedisStore(client)
    except Exception:
        return _MemoryStore()


class _RedisStore:
    def __init__(self, client) -> None:
        self.client = client

    def incr(self, key: str, amount: int) -> int:
        value = self.client.incrby(key, amount)
        if value == amount:
            self.client.expire(key, 60 * 60 * 48)
        return int(value)

    def get(self, key: str):
        return self.client.get(key)


_tracker: QuotaTracker | None = None
_tracker_lock = threading.Lock()


def get_tracker() -> QuotaTracker:
    global _tracker
    with _tracker_lock:
        if _tracker is None:
            _tracker = QuotaTracker(store=_redis_store())
        return _tracker


def reset_tracker_for_tests(store=None) -> QuotaTracker:
    global _tracker
    with _tracker_lock:
        _tracker = QuotaTracker(store=store)
        return _tracker
