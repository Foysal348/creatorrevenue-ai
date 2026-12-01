"""Thread-safe in-memory TTL cache for LLM responses, telemetry, and benchmarks."""

from threading import Lock
import time
from typing import Any


class TTLCache:
    """Lightweight thread-safe TTL cache with max size eviction."""

    def __init__(self, default_ttl: int = 120, max_items: int = 512) -> None:
        self._default_ttl = default_ttl
        self._max_items = max_items
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl_seconds = self._default_ttl if ttl is None else ttl
        if ttl_seconds <= 0:
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            if len(self._store) >= self._max_items and key not in self._store:
                # Evict earliest-expiring item
                oldest_key = min(self._store, key=lambda k: self._store[k][0])
                del self._store[oldest_key]
            self._store[key] = (expires_at, value)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


shared_cache = TTLCache()
