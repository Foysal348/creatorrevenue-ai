"""FastAPI REST endpoints for Demo Mode, async LangGraph cycles, approvals, rollback, and benchmarks."""

from __future__ import annotations

import hmac
import json
from pathlib import Path
import tempfile
import threading
import time
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cache import shared_cache
from app.core.config import get_settings
from app.db.database import check_db_health, get_db
from app.db.models import OptimizationJob
from app.ml.bandit import run_reproducible_benchmark
from app.ml.benchmark_suite import run_core_benchmark_suite
from app.services.demo_service import (
    build_demo_state_payload,
    ensure_demo_session,
    reset_demo_session,
    sanitize_session_id,
    serialize_action,
    serialize_experiment,
    serialize_job,
    serialize_proposal,
)
from app.services.job_service import (
    PolicyViolationError,
    VersionConflictError,
    _lock_session,
    create_optimization_job,
    decide_on_proposal,
    execute_optimization_job,
    rollback_storefront_action,
    run_demo_failure_case,
    should_run_inline,
)

router = APIRouter()
_BENCHMARK_RUN_SEM = threading.Semaphore(1)


def verify_gateway_secret(x_gateway_secret: str | None = Header(default=None)) -> None:
    """Enforce shared secret between Vercel reverse proxy and backend (fail closed in production)."""
    settings = get_settings()
    expected = settings.gateway_secret
    if settings.app_env.lower() == "production" and not expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Gateway secret must be configured in production.",
        )
    if expected and not hmac.compare_digest(
        (x_gateway_secret or "").encode("utf-8", errors="surrogatepass"),
        expected.encode("utf-8", errors="surrogatepass"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing gateway secret.",
        )


def require_demo_session(x_demo_session: str | None = Header(default=None)) -> str:
    """Require X-Demo-Session header on session-scoped job, decision, and rollback routes."""
    if not x_demo_session or not x_demo_session.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing required X-Demo-Session header.",
        )
    return sanitize_session_id(x_demo_session)


def _resolve_benchmark_artifact_path() -> Path | None:
    """Locate verified SIMULATION benchmark artifact in repo root or bundled app/data."""
    resolved = Path(__file__).resolve()
    candidates: list[Path] = []
    if len(resolved.parents) > 3:
        candidates.append(resolved.parents[3] / "benchmarks" / "results" / "core_benchmark_latest.json")
    candidates.append(resolved.parents[1] / "data" / "core_benchmark_latest.json")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


class DemoResetRequest(BaseModel):
    session_id: str = Field(min_length=3, max_length=64)
    seed: int = Field(default=42, ge=1, le=999999)


class DemoFailureCaseRequest(BaseModel):
    session_id: str = Field(min_length=3, max_length=64)
    scenario: Literal["forbidden_price", "stale_version"]


class RunCycleRequest(BaseModel):
    session_id: str = Field(min_length=3, max_length=64)
    focus_product_sku: str | None = Field(default=None, max_length=32)


class ProposalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    visitors_per_arm: int = Field(default=500, ge=100, le=5000)
    expected_version: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, max_length=96)


class BenchmarkRequest(BaseModel):
    rounds: int = Field(default=30, ge=5, le=100)
    seed: int = Field(default=42, ge=1, le=999999)


@router.get("/health")
@router.get("/api/health")
def health_check():
    """Health endpoint used by Vercel reverse proxy and cold-start monitors (5s DB ping cache)."""
    settings = get_settings()
    cached_db = shared_cache.get("health:db")
    if cached_db is not None:
        dialect, latency_ms, db_ok = cached_db
    else:
        dialect, latency_ms, db_ok = check_db_health()
        shared_cache.set("health:db", (dialect, latency_ms, db_ok), ttl=5)
    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "database": {
            "dialect": dialect,
            "connected": db_ok,
            "latency_ms": latency_ms,
        },
        "llm": {
            "provider": settings.llm_provider,
            "primary_model": settings.llm_primary_model,
            "fallback_model": settings.llm_fallback_model,
            "api_key_configured": bool(settings.gemini_api_key),
        },
        "job_execution_mode": settings.job_execution_mode,
    }


@router.get("/api/v1/demo/state", dependencies=[Depends(verify_gateway_secret)])
def get_demo_state(
    session_id: str = Query(..., min_length=3, max_length=64),
    seed: int = Query(default=42, ge=1, le=999999),
    db: Session = Depends(get_db),
):
    """Provision (if new) and return an isolated public Demo Mode storefront workspace."""
    session = ensure_demo_session(db, session_id=session_id, seed=seed)
    return build_demo_state_payload(db, session)


@router.post("/api/v1/demo/reset", dependencies=[Depends(verify_gateway_secret)])
def post_demo_reset(
    body: DemoResetRequest,
    db: Session = Depends(get_db),
):
    """Reset only the caller's isolated Demo Mode session."""
    session = reset_demo_session(db, session_id=body.session_id, seed=body.seed)
    return build_demo_state_payload(db, session)


@router.post("/api/v1/demo/failure-case", dependencies=[Depends(verify_gateway_secret)])
def post_demo_failure_case(
    body: DemoFailureCaseRequest,
    db: Session = Depends(get_db),
):
    """Run an allowlisted sandbox failure scenario demonstrating policy refusal & audit logging."""
    result = run_demo_failure_case(db, session_id=body.session_id, scenario=body.scenario)
    session = ensure_demo_session(db, session_id=body.session_id)
    return {
        **result,
        "state": build_demo_state_payload(db, session),
    }


@router.post(
    "/api/v1/cycles/run",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_gateway_secret)],
)
def post_run_cycle(
    body: RunCycleRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Start an asynchronous multi-agent optimization job and return 202 with job_id."""
    session = ensure_demo_session(db, session_id=body.session_id)
    _lock_session(db, session.session_id)
    active_session_jobs = (
        db.query(OptimizationJob)
        .filter(
            OptimizationJob.session_id == session.session_id,
            OptimizationJob.status.in_(["queued", "running"]),
        )
        .count()
    )
    if active_session_jobs >= 1:
        raise HTTPException(
            status_code=429,
            detail="An optimization cycle is already running for this session. Please wait for completion.",
        )
    active_global_jobs = (
        db.query(OptimizationJob)
        .filter(OptimizationJob.status.in_(["queued", "running"]))
        .count()
    )
    if active_global_jobs >= 4:
        raise HTTPException(
            status_code=429,
            detail="Server optimization queue is busy. Please retry in a few seconds.",
        )

    job = create_optimization_job(
        db,
        session_id=session.session_id,
        focus_product_sku=body.focus_product_sku,
    )

    if should_run_inline():
        execute_optimization_job(job.job_id)
        db.expire_all()
        job = db.get(OptimizationJob, job.job_id)
    else:
        background_tasks.add_task(execute_optimization_job, job.job_id)

    return {
        "job_id": job.job_id,
        "session_id": job.session_id,
        "status": job.status,
        "current_step": job.current_step,
        "poll_url": f"/api/v1/jobs/{job.job_id}",
    }


@router.get("/api/v1/jobs/{job_id}", dependencies=[Depends(verify_gateway_secret)])
def get_job_status(
    job_id: str,
    caller_sid: str = Depends(require_demo_session),
    db: Session = Depends(get_db),
):
    """Poll persistent optimization job status, agent traces, and generated proposal."""
    job = db.get(OptimizationJob, job_id)
    if job is None or job.session_id != caller_sid:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return serialize_job(job)


@router.post(
    "/api/v1/proposals/{proposal_id}/decide",
    dependencies=[Depends(verify_gateway_secret)],
)
def post_proposal_decision(
    proposal_id: str,
    body: ProposalDecisionRequest,
    caller_sid: str = Depends(require_demo_session),
    db: Session = Depends(get_db),
):
    """Approve (with optimistic expected_version + idempotency) or reject a verified proposal."""
    try:
        proposal, exp, action, idempotent_replay = decide_on_proposal(
            db,
            proposal_id=proposal_id,
            decision=body.decision,
            visitors_per_arm=body.visitors_per_arm,
            expected_version=body.expected_version,
            idempotency_key=body.idempotency_key,
            caller_session_id=caller_sid,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PolicyViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except VersionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    session = ensure_demo_session(db, session_id=proposal.session_id)
    return {
        "idempotent_replay": idempotent_replay,
        "proposal": serialize_proposal(proposal),
        "action": serialize_action(action) if action else None,
        "experiment": serialize_experiment(exp) if exp else None,
        "state": build_demo_state_payload(db, session),
    }


@router.post(
    "/api/v1/actions/{action_id}/rollback",
    dependencies=[Depends(verify_gateway_secret)],
)
def post_rollback_action(
    action_id: str,
    caller_sid: str = Depends(require_demo_session),
    db: Session = Depends(get_db),
):
    """Restore previous storefront snapshot as a NEW StorefrontVersion with an AuditEvent."""
    try:
        res = rollback_storefront_action(db, action_id=action_id, caller_session_id=caller_sid)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PolicyViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except VersionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    session = ensure_demo_session(db, session_id=res["session_id"])
    return {
        **res,
        "state": build_demo_state_payload(db, session),
    }


@router.get("/api/v1/benchmarks", dependencies=[Depends(verify_gateway_secret)])
def get_core_benchmark_artifact():
    """Return verified SIMULATION benchmark artifact for E01..E06 (cached in memory)."""
    cached = shared_cache.get("core_benchmark_artifact")
    if cached is not None:
        return cached
    artifact_path = _resolve_benchmark_artifact_path()
    if artifact_path is not None:
        data = json.loads(artifact_path.read_text(encoding="utf-8"))
        shared_cache.set("core_benchmark_artifact", data, ttl=300)
        return data
    fallback_tmp = Path(tempfile.gettempdir()) / "core_benchmark_latest.json"
    data = run_core_benchmark_suite(output_path=fallback_tmp)
    shared_cache.set("core_benchmark_artifact", data, ttl=300)
    return data


@router.post("/api/v1/benchmarks/run", dependencies=[Depends(verify_gateway_secret)])
def post_run_benchmark(body: BenchmarkRequest):
    """Run reproducible seeded benchmark comparing Static Baseline vs Heuristic vs CreatorRevenue AI."""
    cache_key = f"bench:{body.rounds}:{body.seed}"
    cached = shared_cache.get(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    if not _BENCHMARK_RUN_SEM.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Another benchmark simulation is currently running. Please retry shortly.",
        )
    try:
        result = run_reproducible_benchmark(rounds=body.rounds, seed=body.seed)
        shared_cache.set(cache_key, result, ttl=get_settings().cache_ttl_seconds)
        return {**result, "cached": False}
    finally:
        _BENCHMARK_RUN_SEM.release()
