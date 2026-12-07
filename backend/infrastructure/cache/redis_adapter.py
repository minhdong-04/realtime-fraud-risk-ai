"""
{
    module : redis_adapter.py
    desc   : Adapter cho Online Feature Store, Cache có giới hạn LRU + TTL và shared telemetry trên Redis.
}
"""

from collections import OrderedDict
import logging
import os
import threading
import time
from typing import Any

_INCR_WINDOW_LUA = (
    "local c = redis.call('INCR', KEYS[1]); "
    "if c == 1 then redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1])); end; "
    "return c"
)

logger = logging.getLogger(__name__)
_shared_adapter: "RedisAdapter | None" = None


def get_shared_redis_adapter() -> "RedisAdapter":
    """Trả về singleton RedisAdapter dùng chung (lazy-connect Redis 1 lần, fallback LRU+TTL nếu offline)."""
    global _shared_adapter
    if _shared_adapter is None:
        _shared_adapter = RedisAdapter(redis_client=create_redis_client())
    return _shared_adapter


def create_redis_client() -> Any:
    """Tạo kết nối tới Redis server thật, trả về None nếu không kết nối được."""
    try:
        import redis
        client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            password=os.getenv("REDIS_PASSWORD") or None,
            db=0,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        client.ping()
        logger.info(
            "Da ket noi Redis tai %s:%s",
            client.connection_pool.connection_kwargs.get("host"),
            client.connection_pool.connection_kwargs.get("port"),
        )
        return client
    except ImportError:
        logger.warning("thu vien redis chua cai dat — dung in-memory fallback")
        return None
    except Exception:
        logger.warning("Khong ket noi duoc Redis — dung in-memory fallback")
        return None


class RedisAdapter:
    """Adapter kết nối Redis với fallback bộ nhớ giới hạn LRU và kiểm tra TTL chống rò rỉ RAM."""

    def __init__(self, redis_client: Any = None, max_memory_keys: int = 10_000) -> None:
        self._client = redis_client
        self._max_keys = max(1, max_memory_keys)
        self._memory_store: OrderedDict[str, tuple[str, float]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        """Lấy giá trị theo khóa từ Redis hoặc bộ nhớ đệm có kiểm tra hết hạn TTL."""
        if self._client:
            try:
                val = self._client.get(key)
                return val.decode("utf-8") if isinstance(val, bytes) else val
            except Exception:
                pass
        with self._lock:
            entry = self._memory_store.get(key)
            if entry is None:
                return None
            val, expires_at = entry
            if time.monotonic() >= expires_at:
                self._memory_store.pop(key, None)
                return None
            self._memory_store.move_to_end(key)
            return val

    def set(self, key: str, value: Any, ttl: int = 300) -> None:
        """Ghi giá trị vào cache kèm TTL; tự đẩy khóa cũ nhất nếu vượt quá max_memory_keys."""
        if self._client:
            try:
                self._client.set(key, str(value), ex=ttl)
                return
            except Exception:
                pass
        expires_at = time.monotonic() + max(0.0, float(ttl))
        with self._lock:
            self._memory_store[key] = (str(value), expires_at)
            self._memory_store.move_to_end(key)
            while len(self._memory_store) > self._max_keys:
                self._memory_store.popitem(last=False)

    def incr_window(self, key: str, window_seconds: int) -> int | None:
        """Tăng bộ đếm rate-limit trên Redis nguyên tử (Lua INCR+EXPIRE); trả None nếu fallback."""
        if not self._client:
            return None
        try:
            if hasattr(self._client, "eval"):
                return int(self._client.eval(_INCR_WINDOW_LUA, 1, key, int(window_seconds)))
            count = int(self._client.incr(key))
            if count == 1:
                self._client.expire(key, window_seconds)
            return count
        except Exception:
            return None

    def push_bounded_sample(self, key: str, value: float, maxlen: int = 1000) -> bool:
        """Đẩy mẫu đo lường (vd latency) vào Redis list giới hạn độ dài để chia sẻ giữa các worker."""
        if not self._client:
            return False
        try:
            self._client.lpush(key, str(value))
            self._client.ltrim(key, 0, maxlen - 1)
            return True
        except Exception:
            return False

    def read_bounded_samples(self, key: str, maxlen: int = 1000) -> list[float] | None:
        """Đọc danh sách mẫu đo lường chung từ Redis; trả None nếu không có kết nối Redis."""
        if not self._client:
            return None
        try:
            raw = self._client.lrange(key, 0, maxlen - 1)
            return [float(item) for item in raw]
        except Exception:
            return None

    def set_features(self, account_id: str, features: dict[str, Any], ttl: int = 86400) -> None:
        """Lưu tập đặc trưng đã tính toán của tài khoản vào online feature store."""
        # { loop-1: lưu từng đặc trưng trực tuyến theo account_id }
        for k, v in features.items():
            self.set(f"feature:{account_id}:{k}", v, ttl=ttl)

    def get_features(self, account_id: str, feature_names: list[str]) -> dict[str, Any]:
        """Truy xuất tập đặc trưng trực tuyến của tài khoản."""
        result: dict[str, Any] = {}
        # { loop-1: lấy từng đặc trưng theo tên cho account_id }
        for name in feature_names:
            val = self.get(f"feature:{account_id}:{name}")
            if val is not None:
                try:
                    result[name] = float(val) if "." in val else int(val)
                except ValueError:
                    result[name] = val
        return result
