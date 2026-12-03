"""Sliding-window per-client rate limiter middleware."""

from collections import defaultdict, deque
import hmac
from threading import Lock
import time
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter keyed by client identifier with bounded memory."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60, max_keys: int = 10_000) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max(100, max_keys)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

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

    def check(self, key: str) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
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
        self.health_limiter = SlidingWindowRateLimiter(max_requests=180, window_seconds=60, max_keys=2000)

    def _resolve_client_ip(self, request: Request) -> str:
        # Trust x-real-client-ip only when gateway secret is unconfigured (dev/tests) or matches
        expected_secret = get_settings().gateway_secret
        provided_secret = request.headers.get("x-gateway-secret") or ""
        trusted_caller = (not expected_secret) or hmac.compare_digest(provided_secret, expected_secret)
        if trusted_caller:
            trusted_ip = request.headers.get("x-real-client-ip")
            if trusted_ip and trusted_ip.strip() and trusted_ip.strip().lower() != "unknown":
                return trusted_ip.strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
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
