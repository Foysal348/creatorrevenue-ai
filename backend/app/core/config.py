"""Environment-driven application settings (no hardcoded secrets or model locks)."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CreatorRevenue AI"
    app_env: str = "development"
    app_version: str = "0.1.0"

    # Database: Neon PostgreSQL in production, local SQLite for zero-config dev/tests
    database_url: str = "sqlite:///./creatorrevenue_local.db"
    pgvector_enabled: bool = False

    # Provider-independent LLM settings
    llm_provider: str = "gemini"
    llm_primary_model: str = "gemini-3.8-flash"
    llm_fallback_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: int = 12
    max_llm_calls_per_run: int = 3
    gemini_api_key: str | None = None

    # Reliability, caching, rate limiting & gateway security
    job_execution_mode: str = "async"  # "async" (HF Spaces/local) or "inline" (Vercel Functions)
    job_timeout_seconds: int = 60  # must stay below the frontend's ~67s polling window
    rate_limit_requests_per_minute: int = 60
    cache_ttl_seconds: int = 120
    gateway_secret: str | None = None
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Zyrelyx domain constants
    zyrelyx_platform_fee_rate: float = 0.10
    zyrelyx_payout_hold_days: int = 7

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
