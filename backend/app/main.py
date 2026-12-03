"""FastAPI application entrypoint for CreatorRevenue AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.cache import shared_cache
from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware, SlidingWindowRateLimiter
from app.db.database import SessionLocal, init_db
from app.services.job_service import recover_stuck_jobs

settings = get_settings()
rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.rate_limit_requests_per_minute,
    window_seconds=60,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if not settings.database_url.startswith("sqlite"):
        rate_limiter.bind_session_factory(SessionLocal)
        shared_cache.bind_session_factory(SessionLocal)
    recover_stuck_jobs()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Autonomous closed-loop multi-agent revenue optimization system "
        "for Zyrelyx creator storefronts."
    ),
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
