"""Sliding-window & SQL-backed cross-worker per-client rate limiter middleware."""

from collections import defaultdict, deque
import hmac
from threading import Lock
import time
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe rate limiter with bounded memory and optional SQL multi-worker store."""

    def __init__(
        self,
        max_requests: int = 60,
        window_seconds: int = 60,
        max_keys: int = 10_000,
        bucket_prefix: str = "api",
        session_factory: Callable | None = None,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max(100, max_keys)
        self.bucket_prefix = bucket_prefix
        self._session_factory = session_factory
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def bind_session_factory(self, session_factory: Callable | None) -> None:
        """Bind a SQLAlchemy session factory for cross-worker rate-limit coordination."""
        self._session_factory = session_factory

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
        if self._session_factory is not None:
            try:
                from app.db.models import RateLimitBucket

                db = self._session_factory()
                try:
                    db.query(RateLimitBucket).filter(
                        RateLimitBucket.bucket_key.like(f"{self.bucket_prefix}:%")
                    ).delete(synchronize_session=False)
                    db.commit()
                finally:
                    db.close()
            except Exception:
                pass

    def _evict_expired(self, cutoff: float) -> None:
        stale_keys = [
            k
            for k, b in self._buckets.items()
            if not b or b[-1] <= cutoff
        ]
        for k in stale_keys:
            del self._buckets[k]
        while len(self._buckets) >= self.max_keys:
            oldest_key = next(iter(self._buckets))
            del self._buckets[oldest_key]

    def _check_sql(self, key: str) -> tuple[bool, int, int] | None:
        if self._session_factory is None:
            return None
        from app.db.models import RateLimitBucket

        now_wall = time.time()
        window_epoch = int(now_wall) // max(1, self.window_seconds)
        bucket_key = f"{self.bucket_prefix}:{key}"[:128]
        retry_after = max(1, ((window_epoch + 1) * self.window_seconds) - int(now_wall) + 1)

        db = self._session_factory()
        try:
            for _attempt in range(2):
                query = db.query(RateLimitBucket).filter(RateLimitBucket.bucket_key == bucket_key)
                if db.bind is not None and db.bind.dialect.name != "sqlite":
                    query = query.with_for_update()
                row = query.first()
                if row is None:
                    db.add(RateLimitBucket(bucket_key=bucket_key, window_epoch=window_epoch, count=1))
                    try:
                        db.commit()
                        remaining = max(0, self.max_requests - 1)
                        return True, remaining, 0
                    except IntegrityError:
                        db.rollback()
                        continue
                if row.window_epoch != window_epoch:
                    row.window_epoch = window_epoch
                    row.count = 1
                elif row.count >= self.max_requests:
                    db.rollback()
                    return False, 0, retry_after
                else:
                    row.count += 1
                new_count = int(row.count)
                db.commit()
                remaining = max(0, self.max_requests - new_count)
                return True, remaining, 0
            return None
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
            return None
        finally:
            db.close()

    def check(self, key: str) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        if self._session_factory is not None:
            sql_res = self._check_sql(key)
            if sql_res is not None:
                return sql_res

        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            if key not in self._buckets and len(self._buckets) >= self.max_keys:
                self._evict_expired(cutoff)
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, 0, retry_after
            bucket.append(now)
            remaining = max(0, self.max_requests - len(bucket))
            return True, remaining, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware enforcing per-IP request limits with Retry-After headers."""

    def __init__(self, app, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter
        self.health_limiter = SlidingWindowRateLimiter(
            max_requests=180,
            window_seconds=60,
            max_keys=2000,
            bucket_prefix="health",
            session_factory=limiter._session_factory,
        )

    def _resolve_client_ip(self, request: Request) -> str:
        # Trust x-real-client-ip only when gateway secret is unconfigured (dev/tests) or matches
        expected_secret = get_settings().gateway_secret
        provided_secret = request.headers.get("x-gateway-secret") or ""
        trusted_caller = (not expected_secret) or hmac.compare_digest(
            provided_secret.encode("utf-8", errors="surrogatepass"),
            expected_secret.encode("utf-8", errors="surrogatepass"),
        )
        if trusted_caller:
            trusted_ip = request.headers.get("x-real-client-ip")
            if trusted_ip and trusted_ip.strip() and trusted_ip.strip().lower() != "unknown":
                return trusted_ip.strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if self.health_limiter._session_factory is not self.limiter._session_factory:
            self.health_limiter.bind_session_factory(self.limiter._session_factory)
        client_ip = self._resolve_client_ip(request)
        if request.url.path in ("/health", "/api/health"):
            allowed, _, retry_after = self.health_limiter.check(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Health check rate limit exceeded.", "retryable": True},
                    headers={"Retry-After": str(retry_after)},
                )
            return await call_next(request)

        allowed, remaining, retry_after = self.limiter.check(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please wait before retrying.",
                    "retryable": True,
                    "retry_after_seconds": retry_after,
                },
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limiter.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
