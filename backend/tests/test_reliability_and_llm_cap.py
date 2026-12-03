"""Tests for startup stuck-job recovery and hard MAX_LLM_CALLS=3 per-run budget."""

from pydantic import BaseModel

from app.db.models import AuditEvent, OptimizationJob
from app.llm.adapter import BudgetedLLMAdapter, LLMAdapter, LLMCallResult
from app.services.demo_service import ensure_demo_session
from app.services.job_service import execute_optimization_job, recover_stuck_jobs


class _StubModel(BaseModel):
    ok: bool


class _CountingInnerAdapter(LLMAdapter):
    def __init__(self) -> None:
        self.invocations = 0

    def generate_structured(self, prompt, schema_model, fallback_factory, cache_key_prefix="llm"):
        self.invocations += 1
        return LLMCallResult(
            data=fallback_factory(),
            provider="stub_cloud",
            model="stub-flash",
            fallback_used=False,
            cached=False,
            reason="ok",
        )


def test_recover_stuck_jobs_marks_queued_and_running_as_failed(test_client):
    client, TestingSessionLocal = test_client
    sid = "stuck_recovery_judge"
    client.get(f"/api/v1/demo/state?session_id={sid}")

    db = TestingSessionLocal()
    try:
        ensure_demo_session(db, sid)
        j_queued = OptimizationJob(session_id=sid, status="queued", current_step="queued")
        j_running = OptimizationJob(session_id=sid, status="running", current_step="pricing_agent")
        j_ok = OptimizationJob(session_id=sid, status="awaiting_approval", current_step="awaiting_approval")
        db.add_all([j_queued, j_running, j_ok])
        db.commit()
        q_id, r_id, ok_id = j_queued.job_id, j_running.job_id, j_ok.job_id
    finally:
        db.close()

    recovered = recover_stuck_jobs(session_factory=TestingSessionLocal)
    assert recovered == 2

    db = TestingSessionLocal()
    try:
        assert db.get(OptimizationJob, q_id).status == "failed"
        assert db.get(OptimizationJob, r_id).status == "failed"
        assert "retryable" in db.get(OptimizationJob, r_id).error_message
        assert db.get(OptimizationJob, ok_id).status == "awaiting_approval"
        events = db.query(AuditEvent).filter(AuditEvent.event_type == "JOB_RECOVERED_STUCK").all()
        assert len(events) == 2
    finally:
        db.close()


def test_budgeted_llm_adapter_enforces_hard_cap():
    inner = _CountingInnerAdapter()
    budgeted = BudgetedLLMAdapter(inner=inner, max_calls=3)

    for _ in range(3):
        res = budgeted.generate_structured("p", _StubModel, lambda: _StubModel(ok=True))
        assert res.provider == "stub_cloud"
        assert res.fallback_used is False

    # 4th call must NOT hit inner adapter and must fall back deterministically
    fourth = budgeted.generate_structured("p", _StubModel, lambda: _StubModel(ok=True))
    assert inner.invocations == 3
    assert budgeted.calls_used == 3
    assert fourth.provider == "deterministic_fallback"
    assert fourth.fallback_used is True
    assert fourth.reason == "llm_call_budget_exhausted"


def test_execute_optimization_job_records_and_respects_llm_budget(test_client):
    client, TestingSessionLocal = test_client
    sid = "llm_cap_job_judge"
    client.get(f"/api/v1/demo/state?session_id={sid}")

    db = TestingSessionLocal()
    try:
        job = OptimizationJob(session_id=sid, status="queued", current_step="queued")
        db.add(job)
        db.commit()
        job_id = job.job_id
    finally:
        db.close()

    inner = _CountingInnerAdapter()
    execute_optimization_job(job_id, session_factory=TestingSessionLocal, llm_adapter=inner)

    job_resp = client.get(
        f"/api/v1/jobs/{job_id}",
        headers={"X-Demo-Session": sid},
    ).json()
    assert job_resp["status"] == "awaiting_approval"
    assert job_resp["llm_metadata"]["max_calls"] == 3
    assert job_resp["llm_metadata"]["calls_used"] <= 3
    assert inner.invocations <= 3


def test_execute_job_error_recovers_cleanly_and_sanitizes_message(test_client):
    client, TestingSessionLocal = test_client
    sid = "err_recovery_clean"
    client.get(f"/api/v1/demo/state?session_id={sid}")

    db = TestingSessionLocal()
    try:
        job = OptimizationJob(session_id=sid, status="queued", current_step="queued")
        db.add(job)
        db.commit()
        job_id = job.job_id
    finally:
        db.close()

    class _ExplodingAdapter(LLMAdapter):
        def generate_structured(self, prompt, schema_model, fallback_factory, cache_key_prefix="llm"):
            raise RuntimeError("secret_internal_connection_string_should_not_leak")

    execute_optimization_job(job_id, session_factory=TestingSessionLocal, llm_adapter=_ExplodingAdapter())

    res = client.get(f"/api/v1/jobs/{job_id}", headers={"X-Demo-Session": sid}).json()
    assert res["status"] == "failed"
    assert "secret_internal" not in (res["error_message"] or "")


def test_low_data_verifier_abstains_and_copy_only_failure_keeps_arm():
    from app.agents.graph import build_optimization_graph
    from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
    from app.simulation.engine import generate_initial_storefront

    sim = generate_initial_storefront(seed=42)
    low_data_products = [
        {**p, "visitors": 120, "bot_clicks": 20, "conversions": 4}
        for p in sim["products"]
    ]
    arms = [
        {
            **arm,
            "alpha": 2.0,
            "beta": 2.0,
            "pulls": 0,
            "total_reward": 0.0,
            "linucb_a": initial_linucb_matrices()[0],
            "linucb_b": initial_linucb_matrices()[1],
        }
        for arm in DEFAULT_BANDIT_ARMS
    ]
    graph = build_optimization_graph()
    out = graph.invoke(
        {
            "session_id": "low_data_abstain_test",
            "job_id": "job_low_data",
            "seed": 42,
            "products": low_data_products,
            "telemetry_snapshot": sim["telemetry_snapshot"],
            "bandit_arms": arms,
            "excluded_arms": [],
            "revision_count": 0,
            "max_revisions": 2,
            "traces": [],
        }
    )
    assert out["final_status"] == "awaiting_approval"
    assert out["verification"]["passed"] is True
    assert out["verification"]["checks"]["sufficient_sample_support"] is True


def test_copy_only_failure_preserves_ml_arm_and_tracks_llm_nodes():
    from app.agents.graph import build_optimization_graph
    from app.agents.schemas import AudienceDiagnosis, PricingProposalSchema
    from app.llm.adapter import LLMCallResult
    from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
    from app.simulation.engine import generate_initial_storefront

    class _DeceptiveOnceAdapter(LLMAdapter):
        def __init__(self) -> None:
            self.pricing_calls = 0

        def generate_structured(self, prompt, schema_model, fallback_factory, cache_key_prefix="llm"):
            if schema_model is AudienceDiagnosis:
                return LLMCallResult(
                    data=fallback_factory(),
                    provider="gemini",
                    model="gemini-3.8-flash",
                    fallback_used=False,
                    cached=False,
                    reason="ok",
                )
            self.pricing_calls += 1
            base = fallback_factory()
            if self.pricing_calls == 1:
                assert isinstance(base, PricingProposalSchema)
                return LLMCallResult(
                    data=base.model_copy(
                        update={"rationale": "Guaranteed viral sales with zero downside!"}
                    ),
                    provider="gemini",
                    model="gemini-3.8-flash",
                    fallback_used=False,
                    cached=False,
                    reason="deceptive_draft",
                )
            return LLMCallResult(
                data=base,
                provider="gemini",
                model="gemini-3.8-flash",
                fallback_used=False,
                cached=False,
                reason="revised_clean",
            )

    sim = generate_initial_storefront(seed=42)
    arms = [
        {
            **arm,
            "alpha": 2.0,
            "beta": 2.0,
            "pulls": 0,
            "total_reward": 0.0,
            "linucb_a": initial_linucb_matrices()[0],
            "linucb_b": initial_linucb_matrices()[1],
        }
        for arm in DEFAULT_BANDIT_ARMS
    ]
    adapter = _DeceptiveOnceAdapter()
    graph = build_optimization_graph(llm_adapter=adapter)
    out = graph.invoke(
        {
            "session_id": "copy_only_test",
            "job_id": "job_copy_only",
            "seed": 42,
            "products": sim["products"],
            "telemetry_snapshot": sim["telemetry_snapshot"],
            "bandit_arms": arms,
            "excluded_arms": [],
            "revision_count": 0,
            "max_revisions": 2,
            "traces": [],
        }
    )
    assert out["revision_count"] == 1
    assert out["excluded_arms"] == []
    assert out["final_status"] == "awaiting_approval"
    assert set(out["llm_nodes"].keys()) == {"audience_agent", "pricing_agent"}


def test_budgeted_adapter_does_not_charge_cache_hits():
    from app.llm.adapter import BudgetedLLMAdapter, LLMCallResult
    from pydantic import BaseModel

    class _Item(BaseModel):
        value: str

    class _CacheAwareInner(LLMAdapter):
        def __init__(self) -> None:
            self.calls = 0

        def generate_structured(self, prompt, schema_model, fallback_factory, cache_key_prefix="llm"):
            self.calls += 1
            is_cached = self.calls <= 2
            return LLMCallResult(
                data=fallback_factory(),
                provider="gemini",
                model="gemini-3.8-flash",
                fallback_used=False,
                cached=is_cached,
                reason="ok",
            )

    budgeted = BudgetedLLMAdapter(inner=_CacheAwareInner(), max_calls=2)
    first = budgeted.generate_structured("p1", _Item, lambda: _Item(value="a"))
    second = budgeted.generate_structured("p1", _Item, lambda: _Item(value="a"))
    third = budgeted.generate_structured("p1", _Item, lambda: _Item(value="a"))

    assert first.cached is True
    assert second.cached is True
    assert third.cached is False
    assert budgeted.calls_used == 1


def test_execute_job_enforces_job_timeout_seconds(test_client, monkeypatch):
    import time
    from app.core.config import get_settings

    client, TestingSessionLocal = test_client
    sid = "job_timeout_test"
    client.get(f"/api/v1/demo/state?session_id={sid}")

    db = TestingSessionLocal()
    try:
        job = OptimizationJob(session_id=sid, status="queued", current_step="queued")
        db.add(job)
        db.commit()
        job_id = job.job_id
    finally:
        db.close()

    monkeypatch.setenv("JOB_TIMEOUT_SECONDS", "1")
    get_settings.cache_clear()

    class _SlowAdapter(LLMAdapter):
        def generate_structured(self, prompt, schema_model, fallback_factory, cache_key_prefix="llm"):
            time.sleep(1.4)
            return DeterministicFallbackAdapter("slow").generate_structured(
                prompt, schema_model, fallback_factory, cache_key_prefix
            )

    try:
        execute_optimization_job(
            job_id,
            session_factory=TestingSessionLocal,
            llm_adapter=_SlowAdapter(),
        )
    finally:
        monkeypatch.delenv("JOB_TIMEOUT_SECONDS", raising=False)
        get_settings.cache_clear()

    res = client.get(f"/api/v1/jobs/{job_id}", headers={"X-Demo-Session": sid}).json()
    assert res["status"] == "failed"
    assert "TimeoutError" in (res["error_message"] or "")
