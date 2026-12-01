"""Isolated per-session Demo Mode workspace provisioning and state serialization."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models import (
    BanditArmState,
    DemoSession,
    ExperimentRun,
    OptimizationJob,
    Proposal,
    StorefrontProduct,
)
from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
from app.simulation.engine import (
    ZYRELYX_PAYOUT_HOLD_DAYS,
    ZYRELYX_PLATFORM_FEE_RATE,
    generate_initial_storefront,
)


def sanitize_session_id(raw: str | None) -> str:
    if not raw:
        return f"demo_{uuid.uuid4().hex[:10]}"
    cleaned = "".join(ch for ch in raw.strip() if ch.isalnum() or ch in ("-", "_"))
    return cleaned[:60] or f"demo_{uuid.uuid4().hex[:10]}"


def ensure_demo_session(db: Session, session_id: str, seed: int = 42) -> DemoSession:
    """Return an existing isolated demo session or provision a fresh seeded storefront."""
    sid = sanitize_session_id(session_id)
    existing = db.get(DemoSession, sid)
    if existing is not None:
        return existing

    sim = generate_initial_storefront(seed=seed)
    session = DemoSession(
        session_id=sid,
        creator_handle=sim["creator_handle"],
        superlink_url=sim["superlink_url"],
        seed=seed,
        cycle_count=0,
        gross_revenue=sim["gross_revenue"],
        platform_fee_total=sim["platform_fee_total"],
        creator_net_payout=sim["creator_net_payout"],
        protected_hold_amount=sim["protected_hold_amount"],
        total_visitors=sim["total_visitors"],
        bot_clicks_filtered=sim["bot_clicks_filtered"],
        total_conversions=sim["total_conversions"],
        telemetry_snapshot=sim["telemetry_snapshot"],
    )
    db.add(session)

    for prod in sim["products"]:
        db.add(
            StorefrontProduct(
                session_id=sid,
                sku=prod["sku"],
                name=prod["name"],
                category=prod["category"],
                baseline_price=prod["baseline_price"],
                current_price=prod["current_price"],
                superlink_rank=prod["superlink_rank"],
                visitors=prod["visitors"],
                bot_clicks=prod["bot_clicks"],
                conversions=prod["conversions"],
                gross_revenue=prod["gross_revenue"],
                elasticity_prior=prod["elasticity_prior"],
                is_simulated=True,
            )
        )

    for arm in DEFAULT_BANDIT_ARMS:
        a_mat, b_vec = initial_linucb_matrices()
        db.add(
            BanditArmState(
                session_id=sid,
                arm_id=arm["arm_id"],
                label=arm["label"],
                action_type=arm["action_type"],
                price_multiplier=arm["price_multiplier"],
                alpha=2.0,
                beta=2.0,
                pulls=0,
                total_reward=0.0,
                linucb_a=a_mat,
                linucb_b=b_vec,
            )
        )

    db.commit()
    db.refresh(session)
    return session


def reset_demo_session(db: Session, session_id: str, seed: int = 42) -> DemoSession:
    """Reset only the specified demo session without affecting other judges/users."""
    sid = sanitize_session_id(session_id)
    existing = db.get(DemoSession, sid)
    if existing is not None:
        db.delete(existing)
        db.commit()
    return ensure_demo_session(db, sid, seed=seed)


def serialize_proposal(proposal: Proposal) -> dict:
    return {
        "proposal_id": proposal.proposal_id,
        "job_id": proposal.job_id,
        "session_id": proposal.session_id,
        "target_sku": proposal.target_sku,
        "target_product_name": proposal.target_product_name,
        "target_segment": proposal.target_segment,
        "action_type": proposal.action_type,
        "arm_id": proposal.arm_id,
        "current_price": proposal.current_price,
        "proposed_price": proposal.proposed_price,
        "price_delta_pct": proposal.price_delta_pct,
        "projected_rpv_lift_pct": proposal.projected_rpv_lift_pct,
        "projected_net_payout_delta": proposal.projected_net_payout_delta,
        "confidence": proposal.confidence,
        "rationale": proposal.rationale,
        "guardrail_checks": proposal.guardrail_checks,
        "revision_count": proposal.revision_count,
        "status": proposal.status,
        "is_simulated": proposal.is_simulated,
        "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
        "decided_at": proposal.decided_at.isoformat() if proposal.decided_at else None,
    }


def serialize_experiment(exp: ExperimentRun) -> dict:
    return {
        "experiment_id": exp.experiment_id,
        "proposal_id": exp.proposal_id,
        "session_id": exp.session_id,
        "arm_id": exp.arm_id,
        "visitors_per_arm": exp.visitors_per_arm,
        "control_conversions": exp.control_conversions,
        "treatment_conversions": exp.treatment_conversions,
        "control_gross_revenue": exp.control_gross_revenue,
        "treatment_gross_revenue": exp.treatment_gross_revenue,
        "zyrelyx_fee_amount": exp.zyrelyx_fee_amount,
        "creator_net_payout": exp.creator_net_payout,
        "rpv_lift_pct": exp.rpv_lift_pct,
        "p_value": exp.p_value,
        "winner": exp.winner,
        "bandit_reward": exp.bandit_reward,
        "is_simulated": exp.is_simulated,
        "created_at": exp.created_at.isoformat() if exp.created_at else None,
    }


def serialize_job(job: OptimizationJob) -> dict:
    return {
        "job_id": job.job_id,
        "session_id": job.session_id,
        "status": job.status,
        "current_step": job.current_step,
        "focus_product_sku": job.focus_product_sku,
        "error_message": job.error_message,
        "llm_metadata": job.llm_metadata,
        "result_summary": job.result_summary,
        "is_simulated": job.is_simulated,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
        "traces": [
            {
                "sequence": t.sequence,
                "agent_name": t.agent_name,
                "status": t.status,
                "summary": t.summary,
                "payload": t.payload,
                "duration_ms": t.duration_ms,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in job.traces
        ],
        "proposal": serialize_proposal(job.proposal) if job.proposal else None,
    }


def build_demo_state_payload(db: Session, session: DemoSession) -> dict:
    """Serialize complete storefront, telemetry, bandit posteriors, proposals, and experiments."""
    products = (
        db.query(StorefrontProduct)
        .filter(StorefrontProduct.session_id == session.session_id)
        .order_by(StorefrontProduct.superlink_rank.asc())
        .all()
    )
    bandit_arms = (
        db.query(BanditArmState)
        .filter(BanditArmState.session_id == session.session_id)
        .order_by(BanditArmState.arm_id.asc())
        .all()
    )
    proposals = (
        db.query(Proposal)
        .filter(Proposal.session_id == session.session_id)
        .order_by(Proposal.created_at.desc())
        .limit(15)
        .all()
    )
    experiments = (
        db.query(ExperimentRun)
        .filter(ExperimentRun.session_id == session.session_id)
        .order_by(ExperimentRun.created_at.desc())
        .limit(15)
        .all()
    )
    jobs = (
        db.query(OptimizationJob)
        .filter(OptimizationJob.session_id == session.session_id)
        .order_by(OptimizationJob.created_at.desc())
        .limit(10)
        .all()
    )

    organic_visitors = max(1, session.total_visitors - session.bot_clicks_filtered)
    organic_cvr_pct = round((session.total_conversions / organic_visitors) * 100.0, 2)
    rpv = round(session.creator_net_payout / organic_visitors, 2)
    bot_pct = round((session.bot_clicks_filtered / max(1, session.total_visitors)) * 100.0, 2)

    return {
        "session_id": session.session_id,
        "is_simulated": True,
        "simulation_notice": (
            "SIMULATED STOREFRONT ENVIRONMENT — All storefront traffic, conversions, "
            "90/10 Zyrelyx payout calculations, and A/B test outcomes shown in Demo Mode are generated "
            "by a reproducible simulator."
        ),
        "creator_profile": {
            "handle": session.creator_handle,
            "superlink_url": session.superlink_url,
            "zyrelyx_platform_fee_rate": ZYRELYX_PLATFORM_FEE_RATE,
            "zyrelyx_payout_hold_days": ZYRELYX_PAYOUT_HOLD_DAYS,
            "cycle_count": session.cycle_count,
            "seed": session.seed,
        },
        "kpis": {
            "gross_revenue": round(session.gross_revenue, 2),
            "zyrelyx_platform_fee": round(session.platform_fee_total, 2),
            "creator_net_payout": round(session.creator_net_payout, 2),
            "protected_hold_amount": round(session.protected_hold_amount, 2),
            "total_raw_visitors": session.total_visitors,
            "bot_clicks_filtered": session.bot_clicks_filtered,
            "bot_traffic_pct": bot_pct,
            "organic_visitors": organic_visitors,
            "total_conversions": session.total_conversions,
            "organic_conversion_rate_pct": organic_cvr_pct,
            "net_rpv": rpv,
        },
        "segments": (session.telemetry_snapshot or {}).get("segments", []),
        "products": [
            {
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "baseline_price": p.baseline_price,
                "current_price": p.current_price,
                "superlink_rank": p.superlink_rank,
                "visitors": p.visitors,
                "bot_clicks": p.bot_clicks,
                "organic_visitors": max(1, p.visitors - p.bot_clicks),
                "conversions": p.conversions,
                "organic_cvr_pct": round((p.conversions / max(1, p.visitors - p.bot_clicks)) * 100.0, 2),
                "gross_revenue": p.gross_revenue,
                "elasticity_prior": p.elasticity_prior,
                "is_simulated": p.is_simulated,
            }
            for p in products
        ],
        "bandit_arms": [
            {
                "arm_id": a.arm_id,
                "label": a.label,
                "action_type": a.action_type,
                "price_multiplier": a.price_multiplier,
                "alpha": a.alpha,
                "beta": a.beta,
                "posterior_mean": round(a.alpha / max(1.0, a.alpha + a.beta), 3),
                "pulls": a.pulls,
                "total_reward": a.total_reward,
            }
            for a in bandit_arms
        ],
        "proposals": [serialize_proposal(p) for p in proposals],
        "experiments": [serialize_experiment(e) for e in experiments],
        "recent_jobs": [serialize_job(j) for j in jobs],
    }
