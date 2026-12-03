"""Thread-safe L1 TTL cache with optional SQL-backed cross-worker coordination."""

import json
from threading import Lock
import time
from typing import Any, Callable


class TTLCache:
    """Thread-safe TTL cache with max-size eviction and optional SQL L2 backing."""

    def __init__(
        self,
        default_ttl: int = 120,
        max_items: int = 512,
        session_factory: Callable | None = None,
    ) -> None:
        self._default_ttl = default_ttl
        self._max_items = max_items
        self._session_factory = session_factory
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = Lock()

    def bind_session_factory(self, session_factory: Callable | None) -> None:
        """Bind a SQLAlchemy session factory for cross-worker cache sharing."""
        self._session_factory = session_factory

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is not None:
                expires_at, value = entry
                if now < expires_at:
                    return value
                del self._store[key]

        if self._session_factory is not None:
            try:
                from app.db.models import SharedCacheEntry

                db = self._session_factory()
                try:
                    row = db.get(SharedCacheEntry, key[:128])
                    if row is not None and float(row.expires_at) > time.time():
                        val = row.value_json
                        ttl_left = max(1.0, float(row.expires_at) - time.time())
                        with self._lock:
                            self._store[key] = (time.monotonic() + ttl_left, val)
                        return val
                finally:
                    db.close()
            except Exception:
                pass
        return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl_seconds = self._default_ttl if ttl is None else ttl
        if ttl_seconds <= 0:
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            if len(self._store) >= self._max_items and key not in self._store:
                oldest_key = min(self._store, key=lambda k: self._store[k][0])
                del self._store[oldest_key]
            self._store[key] = (expires_at, value)

        if self._session_factory is not None:
            try:
                normalized = json.loads(json.dumps(value))
            except Exception:
                return
            try:
                from app.db.models import SharedCacheEntry

                db = self._session_factory()
                try:
                    db_key = key[:128]
                    row = db.get(SharedCacheEntry, db_key)
                    wall_exp = time.time() + ttl_seconds
                    if row is None:
                        db.add(SharedCacheEntry(cache_key=db_key, value_json=normalized, expires_at=wall_exp))
                    else:
                        row.value_json = normalized
                        row.expires_at = wall_exp
                    db.commit()
                finally:
                    db.close()
            except Exception:
                pass

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
        if self._session_factory is not None:
            try:
                from app.db.models import SharedCacheEntry

                db = self._session_factory()
                try:
                    db.query(SharedCacheEntry).delete(synchronize_session=False)
                    db.commit()
                finally:
                    db.close()
            except Exception:
                pass


shared_cache = TTLCache()
