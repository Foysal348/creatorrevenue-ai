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
