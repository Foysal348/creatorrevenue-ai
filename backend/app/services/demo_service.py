"""Isolated per-session Demo Mode provisioning, versioning snapshots, and state serialization."""

from __future__ import annotations

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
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
from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
from app.simulation.engine import (
    ZYRELYX_PAYOUT_HOLD_DAYS,
    ZYRELYX_PLATFORM_FEE_RATE,
    generate_initial_storefront,
)


def make_scoped_arm_id(sku: str, base_arm_id: str) -> str:
    """Return SKU-scoped bandit arm identifier persisted per session."""
    return f"{sku}::{base_arm_id}"


def parse_scoped_arm_id(raw_arm_id: str) -> tuple[str | None, str]:
    """Split a persisted arm_id into (sku, base_arm_id)."""
    if "::" in raw_arm_id:
        sku, base_id = raw_arm_id.split("::", 1)
        return sku, base_id
    return None, raw_arm_id


def ensure_per_sku_bandit_arms(
    db: Session,
    session_id: str,
    products: list[StorefrontProduct],
) -> list[BanditArmState]:
    """Ensure 5 bandit arms exist per SKU, migrating any legacy session-wide rows cleanly."""
    rows = (
        db.query(BanditArmState)
        .filter(BanditArmState.session_id == session_id)
        .order_by(BanditArmState.arm_id.asc())
        .all()
    )
    by_id = {row.arm_id: row for row in rows}
    legacy_rows = [row for row in rows if "::" not in row.arm_id]
    legacy_by_base = {row.arm_id: row for row in legacy_rows}

    mutated = False
    for product in products:
        for arm in DEFAULT_BANDIT_ARMS:
            scoped_id = make_scoped_arm_id(product.sku, arm["arm_id"])
            if scoped_id in by_id:
                continue
            legacy = legacy_by_base.get(arm["arm_id"])
            a_mat, b_vec = initial_linucb_matrices()
            created = BanditArmState(
                session_id=session_id,
                arm_id=scoped_id,
                label=arm["label"],
                action_type=arm["action_type"],
                price_multiplier=arm["price_multiplier"],
                alpha=legacy.alpha if legacy is not None else 2.0,
                beta=legacy.beta if legacy is not None else 2.0,
                pulls=legacy.pulls if legacy is not None else 0,
                total_reward=legacy.total_reward if legacy is not None else 0.0,
                linucb_a=legacy.linucb_a if legacy is not None else a_mat,
                linucb_b=legacy.linucb_b if legacy is not None else b_vec,
            )
            db.add(created)
            mutated = True

    if legacy_rows:
        for row in legacy_rows:
            db.delete(row)
        mutated = True

    if mutated:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        rows = (
            db.query(BanditArmState)
            .filter(BanditArmState.session_id == session_id)
            .order_by(BanditArmState.arm_id.asc())
            .all()
        )

    return [row for row in rows if "::" in row.arm_id] or rows


def sanitize_session_id(raw: str | None) -> str:
    if not raw:
        return f"demo_{uuid.uuid4().hex[:10]}"
    cleaned = "".join(ch for ch in raw.strip() if ch.isalnum() or ch in ("-", "_"))
    return cleaned[:60] or f"demo_{uuid.uuid4().hex[:10]}"


def snapshot_products(products: list[StorefrontProduct] | list[dict]) -> list[dict]:
    """Produce canonical JSON-serializable product snapshot for storefront_versions."""
    rows = []
    for p in products:
        if isinstance(p, dict):
            rows.append(
                {
                    "sku": p["sku"],
                    "name": p["name"],
                    "baseline_price_cents": int(p["baseline_price_cents"]),
                    "current_price_cents": int(p["current_price_cents"]),
                    "cost_cents": int(p["cost_cents"]),
                    "superlink_rank": int(p["superlink_rank"]),
                }
            )
        else:
            rows.append(
                {
                    "sku": p.sku,
                    "name": p.name,
                    "baseline_price_cents": p.baseline_price_cents,
                    "current_price_cents": p.current_price_cents,
                    "cost_cents": p.cost_cents,
                    "superlink_rank": p.superlink_rank,
                }
            )
    return sorted(rows, key=lambda item: (item["superlink_rank"], item["sku"]))


def ensure_demo_session(db: Session, session_id: str, seed: int = 42) -> DemoSession:
    """Return an existing isolated demo session or provision a fresh LearnLab storefront."""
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
        current_version=1,
        cycle_count=0,
        gross_cents=sim["gross_cents"],
        platform_fee_cents=sim["platform_fee_cents"],
        creator_net_cents=sim["creator_net_cents"],
        protected_hold_cents=sim["protected_hold_cents"],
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
                baseline_price_cents=prod["baseline_price_cents"],
                current_price_cents=prod["current_price_cents"],
                cost_cents=prod["cost_cents"],
                min_price_cents=prod["min_price_cents"],
                max_price_cents=prod["max_price_cents"],
                superlink_rank=prod["superlink_rank"],
                visitors=prod["visitors"],
                bot_clicks=prod["bot_clicks"],
                conversions=prod["conversions"],
                gross_cents=prod["gross_cents"],
                elasticity_prior=prod["elasticity_prior"],
                is_simulated=True,
            )
        )

    for p in sim["products"]:
        for arm in DEFAULT_BANDIT_ARMS:
            a_mat, b_vec = initial_linucb_matrices()
            db.add(
                BanditArmState(
                    session_id=sid,
                    arm_id=make_scoped_arm_id(p["sku"], arm["arm_id"]),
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

    db.add(
        StorefrontVersion(
            session_id=sid,
            version=1,
            snapshot_json=snapshot_products(sim["products"]),
            reason="initial_seed",
        )
    )
    db.add(
        AuditEvent(
            session_id=sid,
            job_id=None,
            event_type="SEED_INITIALIZED",
            payload_json={"version": 1, "creator": sim["creator_handle"], "seed": seed},
        )
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(DemoSession, sid)
        if existing is not None:
            return existing
        raise
    db.refresh(session)
    return session


def reset_demo_session(db: Session, session_id: str, seed: int = 42) -> DemoSession:
    """Reset only the specified demo session without affecting other judges/users."""
    sid = sanitize_session_id(session_id)
    query = db.query(DemoSession).filter(DemoSession.session_id == sid)
    if db.bind is not None and db.bind.dialect.name != "sqlite":
        query = query.with_for_update()
    existing = query.first()
    if existing is not None:
        db.delete(existing)
        db.commit()
    return ensure_demo_session(db, sid, seed=seed)


def serialize_proposal(proposal: Proposal) -> dict:
    return {
        "proposal_id": proposal.proposal_id,
        "job_id": proposal.job_id,
        "session_id": proposal.session_id,
        "expected_version": proposal.expected_version,
        "target_sku": proposal.target_sku,
        "target_product_name": proposal.target_product_name,
        "target_segment": proposal.target_segment,
        "action_type": proposal.action_type,
        "arm_id": proposal.arm_id,
        "current_price_cents": proposal.current_price_cents,
        "proposed_price_cents": proposal.proposed_price_cents,
        "price_delta_pct": proposal.price_delta_pct,
        "projected_rpv_lift_pct": proposal.projected_rpv_lift_pct,
        "projected_net_payout_delta_cents": proposal.projected_net_payout_delta_cents,
        "confidence": proposal.confidence,
        "rationale": proposal.rationale,
        "guardrail_checks": proposal.guardrail_checks,
        "revision_count": proposal.revision_count,
        "status": proposal.status,
        "is_simulated": proposal.is_simulated,
        "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
        "decided_at": proposal.decided_at.isoformat() if proposal.decided_at else None,
    }


def serialize_action(action: StorefrontAction) -> dict:
    return {
        "action_id": action.action_id,
        "session_id": action.session_id,
        "proposal_id": action.proposal_id,
        "idempotency_key": action.idempotency_key,
        "action_type": action.action_type,
        "before_version": action.before_version,
        "after_version": action.after_version,
        "receipt_json": action.receipt_json,
        "status": action.status,
        "created_at": action.created_at.isoformat() if action.created_at else None,
    }


def serialize_version(ver: StorefrontVersion) -> dict:
    return {
        "id": ver.id,
        "session_id": ver.session_id,
        "version": ver.version,
        "snapshot_json": ver.snapshot_json,
        "reason": ver.reason,
        "created_at": ver.created_at.isoformat() if ver.created_at else None,
    }


def serialize_audit_event(ev: AuditEvent) -> dict:
    return {
        "id": ev.id,
        "session_id": ev.session_id,
        "job_id": ev.job_id,
        "event_type": ev.event_type,
        "payload_json": ev.payload_json,
        "created_at": ev.created_at.isoformat() if ev.created_at else None,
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
        "control_gross_cents": exp.control_gross_cents,
        "treatment_gross_cents": exp.treatment_gross_cents,
        "zyrelyx_fee_cents": exp.zyrelyx_fee_cents,
        "creator_net_payout_cents": exp.creator_net_payout_cents,
        "refund_cents": exp.refund_cents,
        "variable_cost_cents": exp.variable_cost_cents,
        "net_contribution_cents": exp.net_contribution_cents,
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
    """Serialize complete storefront, versions, actions, audit_events, proposals, and experiments."""
    products = (
        db.query(StorefrontProduct)
        .filter(StorefrontProduct.session_id == session.session_id)
        .order_by(StorefrontProduct.superlink_rank.asc())
        .all()
    )
    versions = (
        db.query(StorefrontVersion)
        .filter(StorefrontVersion.session_id == session.session_id)
        .order_by(StorefrontVersion.version.desc())
        .limit(20)
        .all()
    )
    actions = (
        db.query(StorefrontAction)
        .filter(StorefrontAction.session_id == session.session_id)
        .order_by(StorefrontAction.created_at.desc())
        .limit(20)
        .all()
    )
    audit_events = (
        db.query(AuditEvent)
        .filter(AuditEvent.session_id == session.session_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(30)
        .all()
    )
    bandit_arms = ensure_per_sku_bandit_arms(db, session.session_id, products)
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
        .options(selectinload(OptimizationJob.traces), selectinload(OptimizationJob.proposal))
        .filter(OptimizationJob.session_id == session.session_id)
        .order_by(OptimizationJob.created_at.desc())
        .limit(10)
        .all()
    )

    organic_visitors = max(1, session.total_visitors - session.bot_clicks_filtered)
    organic_cvr_pct = round((session.total_conversions / organic_visitors) * 100.0, 2)
    net_rpv_cents = int(round(session.creator_net_cents / organic_visitors))
    bot_pct = round((session.bot_clicks_filtered / max(1, session.total_visitors)) * 100.0, 2)
    telemetry = session.telemetry_snapshot or {}
    base_product_views = int(
        telemetry.get("product_views") or max(session.total_conversions + 1, int(round(organic_visitors * 0.48)))
    )
    funnel = [
        {"stage": "Raw Visits", "short_stage": "Raw", "count": session.total_visitors},
        {"stage": "Bot-Filtered", "short_stage": "Clean", "count": organic_visitors},
        {
            "stage": "Product Views",
            "short_stage": "Views",
            "count": max(session.total_conversions + 1, min(organic_visitors, base_product_views)),
        },
        {"stage": "Purchases", "short_stage": "Bought", "count": session.total_conversions},
    ]
    profit_per_round = list(telemetry.get("baseline_rounds") or [])
    for idx, exp in enumerate(reversed(experiments), start=1):
        profit_per_round.append(
            {
                "round_label": f"C{idx}",
                "net_profit_cents": exp.net_contribution_cents,
                "net_profit_per_visitor_cents": round(
                    exp.net_contribution_cents / max(1, exp.visitors_per_arm), 2
                ),
                "source": "experiment",
            }
        )

    return {
        "session_id": session.session_id,
        "current_version": session.current_version,
        "is_simulated": True,
        "simulation_notice": (
            "SIMULATION — All LearnLab storefront traffic, conversions, "
            "90/10 Zyrelyx payout calculations, and A/B test outcomes shown in Demo Mode are generated "
            "by a reproducible simulator."
        ),
        "creator_profile": {
            "handle": session.creator_handle,
            "superlink_url": session.superlink_url,
            "zyrelyx_platform_fee_rate": ZYRELYX_PLATFORM_FEE_RATE,
            "zyrelyx_payout_hold_days": ZYRELYX_PAYOUT_HOLD_DAYS,
            "current_version": session.current_version,
            "cycle_count": session.cycle_count,
            "seed": session.seed,
        },
        "kpis": {
            "gross_cents": session.gross_cents,
            "zyrelyx_platform_fee_cents": session.platform_fee_cents,
            "creator_net_payout_cents": session.creator_net_cents,
            "protected_hold_cents": session.protected_hold_cents,
            "total_raw_visitors": session.total_visitors,
            "bot_clicks_filtered": session.bot_clicks_filtered,
            "bot_traffic_pct": bot_pct,
            "organic_visitors": organic_visitors,
            "total_conversions": session.total_conversions,
            "organic_conversion_rate_pct": organic_cvr_pct,
            "net_rpv_cents": net_rpv_cents,
        },
        "segments": telemetry.get("segments", []),
        "funnel": funnel,
        "profit_per_round": profit_per_round,
        "products": [
            {
                "id": p.id,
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
                "organic_visitors": max(1, p.visitors - p.bot_clicks),
                "conversions": p.conversions,
                "organic_cvr_pct": round((p.conversions / max(1, p.visitors - p.bot_clicks)) * 100.0, 2),
                "gross_cents": p.gross_cents,
                "elasticity_prior": p.elasticity_prior,
                "is_simulated": p.is_simulated,
            }
            for p in products
        ],
        "storefront_versions": [serialize_version(v) for v in versions],
        "actions": [serialize_action(a) for a in actions],
        "audit_events": [serialize_audit_event(ev) for ev in audit_events],
        "bandit_arms": [
            {
                "arm_id": a.arm_id,
                "sku": parse_scoped_arm_id(a.arm_id)[0],
                "base_arm_id": parse_scoped_arm_id(a.arm_id)[1],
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
