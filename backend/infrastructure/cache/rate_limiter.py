"""
{
    module : rate_limiter.py
    desc   : Bộ đếm giới hạn tần suất gọi API (Rate Limiter) trên Redis kèm fallback bộ nhớ có dọn rác.
}
"""

from collections import OrderedDict
import threading
import time
from typing import Any


class RateLimiter:
    """Lớp quản lý giới hạn tần suất gọi API chống DDOS với giới hạn bộ nhớ O(1) an toàn đa luồng."""

    def __init__(
        self,
        cache_adapter: Any = None,
        max_requests: int = 1000,
        window_seconds: int = 60,
        max_local_keys: int = 5000,
    ) -> None:
        self._cache = cache_adapter
        self._max = max_requests
        self._window = window_seconds
        self._max_local_keys = max(16, max_local_keys)
        self._local_counts: OrderedDict[str, list[float]] = OrderedDict()
        self._lock = threading.Lock()

    def _prune_stale_keys(self, now: float) -> None:
        """Dọn các khóa đã hết cửa sổ thời gian để tránh tăng RAM không giới hạn."""
        stale = [
            key for key, timestamps in self._local_counts.items()
            if not timestamps or now - timestamps[-1] >= self._window
        ]
        for key in stale:
            self._local_counts.pop(key, None)

    def is_rate_limited(self, identifier: str) -> bool:
        """Kiểm tra identifier (sub/IP) có vượt quá giới hạn request/cửa sổ hay không."""
        if self._cache is not None and hasattr(self._cache, "incr_window"):
            redis_count = self._cache.incr_window(f"rate_limit:{identifier}", self._window)
            if redis_count is not None:
                return redis_count > self._max

        now = time.time()
        with self._lock:
            if len(self._local_counts) >= self._max_local_keys:
                self._prune_stale_keys(now)
                while len(self._local_counts) >= self._max_local_keys:
                    self._local_counts.popitem(last=False)

            # { loop-1: loại bỏ các mốc thời gian ngoài cửa sổ window }
            recent = [ts for ts in self._local_counts.get(identifier, []) if now - ts < self._window]
            if len(recent) >= self._max:
                self._local_counts[identifier] = recent
                self._local_counts.move_to_end(identifier)
                return True

            recent.append(now)
            self._local_counts[identifier] = recent
            self._local_counts.move_to_end(identifier)
            return False
