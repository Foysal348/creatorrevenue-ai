"""Persistent optimization job runner and integer-cent human-approved A/B execution."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from sqlalchemy.orm import Session, sessionmaker

from app.agents.graph import build_optimization_graph
from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import (
    AgentTrace,
    BanditArmState,
    DemoSession,
    ExperimentRun,
    OptimizationJob,
    Proposal,
    StorefrontProduct,
)
from app.llm.adapter import LLMAdapter
from app.ml.bandit import build_context_vector, update_arm_posterior
from app.policy.rules import compute_platform_fee_cents, evaluate_price_policy
from app.simulation.engine import SEGMENT_PROFILES, run_ab_experiment

logger = logging.getLogger(__name__)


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
    """Execute the LangGraph pipeline for a persisted OptimizationJob with error recovery."""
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
            job.error_message = f"DemoSession '{job.session_id}' not found."
            db.commit()
            return

        job.status = "running"
        job.current_step = "audience_agent"
        db.commit()

        products = (
            db.query(StorefrontProduct)
            .filter(StorefrontProduct.session_id == demo_session.session_id)
            .all()
        )
        bandit_arms = (
            db.query(BanditArmState)
            .filter(BanditArmState.session_id == demo_session.session_id)
            .all()
        )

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
        arm_dicts = [
            {
                "arm_id": a.arm_id,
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
            for a in bandit_arms
        ]

        def persist_trace(entry: dict) -> None:
            trace = AgentTrace(
                job_id=job.job_id,
                sequence=entry["sequence"],
                agent_name=entry["agent_name"],
                status=entry["status"],
                summary=entry["summary"],
                payload=entry["payload"],
                duration_ms=entry["duration_ms"],
            )
            db.add(trace)
            job.current_step = entry["agent_name"]
            db.commit()

        graph = build_optimization_graph(llm_adapter=llm_adapter, trace_callback=persist_trace)
        final_state = graph.invoke(
            {
                "session_id": demo_session.session_id,
                "job_id": job.job_id,
                "seed": demo_session.seed + demo_session.cycle_count,
                "focus_sku": job.focus_product_sku,
                "products": product_dicts,
                "telemetry_snapshot": demo_session.telemetry_snapshot or {},
                "bandit_arms": arm_dicts,
                "excluded_arms": [],
                "revision_count": 0,
                "max_revisions": 2,
                "traces": [],
            }
        )

        proposal_data = final_state.get("proposal") or {}
        verification_data = final_state.get("verification") or {}
        final_status = final_state.get("final_status", "awaiting_approval")

        if proposal_data:
            proposal = Proposal(
                job_id=job.job_id,
                session_id=demo_session.session_id,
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
            db.add(proposal)

        job.status = final_status
        job.current_step = final_status
        job.llm_metadata = final_state.get("llm_metadata", {})
        job.result_summary = {
            "diagnosis": final_state.get("diagnosis", {}),
            "verification": verification_data,
        }
        db.commit()
    except Exception as exc:
        logger.exception("Optimization job %s failed", job_id)
        try:
            job = db.get(OptimizationJob, job_id)
            if job is not None:
                job.status = "failed"
                job.current_step = "failed"
                job.error_message = str(exc)
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


def decide_on_proposal(
    db: Session,
    *,
    proposal_id: str,
    decision: str,
    visitors_per_arm: int = 500,
) -> tuple[Proposal, ExperimentRun | None]:
    """Handle human-in-the-loop approval/rejection, enforcing §06 policy again at apply."""
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise KeyError(f"Proposal '{proposal_id}' not found")
    if proposal.status != "awaiting_approval":
        raise ValueError(f"Proposal '{proposal_id}' already resolved with status '{proposal.status}'")

    now = datetime.now(timezone.utc)
    job = db.get(OptimizationJob, proposal.job_id)

    if decision == "reject":
        proposal.status = "rejected"
        proposal.decided_at = now
        if job is not None:
            job.status = "completed"
            job.current_step = "rejected_by_creator"
        db.commit()
        db.refresh(proposal)
        return proposal, None

    demo_session = db.get(DemoSession, proposal.session_id)
    product = (
        db.query(StorefrontProduct)
        .filter(
            StorefrontProduct.session_id == proposal.session_id,
            StorefrontProduct.sku == proposal.target_sku,
        )
        .first()
    )
    if demo_session is None or product is None:
        raise KeyError("Associated demo session or storefront product missing")

    # Enforce deterministic §06 policy again in transaction at apply time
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
        raise ValueError(policy.feedback)

    organic_visitors = max(1, product.visitors - product.bot_clicks)
    base_cvr = product.conversions / organic_visitors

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

    if ab.winner == "treatment" and proposal.action_type != "NO_CHANGE":
        product.current_price_cents = proposal.proposed_price_cents

    product.visitors += ab.visitors_per_arm
    product.conversions += ab.treatment_conversions
    product.gross_cents += ab.treatment_gross_cents

    demo_session.cycle_count += 1
    demo_session.total_visitors += ab.visitors_per_arm
    demo_session.total_conversions += ab.treatment_conversions
    demo_session.gross_cents += ab.treatment_gross_cents
    demo_session.platform_fee_cents = compute_platform_fee_cents(demo_session.gross_cents)
    demo_session.creator_net_cents = demo_session.gross_cents - demo_session.platform_fee_cents
    demo_session.protected_hold_cents += ab.creator_net_payout_cents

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
                    f"Simulated A/B test finished ({ab.winner}): "
                    f"${ab.creator_net_payout_cents / 100:.2f} creator net payout (90%), "
                    f"{ab.rpv_lift_pct:+.2f}% RPV lift, bandit posteriors updated."
                ),
                payload={"experiment_id": exp.experiment_id, "rpv_lift_pct": ab.rpv_lift_pct},
                duration_ms=12,
            )
        )

    db.commit()
    db.refresh(proposal)
    db.refresh(exp)
    return proposal, exp


def should_run_inline() -> bool:
    return get_settings().job_execution_mode.lower() == "inline"
