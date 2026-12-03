"""Persistent job runner, idempotent storefront apply with expected_version, and rollback."""

from __future__ import annotations

import concurrent.futures
from datetime import datetime, timezone
import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.agents.graph import build_optimization_graph
from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import (
    AgentTrace,
    AuditEvent,
    BanditArmState,
    DemoSession,
    ExperimentRun,
    OptimizationJob,
    Proposal,
    StorefrontAction,
    StorefrontProduct,
    StorefrontVersion,
)
from app.llm.adapter import BudgetedLLMAdapter, LLMAdapter, get_llm_adapter
from app.ml.bandit import build_context_vector, update_arm_posterior
from app.policy.rules import compute_platform_fee_cents, evaluate_price_policy
from app.services.demo_service import (
    ensure_demo_session,
    ensure_per_sku_bandit_arms,
    make_scoped_arm_id,
    parse_scoped_arm_id,
    snapshot_products,
)
from app.simulation.engine import DEFAULT_PRODUCTS, SEGMENT_PROFILES, run_ab_experiment

logger = logging.getLogger(__name__)
_SKU_BASE_CVR = {p["sku"]: float(p["base_cvr"]) for p in DEFAULT_PRODUCTS}


class VersionConflictError(Exception):
    """Raised when expected_version mismatches or rollback conflicts (HTTP 409)."""


class PolicyViolationError(ValueError):
    """Raised when deterministic Safety Policy blocks an apply decision (HTTP 422)."""


def _lock_session(db: Session, session_id: str) -> DemoSession | None:
    """Lock the tenant DemoSession row on PostgreSQL to serialize concurrent mutations."""
    q = db.query(DemoSession).filter(DemoSession.session_id == session_id)
    if db.bind is not None and db.bind.dialect.name != "sqlite":
        q = q.with_for_update()
    return q.first()


def recover_stuck_jobs(session_factory: sessionmaker | None = None) -> int:
    """Mark any queued/running jobs left behind by an unexpected restart as retryable failed."""
    factory = session_factory or SessionLocal
    db = factory()
    try:
        stuck = (
            db.query(OptimizationJob)
            .filter(OptimizationJob.status.in_(["queued", "running"]))
            .all()
        )
        for job in stuck:
            prev_status = job.status
            job.status = "failed"
            job.current_step = "failed"
            job.error_message = "Recovered stuck job after backend restart (retryable)."
            db.add(
                AuditEvent(
                    session_id=job.session_id,
                    job_id=job.job_id,
                    event_type="JOB_RECOVERED_STUCK",
                    payload_json={
                        "job_id": job.job_id,
                        "previous_status": prev_status,
                        "retryable": True,
                    },
                )
            )
        if stuck:
            db.commit()
        return len(stuck)
    finally:
        db.close()


def create_optimization_job(
    db: Session,
    *,
    session_id: str,
    focus_product_sku: str | None = None,
) -> OptimizationJob:
    """Persist a queued OptimizationJob so callers receive an immediate 202 response."""
    job = OptimizationJob(
        session_id=session_id,
        status="queued",
        current_step="queued",
        focus_product_sku=focus_product_sku,
        is_simulated=True,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def execute_optimization_job(
    job_id: str,
    *,
    session_factory: sessionmaker | None = None,
    llm_adapter: LLMAdapter | None = None,
) -> None:
    """Execute the LangGraph pipeline for a persisted OptimizationJob without holding DB connections across LLM calls."""
    factory = session_factory or SessionLocal
    db = factory()
    try:
        job = db.get(OptimizationJob, job_id)
        if job is None:
            return

        demo_session = db.get(DemoSession, job.session_id)
        if demo_session is None:
            job.status = "failed"
            job.current_step = "failed"
            job.error_message = "Demo session not found."
            db.commit()
            return

        initial_version = int(demo_session.current_version)
        session_id_val = demo_session.session_id
        seed_val = int(demo_session.seed)
        cycle_count_val = int(demo_session.cycle_count)
        telemetry_val = dict(demo_session.telemetry_snapshot or {})
        focus_sku_val = job.focus_product_sku

        job.status = "running"
        job.current_step = "audience_agent"
        db.commit()

        products = (
            db.query(StorefrontProduct)
            .filter(StorefrontProduct.session_id == session_id_val)
            .all()
        )
        bandit_arms = ensure_per_sku_bandit_arms(db, session_id_val, products)

        product_dicts = [
            {
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "baseline_price_cents": p.baseline_price_cents,
                "current_price_cents": p.current_price_cents,
                "cost_cents": p.cost_cents,
                "min_price_cents": p.min_price_cents,
                "max_price_cents": p.max_price_cents,
                "superlink_rank": p.superlink_rank,
                "visitors": p.visitors,
                "bot_clicks": p.bot_clicks,
                "conversions": p.conversions,
                "gross_cents": p.gross_cents,
                "elasticity_prior": p.elasticity_prior,
            }
            for p in products
        ]
        bandit_arms_by_sku: dict[str, list[dict]] = {p.sku: [] for p in products}
        arm_dicts = []
        for a in bandit_arms:
            sku_scope, base_arm_id = parse_scoped_arm_id(a.arm_id)
            arm_entry = {
                "arm_id": base_arm_id,
                "scoped_arm_id": a.arm_id,
                "label": a.label,
                "action_type": a.action_type,
                "price_multiplier": a.price_multiplier,
                "alpha": a.alpha,
                "beta": a.beta,
                "pulls": a.pulls,
                "total_reward": a.total_reward,
                "linucb_a": a.linucb_a,
                "linucb_b": a.linucb_b,
            }
            if sku_scope and sku_scope in bandit_arms_by_sku:
                bandit_arms_by_sku[sku_scope].append(arm_entry)
            else:
                arm_dicts.append(arm_entry)
        if not arm_dicts and product_dicts:
            arm_dicts = list(bandit_arms_by_sku.get(product_dicts[0]["sku"], []))

        observed_history: dict[str, list[dict]] = {}
        for p in products:
            observed_history[p.sku] = [
                {
                    "offered_price_cents": p.current_price_cents,
                    "clean_visits": max(1, p.visitors - p.bot_clicks),
                    "conversions": p.conversions,
                }
            ]

        past_experiments = (
            db.query(ExperimentRun, Proposal)
            .join(Proposal, ExperimentRun.proposal_id == Proposal.proposal_id)
            .filter(ExperimentRun.session_id == session_id_val)
            .all()
        )
        for exp, prop in past_experiments:
            sku_hist = observed_history.setdefault(prop.target_sku, [])
            sku_hist.append(
                {
                    "offered_price_cents": prop.current_price_cents,
                    "clean_visits": exp.visitors_per_arm,
                    "conversions": exp.control_conversions,
                }
            )
            sku_hist.append(
                {
                    "offered_price_cents": prop.proposed_price_cents,
                    "clean_visits": exp.visitors_per_arm,
                    "conversions": exp.treatment_conversions,
                }
            )
    except Exception as exc:
        logger.exception("Optimization job %s setup failed", job_id)
        db.rollback()
        try:
            job = db.get(OptimizationJob, job_id)
            if job is not None:
                job.status = "failed"
                job.current_step = "failed"
                job.error_message = f"{type(exc).__name__}: optimization setup failed."
                db.commit()
        except Exception:
            db.rollback()
        return
    finally:
        db.close()

    def persist_trace(entry: dict) -> None:
        trace_db = factory()
        try:
            trace_job = trace_db.get(OptimizationJob, job_id)
            if trace_job is None:
                return
            trace = AgentTrace(
                job_id=job_id,
                sequence=entry["sequence"],
                agent_name=entry["agent_name"],
                status=entry["status"],
                summary=entry["summary"],
                payload=entry["payload"],
                duration_ms=entry["duration_ms"],
            )
            trace_db.add(trace)
            trace_job.current_step = entry["agent_name"]
            trace_db.commit()
        finally:
            trace_db.close()

    try:
        budgeted_adapter = BudgetedLLMAdapter(
            inner=llm_adapter or get_llm_adapter(),
            max_calls=get_settings().max_llm_calls_per_run,
        )
        graph = build_optimization_graph(llm_adapter=budgeted_adapter, trace_callback=persist_trace)
        graph_input = {
            "session_id": session_id_val,
            "job_id": job_id,
            "seed": seed_val + cycle_count_val,
            "focus_sku": focus_sku_val,
            "products": product_dicts,
            "telemetry_snapshot": telemetry_val,
            "bandit_arms": arm_dicts,
            "bandit_arms_by_sku": bandit_arms_by_sku,
            "observed_history": observed_history,
            "excluded_arms": [],
            "revision_count": 0,
            "max_revisions": 2,
            "traces": [],
        }
        job_timeout = max(1, int(get_settings().job_timeout_seconds))
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(graph.invoke, graph_input)
            final_state = future.result(timeout=job_timeout)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        proposal_data = final_state.get("proposal") or {}
        verification_data = final_state.get("verification") or {}
        final_status = final_state.get("final_status", "awaiting_approval")

        save_db = factory()
        try:
            save_job = save_db.get(OptimizationJob, job_id)
            if save_job is None:
                return
            if proposal_data:
                proposal = Proposal(
                    job_id=job_id,
                    session_id=session_id_val,
                    expected_version=initial_version,
                    target_sku=proposal_data["target_sku"],
                    target_product_name=proposal_data["target_product_name"],
                    target_segment=proposal_data["target_segment"],
                    action_type=proposal_data["action_type"],
                    arm_id=proposal_data["arm_id"],
                    current_price_cents=int(proposal_data["current_price_cents"]),
                    proposed_price_cents=int(proposal_data["proposed_price_cents"]),
                    price_delta_pct=float(proposal_data["price_delta_pct"]),
                    projected_rpv_lift_pct=float(proposal_data["projected_rpv_lift_pct"]),
                    projected_net_payout_delta_cents=int(proposal_data["projected_net_payout_delta_cents"]),
                    confidence=float(proposal_data["confidence"]),
                    rationale=proposal_data["rationale"],
                    guardrail_checks=verification_data.get("checks", {}),
                    revision_count=int(final_state.get("revision_count", 0)),
                    status="awaiting_approval" if final_status == "awaiting_approval" else "rejected_by_guardrail",
                    is_simulated=True,
                )
                save_db.add(proposal)

            save_job.status = final_status
            save_job.current_step = final_status
            llm_meta = dict(final_state.get("llm_metadata", {}))
            llm_meta["calls_used"] = budgeted_adapter.calls_used
            llm_meta["max_calls"] = budgeted_adapter.max_calls
            save_job.llm_metadata = llm_meta
            save_job.result_summary = {
                "diagnosis": final_state.get("diagnosis", {}),
                "verification": verification_data,
            }
            save_db.commit()
        finally:
            save_db.close()
    except Exception as exc:
        logger.exception("Optimization job %s failed", job_id)
        err_db = factory()
        try:
            err_job = err_db.get(OptimizationJob, job_id)
            if err_job is not None:
                err_job.status = "failed"
                err_job.current_step = "failed"
                err_job.error_message = f"{type(exc).__name__}: optimization failed."
                err_db.commit()
        except Exception:
            err_db.rollback()
        finally:
            err_db.close()


def decide_on_proposal(
    db: Session,
    *,
    proposal_id: str,
    decision: str,
    visitors_per_arm: int = 500,
    expected_version: int | None = None,
    idempotency_key: str | None = None,
    caller_session_id: str | None = None,
) -> tuple[Proposal, ExperimentRun | None, StorefrontAction | None, bool]:
    """Approve/reject proposal with row lock, optimistic expected_version, idempotency, and audit."""
    proposal = db.get(Proposal, proposal_id)
    if proposal is None or (caller_session_id and proposal.session_id != caller_session_id):
        raise KeyError(f"Proposal '{proposal_id}' not found")

    demo_session = _lock_session(db, proposal.session_id)
    if demo_session is None:
        raise KeyError("Associated demo session missing")
    db.refresh(proposal)

    resolved_idem = idempotency_key or f"apply_{proposal.proposal_id}"

    if decision == "approve":
        # Idempotent duplicate apply returns the exact stored receipt without mutating DB
        existing_action = (
            db.query(StorefrontAction)
            .filter(
                StorefrontAction.session_id == proposal.session_id,
                (
                    (StorefrontAction.proposal_id == proposal.proposal_id)
                    | (StorefrontAction.idempotency_key == resolved_idem)
                ),
                StorefrontAction.action_type == "apply",
            )
            .first()
        )
        if existing_action is not None:
            if existing_action.proposal_id != proposal.proposal_id:
                raise VersionConflictError(
                    "Idempotency key already used for a different proposal"
                )
            existing_exp = (
                db.query(ExperimentRun)
                .filter(ExperimentRun.proposal_id == proposal.proposal_id)
                .first()
            )
            return proposal, existing_exp, existing_action, True

    if proposal.status != "awaiting_approval":
        raise VersionConflictError(
            f"Proposal '{proposal_id}' already resolved with status '{proposal.status}'"
        )

    now = datetime.now(timezone.utc)
    job = db.get(OptimizationJob, proposal.job_id)

    if decision == "reject":
        proposal.status = "rejected"
        proposal.decided_at = now
        if job is not None:
            job.status = "completed"
            job.current_step = "rejected_by_creator"
        db.add(
            AuditEvent(
                session_id=proposal.session_id,
                job_id=proposal.job_id,
                event_type="PROPOSAL_REJECTED",
                payload_json={"proposal_id": proposal.proposal_id, "target_sku": proposal.target_sku},
            )
        )
        db.commit()
        db.refresh(proposal)
        return proposal, None, None, False

    all_products = (
        db.query(StorefrontProduct)
        .filter(StorefrontProduct.session_id == proposal.session_id)
        .order_by(StorefrontProduct.superlink_rank.asc())
        .all()
    )
    product = next((p for p in all_products if p.sku == proposal.target_sku), None)
    if product is None:
        raise KeyError("Associated storefront product missing")

    # Optimistic concurrency / stale version check
    check_version = expected_version if expected_version is not None else proposal.expected_version
    if check_version != demo_session.current_version:
        db.add(
            AuditEvent(
                session_id=demo_session.session_id,
                job_id=proposal.job_id,
                event_type="ACTION_STALE_CONFLICT",
                payload_json={
                    "proposal_id": proposal.proposal_id,
                    "expected_version": check_version,
                    "current_version": demo_session.current_version,
                },
            )
        )
        db.commit()
        raise VersionConflictError(
            f"Stale storefront version: expected v{check_version}, "
            f"current version is v{demo_session.current_version}."
        )

    # Re-enforce deterministic Safety Policy in transaction before apply
    policy = evaluate_price_policy(
        baseline_price_cents=product.baseline_price_cents,
        current_price_cents=product.current_price_cents,
        proposed_price_cents=proposal.proposed_price_cents,
        cost_cents=product.cost_cents,
        min_price_cents=product.min_price_cents,
        max_price_cents=product.max_price_cents,
        confidence=proposal.confidence,
        rationale=proposal.rationale,
    )
    if not policy.passed:
        db.add(
            AuditEvent(
                session_id=demo_session.session_id,
                job_id=proposal.job_id,
                event_type="ACTION_POLICY_BLOCKED",
                payload_json={
                    "proposal_id": proposal.proposal_id,
                    "checks": policy.checks,
                    "feedback": policy.feedback,
                },
            )
        )
        db.commit()
        raise PolicyViolationError(policy.feedback)

    organic_visitors = max(1, product.visitors - product.bot_clicks)
    base_cvr = _SKU_BASE_CVR.get(
        product.sku,
        min(0.25, max(0.005, (product.conversions / organic_visitors) / max(0.2, (product.current_price_cents / max(1, product.baseline_price_cents)) ** product.elasticity_prior))),
    )

    ab = run_ab_experiment(
        baseline_price_cents=product.baseline_price_cents,
        current_price_cents=product.current_price_cents,
        proposed_price_cents=proposal.proposed_price_cents,
        cost_cents=product.cost_cents,
        elasticity=product.elasticity_prior,
        action_type=proposal.action_type,
        segment=proposal.target_segment,
        superlink_rank=product.superlink_rank,
        base_cvr=base_cvr,
        visitors_per_arm=visitors_per_arm,
        seed=demo_session.seed + demo_session.cycle_count + 7,
    )

    exp = ExperimentRun(
        proposal_id=proposal.proposal_id,
        session_id=proposal.session_id,
        arm_id=proposal.arm_id,
        visitors_per_arm=ab.visitors_per_arm,
        control_conversions=ab.control_conversions,
        treatment_conversions=ab.treatment_conversions,
        control_gross_cents=ab.control_gross_cents,
        treatment_gross_cents=ab.treatment_gross_cents,
        zyrelyx_fee_cents=ab.zyrelyx_fee_cents,
        creator_net_payout_cents=ab.creator_net_payout_cents,
        refund_cents=ab.refund_cents,
        variable_cost_cents=ab.variable_cost_cents,
        net_contribution_cents=ab.net_contribution_cents,
        rpv_lift_pct=ab.rpv_lift_pct,
        p_value=ab.p_value,
        winner=ab.winner,
        bandit_reward=ab.bandit_reward,
        is_simulated=True,
    )
    db.add(exp)

    # Apply approved price change to sandbox storefront & create immutable StorefrontVersion snapshot
    before_version = demo_session.current_version
    after_version = before_version + 1
    old_price_cents = product.current_price_cents
    if proposal.action_type != "NO_CHANGE":
        product.current_price_cents = proposal.proposed_price_cents

    product.visitors += ab.visitors_per_arm
    product.conversions += ab.treatment_conversions
    product.gross_cents += ab.treatment_gross_cents

    demo_session.current_version = after_version
    demo_session.cycle_count += 1
    demo_session.total_visitors += ab.visitors_per_arm
    demo_session.total_conversions += ab.treatment_conversions
    demo_session.gross_cents += ab.treatment_gross_cents
    demo_session.platform_fee_cents = compute_platform_fee_cents(demo_session.gross_cents)
    demo_session.creator_net_cents = demo_session.gross_cents - demo_session.platform_fee_cents
    demo_session.protected_hold_cents += compute_platform_fee_cents(
        ab.creator_net_payout_cents, fee_bps=3500
    )

    snapshot = snapshot_products(all_products)
    db.add(
        StorefrontVersion(
            session_id=demo_session.session_id,
            version=after_version,
            snapshot_json=snapshot,
            reason=f"apply:{proposal.action_type}:{product.sku}",
        )
    )

    receipt = {
        "target_sku": product.sku,
        "action_type": proposal.action_type,
        "old_price_cents": old_price_cents,
        "new_price_cents": product.current_price_cents,
        "before_version": before_version,
        "after_version": after_version,
        "is_simulated": True,
    }
    action = StorefrontAction(
        session_id=demo_session.session_id,
        proposal_id=proposal.proposal_id,
        idempotency_key=resolved_idem,
        action_type="apply",
        before_version=before_version,
        after_version=after_version,
        receipt_json=receipt,
        status="applied",
    )
    db.add(action)
    db.add(
        AuditEvent(
            session_id=demo_session.session_id,
            job_id=proposal.job_id,
            event_type="ACTION_APPLIED",
            payload_json={
                "action_id": action.action_id,
                "proposal_id": proposal.proposal_id,
                **receipt,
            },
        )
    )

    scoped_arm_id = make_scoped_arm_id(proposal.target_sku, proposal.arm_id)
    arm = (
        db.query(BanditArmState)
        .filter(
            BanditArmState.session_id == proposal.session_id,
            BanditArmState.arm_id == scoped_arm_id,
        )
        .first()
    )
    if arm is None:
        arm = (
            db.query(BanditArmState)
            .filter(
                BanditArmState.session_id == proposal.session_id,
                BanditArmState.arm_id == proposal.arm_id,
            )
            .first()
        )
    if arm is not None:
        seg_sens = SEGMENT_PROFILES.get(
            proposal.target_segment, SEGMENT_PROFILES["youtube_tech_learners"]
        )["price_sensitivity"]
        ctx = build_context_vector(
            current_price_cents=proposal.current_price_cents,
            baseline_price_cents=product.baseline_price_cents,
            bot_ratio=product.bot_clicks / max(1, product.visitors),
            organic_cvr=base_cvr,
            segment_sensitivity=seg_sens,
            prior_elasticity=product.elasticity_prior,
        )
        updated = update_arm_posterior(
            arm_state={
                "alpha": arm.alpha,
                "beta": arm.beta,
                "pulls": arm.pulls,
                "total_reward": arm.total_reward,
                "linucb_a": arm.linucb_a,
                "linucb_b": arm.linucb_b,
            },
            context_vec=ctx,
            reward=ab.bandit_reward,
            won=ab.winner == "treatment",
        )
        arm.alpha = updated["alpha"]
        arm.beta = updated["beta"]
        arm.pulls = updated["pulls"]
        arm.total_reward = updated["total_reward"]
        arm.linucb_a = updated["linucb_a"]
        arm.linucb_b = updated["linucb_b"]

    proposal.status = "approved"
    proposal.decided_at = now
    if job is not None:
        job.status = "completed"
        job.current_step = "execution_completed"
        db.add(
            AgentTrace(
                job_id=job.job_id,
                sequence=len(job.traces) + 1,
                agent_name="execution_agent",
                status="completed",
                summary=(
                    f"Applied v{before_version}->v{after_version} and ran simulated A/B test ({ab.winner}): "
                    f"${ab.creator_net_payout_cents / 100:.2f} creator net payout (90%), "
                    f"{ab.rpv_lift_pct:+.2f}% RPV lift."
                ),
                payload={
                    "action_id": action.action_id,
                    "experiment_id": exp.experiment_id,
                    "before_version": before_version,
                    "after_version": after_version,
                },
                duration_ms=12,
            )
        )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        existing_action = (
            db.query(StorefrontAction)
            .filter(
                StorefrontAction.session_id == proposal.session_id,
                (
                    (StorefrontAction.proposal_id == proposal.proposal_id)
                    | (StorefrontAction.idempotency_key == resolved_idem)
                ),
                StorefrontAction.action_type == "apply",
            )
            .first()
        )
        if existing_action is not None:
            if existing_action.proposal_id != proposal.proposal_id:
                raise VersionConflictError(
                    "Idempotency key already used for a different proposal"
                )
            existing_exp = (
                db.query(ExperimentRun)
                .filter(ExperimentRun.proposal_id == proposal.proposal_id)
                .first()
            )
            return db.get(Proposal, proposal.proposal_id) or proposal, existing_exp, existing_action, True
        raise VersionConflictError("Concurrent modification conflicted; please retry.") from exc
    db.refresh(proposal)
    db.refresh(exp)
    db.refresh(action)
    return proposal, exp, action, False


def rollback_storefront_action(
    db: Session,
    *,
    action_id: str,
    caller_session_id: str | None = None,
) -> dict:
    """Restore previous storefront snapshot as a NEW StorefrontVersion with an AuditEvent."""
    action = db.get(StorefrontAction, action_id)
    if action is None or (caller_session_id and action.session_id != caller_session_id):
        raise KeyError(f"Action '{action_id}' not found")

    demo_session = _lock_session(db, action.session_id)
    if demo_session is None:
        raise KeyError(f"DemoSession '{action.session_id}' not found")
    db.refresh(action)

    if action.action_type != "apply":
        raise VersionConflictError(f"Action '{action_id}' is not an apply action.")
    if action.status != "applied":
        raise VersionConflictError(f"Action '{action_id}' already has status '{action.status}'.")

    if demo_session.current_version != action.after_version:
        raise VersionConflictError(
            f"Cannot rollback action '{action_id}' (v{action.after_version}): "
            f"storefront is now at v{demo_session.current_version}."
        )

    prev_version_row = (
        db.query(StorefrontVersion)
        .filter(
            StorefrontVersion.session_id == demo_session.session_id,
            StorefrontVersion.version == action.before_version,
        )
        .first()
    )
    if prev_version_row is None:
        raise KeyError(f"Snapshot for version {action.before_version} not found")

    products = (
        db.query(StorefrontProduct)
        .filter(StorefrontProduct.session_id == demo_session.session_id)
        .order_by(StorefrontProduct.superlink_rank.asc())
        .all()
    )
    snap_by_sku = {item["sku"]: item for item in prev_version_row.snapshot_json}
    for prod in products:
        if prod.sku in snap_by_sku:
            prod.current_price_cents = int(snap_by_sku[prod.sku]["current_price_cents"])
            prod.superlink_rank = int(snap_by_sku[prod.sku]["superlink_rank"])

    old_current_version = demo_session.current_version
    new_version = old_current_version + 1
    demo_session.current_version = new_version
    action.status = "rolled_back"

    restored_snapshot = snapshot_products(products)
    db.add(
        StorefrontVersion(
            session_id=demo_session.session_id,
            version=new_version,
            snapshot_json=restored_snapshot,
            reason=f"rollback:{action.action_id}:to_v{action.before_version}",
        )
    )
    rollback_action = StorefrontAction(
        session_id=demo_session.session_id,
        proposal_id=action.proposal_id,
        idempotency_key=f"rollback_{action.action_id}",
        action_type="rollback",
        before_version=old_current_version,
        after_version=new_version,
        receipt_json={
            "rolled_back_action_id": action.action_id,
            "restored_from_version": action.before_version,
            "before_version": old_current_version,
            "after_version": new_version,
        },
        status="applied",
    )
    db.add(rollback_action)
    audit = AuditEvent(
        session_id=demo_session.session_id,
        job_id=None,
        event_type="ACTION_ROLLED_BACK",
        payload_json={
            "rolled_back_action_id": action.action_id,
            "rollback_action_id": rollback_action.action_id,
            "restored_from_version": action.before_version,
            "before_version": old_current_version,
            "after_version": new_version,
        },
    )
    db.add(audit)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise VersionConflictError("Concurrent rollback conflict; please refresh and retry.") from exc
    db.refresh(audit)
    db.refresh(rollback_action)

    return {
        "action_id": action.action_id,
        "rollback_action_id": rollback_action.action_id,
        "restored_from_version": action.before_version,
        "before_version": old_current_version,
        "after_version": new_version,
        "snapshot": restored_snapshot,
        "audit_event_id": audit.id,
        "session_id": demo_session.session_id,
    }


def run_demo_failure_case(db: Session, *, session_id: str, scenario: str) -> dict:
    """Execute an allowlisted sandbox failure scenario showing deterministic refusal & audit log."""
    demo_session = ensure_demo_session(db, session_id=session_id)

    if scenario == "forbidden_price":
        product = (
            db.query(StorefrontProduct)
            .filter(StorefrontProduct.session_id == demo_session.session_id)
            .order_by(StorefrontProduct.superlink_rank.asc())
            .first()
        )
        if product is None:
            raise KeyError("Storefront product not found")

        forbidden_price_cents = int(round(product.current_price_cents * 1.50))
        policy = evaluate_price_policy(
            baseline_price_cents=product.baseline_price_cents,
            current_price_cents=product.current_price_cents,
            proposed_price_cents=forbidden_price_cents,
            cost_cents=product.cost_cents,
            min_price_cents=product.min_price_cents,
            max_price_cents=product.max_price_cents,
            confidence=0.85,
            rationale="Guided failure-case demo: attempting +50% forbidden price surge.",
        )
        audit = AuditEvent(
            session_id=demo_session.session_id,
            job_id=None,
            event_type="POLICY_REFUSAL_DEMO",
            payload_json={
                "scenario": scenario,
                "sku": product.sku,
                "current_price_cents": product.current_price_cents,
                "attempted_price_cents": forbidden_price_cents,
                "checks": policy.checks,
            },
        )
        db.add(audit)
        db.commit()
        db.refresh(audit)
        return {
            "session_id": demo_session.session_id,
            "scenario": scenario,
            "outcome": "refused_by_policy",
            "http_equivalent": 422,
            "target_sku": product.sku,
            "current_price_cents": product.current_price_cents,
            "attempted_price_cents": forbidden_price_cents,
            "checks": policy.checks,
            "feedback": policy.feedback,
            "audit_event_id": audit.id,
        }

    if scenario == "stale_version":
        stale_expected_version = max(0, demo_session.current_version - 1)
        if stale_expected_version == demo_session.current_version:
            stale_expected_version = demo_session.current_version + 99
        audit = AuditEvent(
            session_id=demo_session.session_id,
            job_id=None,
            event_type="ACTION_STALE_CONFLICT",
            payload_json={
                "scenario": scenario,
                "expected_version": stale_expected_version,
                "current_version": demo_session.current_version,
            },
        )
        db.add(audit)
        db.commit()
        db.refresh(audit)
        return {
            "session_id": demo_session.session_id,
            "scenario": scenario,
            "outcome": "rejected_stale_version",
            "http_equivalent": 409,
            "expected_version": stale_expected_version,
            "current_version": demo_session.current_version,
            "checks": {"optimistic_version_match": False},
            "feedback": (
                f"Stale storefront version rejected (409): expected v{stale_expected_version}, "
                f"live sandbox is v{demo_session.current_version}. Storefront left unmutated."
            ),
            "audit_event_id": audit.id,
        }

    raise ValueError(f"Unsupported failure-case scenario '{scenario}'")


def should_run_inline() -> bool:
    return get_settings().job_execution_mode.lower() == "inline"
