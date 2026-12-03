"""SQLAlchemy ORM models using integer cents, storefront_versions, actions, and audit_events."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class DemoSession(Base):
    """Isolated public demo session (tenant) for a creator or hackathon judge."""

    __tablename__ = "demo_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    creator_handle: Mapped[str] = mapped_column(String(64), default="LearnLab")
    superlink_url: Mapped[str] = mapped_column(String(255), default="https://zyrelyx.com/learnlab")
    seed: Mapped[int] = mapped_column(Integer, default=42)
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    cycle_count: Mapped[int] = mapped_column(Integer, default=0)
    gross_cents: Mapped[int] = mapped_column(Integer, default=0)
    platform_fee_cents: Mapped[int] = mapped_column(Integer, default=0)
    creator_net_cents: Mapped[int] = mapped_column(Integer, default=0)
    protected_hold_cents: Mapped[int] = mapped_column(Integer, default=0)
    total_visitors: Mapped[int] = mapped_column(Integer, default=0)
    bot_clicks_filtered: Mapped[int] = mapped_column(Integer, default=0)
    total_conversions: Mapped[int] = mapped_column(Integer, default=0)
    telemetry_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    products: Mapped[list["StorefrontProduct"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    versions: Mapped[list["StorefrontVersion"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="StorefrontVersion.version.desc()",
    )
    actions: Mapped[list["StorefrontAction"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="StorefrontAction.created_at.desc()",
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AuditEvent.created_at.desc()",
    )
    jobs: Mapped[list["OptimizationJob"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    proposals: Mapped[list["Proposal"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    experiments: Mapped[list["ExperimentRun"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    bandit_arms: Mapped[list["BanditArmState"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class StorefrontProduct(Base):
    """Digital storefront product with integer-cent prices, costs, and bounds."""

    __tablename__ = "storefront_products"
    __table_args__ = (
        UniqueConstraint("session_id", "sku", name="uq_product_session_sku"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("prod"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    sku: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(64))
    baseline_price_cents: Mapped[int] = mapped_column(Integer)
    current_price_cents: Mapped[int] = mapped_column(Integer)
    cost_cents: Mapped[int] = mapped_column(Integer, default=300)
    min_price_cents: Mapped[int] = mapped_column(Integer, default=500)
    max_price_cents: Mapped[int] = mapped_column(Integer, default=50000)
    superlink_rank: Mapped[int] = mapped_column(Integer, default=1)
    visitors: Mapped[int] = mapped_column(Integer, default=0)
    bot_clicks: Mapped[int] = mapped_column(Integer, default=0)
    conversions: Mapped[int] = mapped_column(Integer, default=0)
    gross_cents: Mapped[int] = mapped_column(Integer, default=0)
    elasticity_prior: Mapped[float] = mapped_column(Float, default=-1.20)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)

    session: Mapped["DemoSession"] = relationship(back_populates="products")


class StorefrontVersion(Base):
    """Immutable snapshot of sandbox storefront state at each applied change or rollback."""

    __tablename__ = "storefront_versions"
    __table_args__ = (
        UniqueConstraint("session_id", "version", name="uq_storefront_version_session_ver"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("ver"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    snapshot_json: Mapped[list] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(String(120), default="initial_seed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["DemoSession"] = relationship(back_populates="versions")


class OptimizationJob(Base):
    """Persistent async optimization job avoiding Vercel 120s gateway timeouts."""

    __tablename__ = "optimization_jobs"

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("job"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    current_step: Mapped[str] = mapped_column(String(64), default="queued")
    focus_product_sku: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    llm_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    result_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    session: Mapped["DemoSession"] = relationship(back_populates="jobs")
    traces: Mapped[list["AgentTrace"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="AgentTrace.sequence"
    )
    proposal: Mapped["Proposal | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", uselist=False
    )


class AgentTrace(Base):
    """Auditable step-by-step trace emitted by LangGraph agents."""

    __tablename__ = "agent_traces"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("trace"))
    job_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("optimization_jobs.job_id", ondelete="CASCADE"), index=True
    )
    sequence: Mapped[int] = mapped_column(Integer)
    agent_name: Mapped[str] = mapped_column(String(48))
    status: Mapped[str] = mapped_column(String(32))
    summary: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["OptimizationJob"] = relationship(back_populates="traces")


class Proposal(Base):
    """Verified monetization action awaiting or resolved by creator approval."""

    __tablename__ = "proposals"

    proposal_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("prop"))
    job_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("optimization_jobs.job_id", ondelete="CASCADE"), unique=True
    )
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    expected_version: Mapped[int] = mapped_column(Integer, default=1)
    target_sku: Mapped[str] = mapped_column(String(32))
    target_product_name: Mapped[str] = mapped_column(String(120))
    target_segment: Mapped[str] = mapped_column(String(64))
    action_type: Mapped[str] = mapped_column(String(48))
    arm_id: Mapped[str] = mapped_column(String(64))
    current_price_cents: Mapped[int] = mapped_column(Integer)
    proposed_price_cents: Mapped[int] = mapped_column(Integer)
    price_delta_pct: Mapped[float] = mapped_column(Float)
    projected_rpv_lift_pct: Mapped[float] = mapped_column(Float)
    projected_net_payout_delta_cents: Mapped[int] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float)
    rationale: Mapped[str] = mapped_column(Text)
    guardrail_checks: Mapped[dict] = mapped_column(JSON, default=dict)
    revision_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="awaiting_approval", index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped["OptimizationJob"] = relationship(back_populates="proposal")
    session: Mapped["DemoSession"] = relationship(back_populates="proposals")
    experiment: Mapped["ExperimentRun | None"] = relationship(
        back_populates="proposal", cascade="all, delete-orphan", uselist=False
    )
    actions: Mapped[list["StorefrontAction"]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan"
    )


class StorefrontAction(Base):
    """Idempotent applied storefront mutation or rollback receipt."""

    __tablename__ = "actions"
    __table_args__ = (
        UniqueConstraint("session_id", "idempotency_key", name="uq_action_session_idem"),
    )

    action_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("act"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    proposal_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("proposals.proposal_id", ondelete="CASCADE"), nullable=True, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(96))
    action_type: Mapped[str] = mapped_column(String(32), default="apply")
    before_version: Mapped[int] = mapped_column(Integer)
    after_version: Mapped[int] = mapped_column(Integer)
    receipt_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="applied")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["DemoSession"] = relationship(back_populates="actions")
    proposal: Mapped["Proposal | None"] = relationship(back_populates="actions")


class AuditEvent(Base):
    """Chronological immutable-style audit log for applies, conflicts, and rollbacks."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("aud"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["DemoSession"] = relationship(back_populates="audit_events")


class ExperimentRun(Base):
    """Controlled simulated A/B test outcome with integer-cent accounting."""

    __tablename__ = "experiment_runs"

    experiment_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("exp"))
    proposal_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("proposals.proposal_id", ondelete="CASCADE"), unique=True
    )
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    arm_id: Mapped[str] = mapped_column(String(64))
    visitors_per_arm: Mapped[int] = mapped_column(Integer, default=500)
    control_conversions: Mapped[int] = mapped_column(Integer)
    treatment_conversions: Mapped[int] = mapped_column(Integer)
    control_gross_cents: Mapped[int] = mapped_column(Integer)
    treatment_gross_cents: Mapped[int] = mapped_column(Integer)
    zyrelyx_fee_cents: Mapped[int] = mapped_column(Integer)
    creator_net_payout_cents: Mapped[int] = mapped_column(Integer)
    refund_cents: Mapped[int] = mapped_column(Integer, default=0)
    variable_cost_cents: Mapped[int] = mapped_column(Integer, default=0)
    net_contribution_cents: Mapped[int] = mapped_column(Integer, default=0)
    rpv_lift_pct: Mapped[float] = mapped_column(Float)
    p_value: Mapped[float] = mapped_column(Float)
    winner: Mapped[str] = mapped_column(String(32))
    bandit_reward: Mapped[float] = mapped_column(Float)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    proposal: Mapped["Proposal"] = relationship(back_populates="experiment")
    session: Mapped["DemoSession"] = relationship(back_populates="experiments")


class BanditArmState(Base):
    """Persistent Contextual Bandit + Thompson Sampling posterior parameters per session."""

    __tablename__ = "bandit_arm_states"
    __table_args__ = (
        UniqueConstraint("session_id", "arm_id", name="uq_bandit_session_arm"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("arm"))
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("demo_sessions.session_id", ondelete="CASCADE"), index=True
    )
    arm_id: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(120))
    action_type: Mapped[str] = mapped_column(String(48))
    price_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    alpha: Mapped[float] = mapped_column(Float, default=2.0)
    beta: Mapped[float] = mapped_column(Float, default=2.0)
    pulls: Mapped[int] = mapped_column(Integer, default=0)
    total_reward: Mapped[float] = mapped_column(Float, default=0.0)
    linucb_a: Mapped[list] = mapped_column(JSON, default=list)
    linucb_b: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    session: Mapped["DemoSession"] = relationship(back_populates="bandit_arms")


class RateLimitBucket(Base):
    """Cross-worker SQL rate-limit counter bucket keyed by (prefix, client IP)."""

    __tablename__ = "rate_limit_buckets"

    bucket_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    window_epoch: Mapped[int] = mapped_column(Integer, index=True, default=0)
    count: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SharedCacheEntry(Base):
    """Cross-worker SQL TTL cache backing shared_cache in multi-replica deployments."""

    __tablename__ = "shared_cache_entries"

    cache_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[float] = mapped_column(Float, index=True, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
