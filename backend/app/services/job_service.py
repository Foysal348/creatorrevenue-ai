"""Persistent optimization job runner and human-approved A/B execution service."""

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
from app.simulation.engine import (
    SEGMENT_PROFILES,
    ZYRELYX_PLATFORM_FEE_RATE,
    run_ab_experiment,
)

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
                "baseline_price": p.baseline_price,
                "current_price": p.current_price,
                "superlink_rank": p.superlink_rank,
                "visitors": p.visitors,
                "bot_clicks": p.bot_clicks,
                "conversions": p.conversions,
                "gross_revenue": p.gross_revenue,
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
                current_price=proposal_data["current_price"],
                proposed_price=proposal_data["proposed_price"],
                price_delta_pct=proposal_data["price_delta_pct"],
                projected_rpv_lift_pct=proposal_data["projected_rpv_lift_pct"],
                projected_net_payout_delta=proposal_data["projected_net_payout_delta"],
                confidence=proposal_data["confidence"],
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
    """Handle human-in-the-loop approval/rejection and execute closed-loop A/B + bandit update."""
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

    organic_visitors = max(1, product.visitors - product.bot_clicks)
    base_cvr = product.conversions / organic_visitors

    ab = run_ab_experiment(
        baseline_price=product.baseline_price,
        current_price=product.current_price,
        proposed_price=proposal.proposed_price,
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
        control_gross_revenue=ab.control_gross_revenue,
        treatment_gross_revenue=ab.treatment_gross_revenue,
        zyrelyx_fee_amount=ab.zyrelyx_fee_amount,
        creator_net_payout=ab.creator_net_payout,
        rpv_lift_pct=ab.rpv_lift_pct,
        p_value=ab.p_value,
        winner=ab.winner,
        bandit_reward=ab.bandit_reward,
        is_simulated=True,
    )
    db.add(exp)

    # Apply storefront state updates & Zyrelyx 90/10 payout math
    if ab.winner == "treatment":
        product.current_price = proposal.proposed_price
        if proposal.action_type == "superlink_reorder":
            product.superlink_rank = 1

    product.visitors += ab.visitors_per_arm
    product.conversions += ab.treatment_conversions
    product.gross_revenue = round(product.gross_revenue + ab.treatment_gross_revenue, 2)

    demo_session.cycle_count += 1
    demo_session.total_visitors += ab.visitors_per_arm
    demo_session.total_conversions += ab.treatment_conversions
    demo_session.gross_revenue = round(demo_session.gross_revenue + ab.treatment_gross_revenue, 2)
    demo_session.platform_fee_total = round(
        demo_session.gross_revenue * ZYRELYX_PLATFORM_FEE_RATE, 2
    )
    demo_session.creator_net_payout = round(
        demo_session.gross_revenue - demo_session.platform_fee_total, 2
    )
    demo_session.protected_hold_amount = round(
        demo_session.protected_hold_amount + ab.creator_net_payout, 2
    )

    # Closed-loop Contextual Bandit posterior update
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
            current_price=proposal.current_price,
            baseline_price=product.baseline_price,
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
                    f"${ab.creator_net_payout:.2f} creator net payout (90%), "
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
