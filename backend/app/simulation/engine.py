"""Seeded simulator modeling Zyrelyx Superlink, Storefront, 90/10 payouts, and bot filtering."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any


ZYRELYX_PLATFORM_FEE_RATE = 0.10
ZYRELYX_CREATOR_PAYOUT_RATE = 0.90
ZYRELYX_PAYOUT_HOLD_DAYS = 7

SEGMENT_PROFILES: dict[str, dict[str, float]] = {
    "youtube_tech_learners": {
        "share": 0.38,
        "base_intent": 0.042,
        "price_sensitivity": 1.15,
        "bundle_affinity": 1.22,
    },
    "linkedin_indie_founders": {
        "share": 0.27,
        "base_intent": 0.056,
        "price_sensitivity": 0.82,
        "bundle_affinity": 1.15,
    },
    "x_ai_builders": {
        "share": 0.23,
        "base_intent": 0.048,
        "price_sensitivity": 0.95,
        "bundle_affinity": 1.10,
    },
    "instagram_casual_browsers": {
        "share": 0.12,
        "base_intent": 0.019,
        "price_sensitivity": 1.48,
        "bundle_affinity": 0.96,
    },
}

DEFAULT_PRODUCTS: list[dict[str, Any]] = [
    {
        "sku": "ZYR-COURSE-01",
        "name": "Agentic AI Systems Playbook (Video + Repo)",
        "category": "Digital Course",
        "baseline_price": 49.0,
        "superlink_rank": 1,
        "base_visitors": 1450,
        "bot_rate": 0.06,
        "base_cvr": 0.036,
        "elasticity_prior": -1.30,
        "optimal_multiplier": 0.90,
        "top_segment": "youtube_tech_learners",
    },
    {
        "sku": "ZYR-KIT-02",
        "name": "Production SaaS UI & Prompt Kit",
        "category": "Templates & Kits",
        "baseline_price": 29.0,
        "superlink_rank": 2,
        "base_visitors": 1120,
        "bot_rate": 0.18,  # Elevated synthetic click anomaly to test Zyrelyx analytics integrity
        "base_cvr": 0.041,
        "elasticity_prior": -1.45,
        "optimal_multiplier": 1.10,
        "top_segment": "x_ai_builders",
    },
    {
        "sku": "ZYR-AUDIT-03",
        "name": "1:1 Architecture Tear-Down & Audit",
        "category": "Advisory Session",
        "baseline_price": 120.0,
        "superlink_rank": 3,
        "base_visitors": 480,
        "bot_rate": 0.04,
        "base_cvr": 0.024,
        "elasticity_prior": -0.95,
        "optimal_multiplier": 1.15,
        "top_segment": "linkedin_indie_founders",
    },
    {
        "sku": "ZYR-CLUB-04",
        "name": "Creator Builders Inner Circle (Quarterly)",
        "category": "Membership Pass",
        "baseline_price": 39.0,
        "superlink_rank": 4,
        "base_visitors": 890,
        "bot_rate": 0.05,
        "base_cvr": 0.031,
        "elasticity_prior": -1.25,
        "optimal_multiplier": 0.92,
        "top_segment": "youtube_tech_learners",
    },
]


@dataclass
class SimulatedABResult:
    """Outcome of a simulated Control vs Treatment A/B storefront test."""

    visitors_per_arm: int
    control_conversions: int
    treatment_conversions: int
    control_gross_revenue: float
    treatment_gross_revenue: float
    zyrelyx_fee_amount: float
    creator_net_payout: float
    rpv_lift_pct: float
    p_value: float
    winner: str
    bandit_reward: float
    is_simulated: bool = True


def _normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def generate_initial_storefront(seed: int = 42) -> dict[str, Any]:
    """Generate deterministic initial Zyrelyx storefront & Superlink telemetry."""
    rng = random.Random(seed)
    products: list[dict[str, Any]] = []
    total_visitors = 0
    total_bots = 0
    total_conversions = 0
    total_gross = 0.0

    for item in DEFAULT_PRODUCTS:
        jitter = rng.uniform(0.94, 1.06)
        raw_visitors = int(round(item["base_visitors"] * jitter))
        bot_clicks = int(round(raw_visitors * item["bot_rate"] * rng.uniform(0.9, 1.15)))
        organic_visitors = max(1, raw_visitors - bot_clicks)
        cvr = item["base_cvr"] * rng.uniform(0.92, 1.08)
        conversions = max(1, int(round(organic_visitors * cvr)))
        gross = round(conversions * item["baseline_price"], 2)

        total_visitors += raw_visitors
        total_bots += bot_clicks
        total_conversions += conversions
        total_gross += gross

        products.append(
            {
                "sku": item["sku"],
                "name": item["name"],
                "category": item["category"],
                "baseline_price": item["baseline_price"],
                "current_price": item["baseline_price"],
                "superlink_rank": item["superlink_rank"],
                "visitors": raw_visitors,
                "bot_clicks": bot_clicks,
                "conversions": conversions,
                "gross_revenue": gross,
                "elasticity_prior": item["elasticity_prior"],
            }
        )

    platform_fee = round(total_gross * ZYRELYX_PLATFORM_FEE_RATE, 2)
    creator_net = round(total_gross - platform_fee, 2)
    protected_hold = round(creator_net * 0.35, 2)

    segment_breakdown = []
    organic_total = max(1, total_visitors - total_bots)
    for seg_name, profile in SEGMENT_PROFILES.items():
        seg_visitors = int(round(organic_total * profile["share"]))
        seg_conversions = max(1, int(round(seg_visitors * profile["base_intent"])))
        segment_breakdown.append(
            {
                "segment": seg_name,
                "organic_visitors": seg_visitors,
                "conversions": seg_conversions,
                "conversion_rate_pct": round((seg_conversions / max(1, seg_visitors)) * 100, 2),
                "price_sensitivity": profile["price_sensitivity"],
            }
        )

    return {
        "creator_handle": "@aria_builds",
        "superlink_url": "https://zyrelyx.com/aria_builds",
        "gross_revenue": round(total_gross, 2),
        "platform_fee_total": platform_fee,
        "creator_net_payout": creator_net,
        "protected_hold_amount": protected_hold,
        "total_visitors": total_visitors,
        "bot_clicks_filtered": total_bots,
        "total_conversions": total_conversions,
        "products": products,
        "telemetry_snapshot": {
            "is_simulated": True,
            "payout_hold_days": ZYRELYX_PAYOUT_HOLD_DAYS,
            "platform_fee_rate": ZYRELYX_PLATFORM_FEE_RATE,
            "segments": segment_breakdown,
        },
    }


def true_conversion_probability(
    baseline_price: float,
    offered_price: float,
    elasticity: float,
    action_type: str,
    segment: str,
    superlink_rank: int,
    base_cvr: float = 0.035,
) -> float:
    """Ground-truth demand curve used solely inside the simulator for A/B & benchmark runs."""
    seg = SEGMENT_PROFILES.get(segment, SEGMENT_PROFILES["youtube_tech_learners"])
    ratio = max(0.5, offered_price / max(1.0, baseline_price))
    effective_elasticity = elasticity * seg["price_sensitivity"]
    demand_factor = ratio ** effective_elasticity

    action_boost = {
        "price_optimization": 1.06,
        "bundle_offer": 1.14 * seg["bundle_affinity"] / 1.15,
        "superlink_reorder": 1.12 if superlink_rank > 1 else 1.04,
        "checkout_offer": 1.09,
    }.get(action_type, 1.0)

    cvr = base_cvr * demand_factor * action_boost
    return min(0.35, max(0.004, cvr))


def run_ab_experiment(
    *,
    baseline_price: float,
    current_price: float,
    proposed_price: float,
    elasticity: float,
    action_type: str,
    segment: str,
    superlink_rank: int,
    base_cvr: float,
    visitors_per_arm: int = 500,
    seed: int = 42,
) -> SimulatedABResult:
    """Run a reproducible Control vs Treatment A/B experiment on the simulated storefront."""
    rng = random.Random(seed)
    p_control = true_conversion_probability(
        baseline_price=baseline_price,
        offered_price=current_price,
        elasticity=elasticity,
        action_type="price_optimization",
        segment=segment,
        superlink_rank=superlink_rank,
        base_cvr=base_cvr,
    )
    p_treatment = true_conversion_probability(
        baseline_price=baseline_price,
        offered_price=proposed_price,
        elasticity=elasticity,
        action_type=action_type,
        segment=segment,
        superlink_rank=1 if action_type == "superlink_reorder" else superlink_rank,
        base_cvr=base_cvr,
    )

    control_conv = sum(1 for _ in range(visitors_per_arm) if rng.random() < p_control)
    treatment_conv = sum(1 for _ in range(visitors_per_arm) if rng.random() < p_treatment)

    control_gross = round(control_conv * current_price, 2)
    treatment_gross = round(treatment_conv * proposed_price, 2)

    zyrelyx_fee = round(treatment_gross * ZYRELYX_PLATFORM_FEE_RATE, 2)
    creator_net = round(treatment_gross - zyrelyx_fee, 2)

    control_rpv = control_gross / max(1, visitors_per_arm)
    treatment_rpv = treatment_gross / max(1, visitors_per_arm)
    rpv_lift_pct = (
        round(((treatment_rpv - control_rpv) / control_rpv) * 100.0, 2)
        if control_rpv > 0
        else 0.0
    )

    # Two-proportion z-test on RPV-proxy conversion significance
    p_pool = (control_conv + treatment_conv) / max(1, 2 * visitors_per_arm)
    se = math.sqrt(max(1e-9, p_pool * (1.0 - p_pool) * (2.0 / max(1, visitors_per_arm))))
    z_score = abs((treatment_conv - control_conv) / max(1, visitors_per_arm)) / se
    p_value = round(max(0.0001, min(1.0, 2.0 * (1.0 - _normal_cdf(z_score)))), 4)

    if treatment_gross > control_gross:
        winner = "treatment"
    elif treatment_gross < control_gross:
        winner = "control"
    else:
        winner = "tie"

    # Normalized bandit reward in [0, 1] centered at 0.5 for zero lift
    bandit_reward = round(min(1.0, max(0.0, 0.5 + (rpv_lift_pct / 40.0))), 4)

    return SimulatedABResult(
        visitors_per_arm=visitors_per_arm,
        control_conversions=control_conv,
        treatment_conversions=treatment_conv,
        control_gross_revenue=control_gross,
        treatment_gross_revenue=treatment_gross,
        zyrelyx_fee_amount=zyrelyx_fee,
        creator_net_payout=creator_net,
        rpv_lift_pct=rpv_lift_pct,
        p_value=p_value,
        winner=winner,
        bandit_reward=bandit_reward,
        is_simulated=True,
    )
