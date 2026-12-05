"""Provider-independent LLM adapter with Gemini Flash -> Flash-Lite failover."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import json
import logging
import random
import threading
import time
from typing import Any, Callable, Type, TypeVar

from pydantic import BaseModel

from app.core.cache import shared_cache
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

_GENAI_CLIENT_CACHE: dict[tuple[str, int], Any] = {}
_GENAI_CLIENT_LOCK = threading.Lock()

# Models that recently timed out are skipped for a short cooldown so one slow
# model cannot stack 12s timeouts across every agent call in a run.
MODEL_TIMEOUT_COOLDOWN_SECONDS = 90.0
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}
_MODEL_COOLDOWN_LOCK = threading.Lock()

_TIMEOUT_MARKERS = ("504", "deadline_exceeded", "deadline expired", "timed out", "timeout")


def _is_timeout_error(exc: Exception) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    text = f"{type(exc).__name__} {exc}".lower()
    return any(marker in text for marker in _TIMEOUT_MARKERS)


def _mark_model_cooldown(model_name: str) -> None:
    with _MODEL_COOLDOWN_LOCK:
        _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + MODEL_TIMEOUT_COOLDOWN_SECONDS


def _model_in_cooldown(model_name: str) -> bool:
    with _MODEL_COOLDOWN_LOCK:
        until = _MODEL_COOLDOWN_UNTIL.get(model_name)
        if until is None:
            return False
        if time.monotonic() >= until:
            _MODEL_COOLDOWN_UNTIL.pop(model_name, None)
            return False
        return True


def reset_model_cooldowns() -> None:
    """Clear timeout cooldowns (used by tests)."""
    with _MODEL_COOLDOWN_LOCK:
        _MODEL_COOLDOWN_UNTIL.clear()


@dataclass
class LLMCallResult:
    """Structured LLM response bundled with provider/model/fallback metadata."""

    data: BaseModel
    provider: str
    model: str
    fallback_used: bool
    cached: bool = False
    reason: str | None = None

    def metadata(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "fallback_used": self.fallback_used,
            "cached": self.cached,
            "reason": self.reason,
        }


class LLMAdapter(ABC):
    """Provider-independent interface for structured agent outputs."""

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        schema_model: Type[T],
        fallback_factory: Callable[[], T],
        cache_key_prefix: str = "llm",
    ) -> LLMCallResult:
        """Generate a validated Pydantic object with resilience fallback."""


class DeterministicFallbackAdapter(LLMAdapter):
    """Offline deterministic adapter used when no cloud LLM API key is configured."""

    def __init__(self, reason: str = "no_api_key_configured") -> None:
        self.reason = reason

    def generate_structured(
        self,
        prompt: str,
        schema_model: Type[T],
        fallback_factory: Callable[[], T],
        cache_key_prefix: str = "llm",
    ) -> LLMCallResult:
        obj = fallback_factory()
        return LLMCallResult(
            data=obj,
            provider="deterministic_fallback",
            model="local-policy-engine",
            fallback_used=True,
            cached=False,
            reason=self.reason,
        )


class GeminiLLMAdapter(LLMAdapter):
    """Google Gemini adapter supporting primary -> fallback model failover and caching."""

    DEPRECATED_MODEL_FALLBACKS = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash")

    def __init__(
        self,
        api_key: str,
        primary_model: str = "gemini-3.8-flash",
        fallback_model: str = "gemini-3.5-flash-lite",
        timeout_seconds: int = 12,
        cache_ttl_seconds: int = 120,
        backoff_seconds: float = 0.4,
        client_factory: Callable | None = None,
    ) -> None:
        self.api_key = api_key
        self.primary_model = primary_model
        self.fallback_model = fallback_model
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self.backoff_seconds = backoff_seconds
        self._client_factory = client_factory
        self._cached_client = None

    def _get_client(self):
        if self._client_factory is not None:
            return self._client_factory(self.api_key)
        if self._cached_client is not None:
            return self._cached_client
        timeout_ms = max(1000, int(self.timeout_seconds) * 1000)
        cache_key = (self.api_key, timeout_ms)
        with _GENAI_CLIENT_LOCK:
            cached = _GENAI_CLIENT_CACHE.get(cache_key)
            if cached is not None:
                self._cached_client = cached
                return cached
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            _GENAI_CLIENT_CACHE[cache_key] = client
            self._cached_client = client
            return client

    def _invoke_model(self, model_name: str, prompt: str, schema_model: Type[T]) -> T:
        from google.genai import types

        client = self._get_client()
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema_model,
                temperature=0.2,
            ),
        )
        raw_text = getattr(response, "text", None)
        if not raw_text:
            raise ValueError(f"Empty response from model {model_name}")
        return schema_model.model_validate_json(raw_text)

    def generate_structured(
        self,
        prompt: str,
        schema_model: Type[T],
        fallback_factory: Callable[[], T],
        cache_key_prefix: str = "llm",
    ) -> LLMCallResult:
        digest = hashlib.sha256(f"{cache_key_prefix}:{schema_model.__name__}:{prompt}".encode()).hexdigest()[:24]
        cache_key = f"llm:{digest}"
        cached_payload = shared_cache.get(cache_key)
        if cached_payload is not None:
            model_used, raw_json = cached_payload
            return LLMCallResult(
                data=schema_model.model_validate_json(raw_json),
                provider="gemini",
                model=model_used,
                fallback_used=model_used != self.primary_model,
                cached=True,
                reason="cache_hit",
            )

        models_to_try = [self.primary_model]
        if self.fallback_model and self.fallback_model != self.primary_model:
            models_to_try.append(self.fallback_model)

        last_error: str | None = None
        # Skip models that just timed out, unless every configured model is cooling down
        if any(not _model_in_cooldown(m) for m in models_to_try):
            skipped = [m for m in models_to_try if _model_in_cooldown(m)]
            if skipped:
                models_to_try = [m for m in models_to_try if m not in skipped]
                last_error = f"{', '.join(skipped)} skipped (timeout cooldown)"

        idx = 0
        while idx < len(models_to_try):
            model_name = models_to_try[idx]
            # Retry primary once on transient errors before failing over
            attempts = 2 if idx == 0 and model_name == self.primary_model else 1
            for attempt in range(attempts):
                try:
                    parsed = self._invoke_model(model_name, prompt, schema_model)
                    shared_cache.set(
                        cache_key,
                        (model_name, parsed.model_dump_json()),
                        ttl=self.cache_ttl_seconds,
                    )
                    return LLMCallResult(
                        data=parsed,
                        provider="gemini",
                        model=model_name,
                        fallback_used=model_name != self.primary_model,
                        cached=False,
                        reason=last_error if model_name != self.primary_model else "primary_ok",
                    )
                except Exception as exc:
                    err_text = str(exc)
                    last_error = f"{model_name} attempt {attempt + 1} failed: {exc}"
                    logger.warning(last_error)
                    if _is_timeout_error(exc):
                        # A timed-out call already burned the full timeout; fail over now
                        _mark_model_cooldown(model_name)
                        break
                    if (
                        "404" in err_text
                        or "NOT_FOUND" in err_text
                        or "no longer available" in err_text.lower()
                    ):
                        for candidate in self.DEPRECATED_MODEL_FALLBACKS:
                            if candidate not in models_to_try:
                                models_to_try.append(candidate)
                        break
                    if idx >= 1 and (
                        "429" in err_text
                        or "503" in err_text
                        or "UNAVAILABLE" in err_text
                        or "RESOURCE_EXHAUSTED" in err_text
                    ):
                        if (
                            "gemini-3.6-flash" in self.DEPRECATED_MODEL_FALLBACKS
                            and "gemini-3.6-flash" not in models_to_try
                        ):
                            models_to_try.append("gemini-3.6-flash")
                    if attempt + 1 < attempts and self.backoff_seconds > 0:
                        time.sleep(self.backoff_seconds * random.uniform(0.6, 1.4))
            idx += 1

        # Final resilient fallback so Demo Mode never fails on quota/network outage
        obj = fallback_factory()
        return LLMCallResult(
            data=obj,
            provider="deterministic_fallback",
            model="local-policy-engine",
            fallback_used=True,
            cached=False,
            reason=last_error or "cloud_models_unavailable",
        )


class BudgetedLLMAdapter(LLMAdapter):
    """Enforces a hard per-run LLM call cap (spec 02b #16: max 3 calls/run)."""

    def __init__(self, inner: LLMAdapter, max_calls: int = 3) -> None:
        self.inner = inner
        self.max_calls = max(0, max_calls)
        self.calls_used = 0

    def generate_structured(
        self,
        prompt: str,
        schema_model: Type[T],
        fallback_factory: Callable[[], T],
        cache_key_prefix: str = "llm",
    ) -> LLMCallResult:
        if self.calls_used >= self.max_calls:
            obj = fallback_factory()
            return LLMCallResult(
                data=obj,
                provider="deterministic_fallback",
                model="local-policy-engine",
                fallback_used=True,
                cached=False,
                reason="llm_call_budget_exhausted",
            )
        result = self.inner.generate_structured(
            prompt=prompt,
            schema_model=schema_model,
            fallback_factory=fallback_factory,
            cache_key_prefix=cache_key_prefix,
        )
        if not result.cached:
            self.calls_used += 1
        return result


def get_llm_adapter(settings: Settings | None = None) -> LLMAdapter:
    """Factory returning the configured provider-independent LLM adapter."""
    cfg = settings or get_settings()
    if cfg.llm_provider.lower() == "gemini" and cfg.gemini_api_key:
        return GeminiLLMAdapter(
            api_key=cfg.gemini_api_key,
            primary_model=cfg.llm_primary_model,
            fallback_model=cfg.llm_fallback_model,
            timeout_seconds=cfg.llm_timeout_seconds,
            cache_ttl_seconds=cfg.cache_ttl_seconds,
        )
    reason = "missing_gemini_api_key" if cfg.llm_provider.lower() == "gemini" else f"provider_{cfg.llm_provider}"
    return DeterministicFallbackAdapter(reason=reason)
