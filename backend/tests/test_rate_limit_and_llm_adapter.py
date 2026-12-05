"""Tests for provider-independent LLM failover and sliding-window rate limiting."""

from pydantic import BaseModel

from app.core.cache import shared_cache
from app.core.rate_limit import SlidingWindowRateLimiter
from app.llm.adapter import DeterministicFallbackAdapter, GeminiLLMAdapter
from app.main import rate_limiter


class SampleSchema(BaseModel):
    message: str
    score: float


def test_gemini_adapter_fails_over_to_flash_lite(monkeypatch):
    shared_cache.clear()
    calls: list[str] = []

    adapter = GeminiLLMAdapter(
        api_key="fake-key",
        primary_model="gemini-2.5-flash",
        fallback_model="gemini-2.5-flash-lite",
    )

    def fake_invoke(model_name: str, prompt: str, schema_model):
        calls.append(model_name)
        if model_name == "gemini-2.5-flash":
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return SampleSchema(message="ok from flash-lite", score=0.91)

    monkeypatch.setattr(adapter, "_invoke_model", fake_invoke)

    result = adapter.generate_structured(
        prompt="test failover",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="deterministic", score=0.5),
    )

    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
    assert result.model == "gemini-2.5-flash-lite"
    assert result.fallback_used is True
    assert result.data.message == "ok from flash-lite"


def test_deterministic_adapter_used_without_key():
    adapter = DeterministicFallbackAdapter(reason="missing_gemini_api_key")
    result = adapter.generate_structured(
        prompt="hello",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="local", score=0.8),
    )
    assert result.provider == "deterministic_fallback"
    assert result.fallback_used is True
    assert result.data.message == "local"


def test_sliding_window_rate_limiter_unit_and_middleware(test_client, monkeypatch):
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check("client-1")[0] is True
    assert limiter.check("client-1")[0] is True
    allowed, _, retry_after = limiter.check("client-1")
    assert allowed is False
    assert retry_after >= 1

    client, _ = test_client
    monkeypatch.setattr(rate_limiter, "max_requests", 2)
    rate_limiter.reset()

    assert client.get("/api/v1/demo/state?session_id=rate_test").status_code == 200
    assert client.get("/api/v1/demo/state?session_id=rate_test").status_code == 200
    blocked = client.get("/api/v1/demo/state?session_id=rate_test")
    assert blocked.status_code == 429
    assert blocked.json()["retryable"] is True

    # Rotating session_id or spoofing X-Forwarded-For must NOT bypass IP rate limiting
    rotated = client.get(
        "/api/v1/demo/state?session_id=attacker_rotated",
        headers={"X-Forwarded-For": "203.0.113.99"},
    )
    assert rotated.status_code == 429

    # Bounded bucket memory: evicts stale/excess keys without unbounded growth
    bounded = SlidingWindowRateLimiter(max_requests=5, window_seconds=60, max_keys=100)
    for i in range(250):
        bounded.check(f"ip_{i}")
    assert len(bounded._buckets) <= 100


def test_gemini_adapter_configures_http_timeout_ms(monkeypatch):
    import google.genai as genai

    captured: dict = {}

    class DummyClient:
        pass

    def fake_client(*, api_key, http_options):
        captured["api_key"] = api_key
        captured["http_options"] = http_options
        return DummyClient()

    monkeypatch.setattr(genai, "Client", fake_client)

    adapter = GeminiLLMAdapter(api_key="test-key", timeout_seconds=12)
    client = adapter._get_client()
    assert isinstance(client, DummyClient)
    assert captured["api_key"] == "test-key"
    assert captured["http_options"].timeout == 12000


def test_gemini_adapter_recovers_from_404_deprecated_model(monkeypatch):
    shared_cache.clear()
    calls: list[str] = []

    adapter = GeminiLLMAdapter(
        api_key="fake-key",
        primary_model="gemini-2.5-flash",
        fallback_model="gemini-2.5-flash-lite",
    )

    def fake_invoke(model_name: str, prompt: str, schema_model):
        calls.append(model_name)
        if model_name in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            raise RuntimeError("404 NOT_FOUND")
        return SampleSchema(message="ok from 3.8", score=0.95)

    monkeypatch.setattr(adapter, "_invoke_model", fake_invoke)

    result = adapter.generate_structured(
        prompt="test deprecated 404 recovery",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="deterministic", score=0.5),
    )

    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
    assert result.provider == "gemini"
    assert result.model == "gemini-3.8-flash"
    assert result.fallback_used is True
    assert result.data.message == "ok from 3.8"


def test_agent_schemas_have_no_exclusive_minimum():
    import json

    from app.agents.schemas import AudienceDiagnosis, PricingProposalSchema

    for model_cls in (AudienceDiagnosis, PricingProposalSchema):
        schema_text = json.dumps(model_cls.model_json_schema())
        assert "exclusiveMinimum" not in schema_text
        assert "exclusiveMaximum" not in schema_text


def test_gemini_client_cached_across_adapter_instances_and_3rd_tier_failover(monkeypatch):
    import sys
    import types as py_types
    from app.llm import adapter as adapter_mod

    shared_cache.clear()
    adapter_mod._GENAI_CLIENT_CACHE.clear()
    created: list[tuple[str, int]] = []

    fake_google = py_types.ModuleType("google")
    fake_genai = py_types.ModuleType("google.genai")
    fake_types = py_types.ModuleType("google.genai.types")

    class _FakeHttpOptions:
        def __init__(self, timeout: int):
            self.timeout = timeout

    class _FakeClient:
        def __init__(self, api_key: str, http_options):
            created.append((api_key, http_options.timeout))

    fake_types.HttpOptions = _FakeHttpOptions
    fake_genai.Client = _FakeClient
    fake_google.genai = fake_genai
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    a1 = GeminiLLMAdapter(api_key="shared-key", timeout_seconds=12)
    a2 = GeminiLLMAdapter(api_key="shared-key", timeout_seconds=12)
    c1 = a1._get_client()
    c2 = a2._get_client()
    assert c1 is c2
    assert created == [("shared-key", 12000)]

    # Verify 3rd-tier quota fallback reaches gemini-3.6-flash when primary & fallback hit 503
    called: list[str] = []

    def fake_invoke_quota(model_name: str, prompt: str, schema_model):
        called.append(model_name)
        if model_name in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
            raise RuntimeError("503 UNAVAILABLE")
        return SampleSchema(message="ok from 3.6", score=0.88)

    monkeypatch.setattr(a2, "_invoke_model", fake_invoke_quota)
    res = a2.generate_structured(
        prompt="quota failover",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="det", score=0.5),
    )
    assert called == [
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
    ]
    assert res.model == "gemini-3.6-flash"
    adapter_mod._GENAI_CLIENT_CACHE.clear()


def test_health_ignores_untrusted_real_client_ip_when_gateway_secret_set(test_client, monkeypatch):
    from starlette.requests import Request
    from app.core.config import get_settings
    from app.main import app, rate_limiter
    from app.core.rate_limit import RateLimitMiddleware

    client, _ = test_client
    rate_limiter.reset()
    monkeypatch.setenv("GATEWAY_SECRET", "top-secret-gw")
    get_settings.cache_clear()
    try:
        mw = RateLimitMiddleware(app, rate_limiter)
        untrusted_req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/health",
                "headers": [(b"x-real-client-ip", b"1.2.3.4")],
                "client": ("10.0.0.99", 12345),
            }
        )
        assert mw._resolve_client_ip(untrusted_req) == "10.0.0.99"

        trusted_req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/health",
                "headers": [
                    (b"x-real-client-ip", b"203.0.113.5"),
                    (b"x-gateway-secret", b"top-secret-gw"),
                ],
                "client": ("10.0.0.99", 12345),
            }
        )
        assert mw._resolve_client_ip(trusted_req) == "203.0.113.5"

        resp = client.get("/health")
        assert resp.status_code == 200
    finally:
        monkeypatch.delenv("GATEWAY_SECRET", raising=False)
        get_settings.cache_clear()


def test_cross_worker_sql_rate_limiter_cache_and_non_ascii_secret(test_client, monkeypatch):
    from app.core.cache import TTLCache
    from app.core.config import get_settings

    client, TestingSessionLocal = test_client

    # Two independent worker limiter instances sharing SQL backend share the combined quota
    w1 = SlidingWindowRateLimiter(
        max_requests=3, window_seconds=60, bucket_prefix="wtest", session_factory=TestingSessionLocal
    )
    w2 = SlidingWindowRateLimiter(
        max_requests=3, window_seconds=60, bucket_prefix="wtest", session_factory=TestingSessionLocal
    )
    w1.reset()
    assert w1.check("ip_A")[0] is True
    assert w2.check("ip_A")[0] is True
    assert w1.check("ip_A")[0] is True
    allowed, remaining, _ = w2.check("ip_A")
    assert allowed is False
    assert remaining == 0
    w1.reset()

    # Two independent TTLCache worker instances share values across SQL L2 store
    c1 = TTLCache(default_ttl=60, session_factory=TestingSessionLocal)
    c2 = TTLCache(default_ttl=60, session_factory=TestingSessionLocal)
    c1.clear()
    c1.set("worker_key", {"ok": 42})
    assert c2.get("worker_key") == {"ok": 42}
    c1.clear()

    # Non-ASCII gateway secret value should fail cleanly with HTTPException(401) instead of TypeError
    import pytest
    from fastapi import HTTPException
    from app.api.routes import verify_gateway_secret

    monkeypatch.setenv("GATEWAY_SECRET", "top-secret-gw")
    get_settings.cache_clear()
    try:
        with pytest.raises(HTTPException) as exc_info:
            verify_gateway_secret("bad-\u2603")
        assert exc_info.value.status_code == 401
    finally:
        monkeypatch.delenv("GATEWAY_SECRET", raising=False)
        get_settings.cache_clear()


def test_gemini_adapter_timeout_fails_over_without_retry_and_cools_down(monkeypatch):
    shared_cache.clear()
    calls: list[str] = []

    adapter = GeminiLLMAdapter(
        api_key="fake-key",
        primary_model="gemini-2.5-flash",
        fallback_model="gemini-2.5-flash-lite",
    )

    def fake_invoke(model_name: str, prompt: str, schema_model):
        calls.append(model_name)
        if model_name == "gemini-2.5-flash":
            raise RuntimeError("504 DEADLINE_EXCEEDED. Deadline expired before operation could complete.")
        return SampleSchema(message="ok from flash-lite", score=0.9)

    monkeypatch.setattr(adapter, "_invoke_model", fake_invoke)

    first = adapter.generate_structured(
        prompt="timeout call 1",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="deterministic", score=0.5),
    )
    # Timed-out primary is not retried: one primary attempt, then flash-lite
    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    assert first.model == "gemini-2.5-flash-lite"

    second = adapter.generate_structured(
        prompt="timeout call 2",
        schema_model=SampleSchema,
        fallback_factory=lambda: SampleSchema(message="deterministic", score=0.5),
    )
    # Primary is in cooldown, so the next agent call goes straight to flash-lite
    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-flash-lite"]
    assert second.model == "gemini-2.5-flash-lite"
    assert second.fallback_used is True
    assert "cooldown" in (second.reason or "")
