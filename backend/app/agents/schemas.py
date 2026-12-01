"""Strict Pydantic schemas for structured LangGraph agent outputs using integer cents."""

from pydantic import BaseModel, Field


class AudienceDiagnosis(BaseModel):
    """Structured output produced by the Audience Agent."""

    target_sku: str
    target_product_name: str
    target_segment: str
    bot_clicks_excluded: int = Field(ge=0)
    organic_conversion_rate_pct: float = Field(ge=0.0)
    bottleneck_summary: str
    recommended_objective: str


class PricingProposalSchema(BaseModel):
    """Structured output produced by the Pricing & Merchandising Agent (integer cents)."""

    target_sku: str
    target_product_name: str
    target_segment: str
    action_type: str
    arm_id: str
    current_price_cents: int = Field(gt=0)
    proposed_price_cents: int = Field(gt=0)
    price_delta_pct: float
    projected_rpv_lift_pct: float
    projected_net_payout_delta_cents: int
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str


class VerificationResult(BaseModel):
    """Safety, Zyrelyx margin, and analytics-integrity audit from the Verifier Agent."""

    passed: bool
    checks: dict[str, bool]
    feedback: str
    policy_notes: str
    contribution_margin_bps: int = 0
