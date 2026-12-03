"""Seeded simulator modeling LearnLab Zyrelyx storefront with integer-cent accounting."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any

from app.policy.rules import compute_platform_fee_cents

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
        "sku": "LEARN-PY-01",
        "name": "Python Starter Kit",
        "category": "Digital Course",
        "baseline_price_cents": 2900,
        "cost_cents": 300,
        "min_price_cents": 1500,
        "max_price_cents": 10000,
        "superlink_rank": 1,
        "base_visitors": 1450,
        "bot_rate": 0.06,
        "base_cvr": 0.038,
        "refund_rate": 0.02,
        "elasticity_prior": -1.30,
        "optimal_multiplier": 0.925,
        "top_segment": "youtube_tech_learners",
    },
    {
        "sku": "LEARN-ML-02",
        "name": "ML Notebook Bundle",
        "category": "Code & Notebooks",
        "baseline_price_cents": 4900,
        "cost_cents": 500,
        "min_price_cents": 2500,
        "max_price_cents": 15000,
        "superlink_rank": 2,
        "base_visitors": 1120,
        "bot_rate": 0.18,  # Elevated synthetic click anomaly to test analytics integrity
        "base_cvr": 0.034,
        "refund_rate": 0.02,
        "elasticity_prior": -1.15,
        "optimal_multiplier": 1.075,
        "top_segment": "x_ai_builders",
    },
    {
        "sku": "LEARN-INT-03",
        "name": "Interview Guide",
        "category": "Study Guide",
        "baseline_price_cents": 3900,
        "cost_cents": 400,
        "min_price_cents": 2000,
        "max_price_cents": 12000,
        "superlink_rank": 3,
        "base_visitors": 890,
        "bot_rate": 0.05,
        "base_cvr": 0.029,
        "refund_rate": 0.02,
        "elasticity_prior": -0.95,
        "optimal_multiplier": 1.075,
        "top_segment": "linkedin_indie_founders",
    },
]


@dataclass
class SimulatedABResult:
    """Outcome of a simulated Control vs Treatment A/B storefront test in integer cents."""

    visitors_per_arm: int
    control_conversions: int
    treatment_conversions: int
    control_gross_cents: int
    treatment_gross_cents: int
    zyrelyx_fee_cents: int
    creator_net_payout_cents: int
    refund_cents: int
    variable_cost_cents: int
    net_contribution_cents: int
    rpv_lift_pct: float
    p_value: float
    winner: str
    bandit_reward: float
    is_simulated: bool = True


def _normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def generate_initial_storefront(seed: int = 42) -> dict[str, Any]:
    """Generate deterministic initial LearnLab storefront & Superlink telemetry in integer cents."""
    rng = random.Random(seed)
    products: list[dict[str, Any]] = []
    total_visitors = 0
    total_bots = 0
    total_conversions = 0
    total_gross_cents = 0

    for item in DEFAULT_PRODUCTS:
        jitter = rng.uniform(0.94, 1.06)
        raw_visitors = int(round(item["base_visitors"] * jitter))
        bot_clicks = int(round(raw_visitors * item["bot_rate"] * rng.uniform(0.9, 1.15)))
        organic_visitors = max(1, raw_visitors - bot_clicks)
        cvr = item["base_cvr"] * rng.uniform(0.92, 1.08)
        conversions = max(1, int(round(organic_visitors * cvr)))
        gross_cents = conversions * int(item["baseline_price_cents"])

        total_visitors += raw_visitors
        total_bots += bot_clicks
        total_conversions += conversions
        total_gross_cents += gross_cents

        products.append(
            {
                "sku": item["sku"],
                "name": item["name"],
                "category": item["category"],
                "baseline_price_cents": int(item["baseline_price_cents"]),
                "current_price_cents": int(item["baseline_price_cents"]),
                "cost_cents": int(item["cost_cents"]),
                "min_price_cents": int(item["min_price_cents"]),
                "max_price_cents": int(item["max_price_cents"]),
                "superlink_rank": int(item["superlink_rank"]),
                "visitors": raw_visitors,
                "bot_clicks": bot_clicks,
                "conversions": conversions,
                "gross_cents": gross_cents,
                "elasticity_prior": float(item["elasticity_prior"]),
            }
        )

    platform_fee_cents = compute_platform_fee_cents(total_gross_cents)
    creator_net_cents = total_gross_cents - platform_fee_cents
    protected_hold_cents = (creator_net_cents * 35) // 100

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

    # Separate deterministic sub-RNG so existing storefront draws stay unchanged
    sub_rng = random.Random(seed + 777)
    product_views = max(total_conversions + 1, int(round(organic_total * sub_rng.uniform(0.44, 0.54))))
    baseline_rounds: list[dict[str, Any]] = []
    for round_idx in range(1, 7):
        round_clean_visits = 0
        round_gross = 0
        round_cost = 0
        for item in DEFAULT_PRODUCTS:
            r_clean = 320
            p_conv = true_conversion_probability(
                baseline_price_cents=int(item["baseline_price_cents"]),
                offered_price_cents=int(item["baseline_price_cents"]),
                elasticity=float(item["elasticity_prior"]),
                action_type="NO_CHANGE",
                segment=item["top_segment"],
                superlink_rank=int(item["superlink_rank"]),
                base_cvr=float(item["base_cvr"]),
            )
            r_conv = sum(1 for _ in range(r_clean) if sub_rng.random() < p_conv)
            round_clean_visits += r_clean
            round_gross += r_conv * int(item["baseline_price_cents"])
            round_cost += r_conv * int(item["cost_cents"])
        r_fee = compute_platform_fee_cents(round_gross)
        r_refund = compute_platform_fee_cents(round_gross, fee_bps=200)
        r_net_profit = round_gross - r_fee - round_cost - r_refund
        baseline_rounds.append(
            {
                "round_label": f"B{round_idx}",
                "net_profit_cents": r_net_profit,
                "net_profit_per_visitor_cents": round(r_net_profit / max(1, round_clean_visits), 2),
                "source": "baseline",
            }
        )

    return {
        "creator_handle": "LearnLab",
        "superlink_url": "https://zyrelyx.com/learnlab",
        "gross_cents": total_gross_cents,
        "platform_fee_cents": platform_fee_cents,
        "creator_net_cents": creator_net_cents,
        "protected_hold_cents": protected_hold_cents,
        "total_visitors": total_visitors,
        "bot_clicks_filtered": total_bots,
        "total_conversions": total_conversions,
        "products": products,
        "telemetry_snapshot": {
            "is_simulated": True,
            "payout_hold_days": ZYRELYX_PAYOUT_HOLD_DAYS,
            "platform_fee_rate": ZYRELYX_PLATFORM_FEE_RATE,
            "product_views": product_views,
            "baseline_rounds": baseline_rounds,
            "segments": segment_breakdown,
        },
    }


def true_conversion_probability(
    *,
    baseline_price_cents: int,
    offered_price_cents: int,
    elasticity: float,
    action_type: str,
    segment: str,
    superlink_rank: int,
    base_cvr: float = 0.035,
) -> float:
    """Ground-truth demand curve used solely inside the simulator for A/B & benchmark runs."""
    seg = SEGMENT_PROFILES.get(segment, SEGMENT_PROFILES["youtube_tech_learners"])
    ratio = max(0.5, offered_price_cents / max(1, baseline_price_cents))
    # Marshallian increasing elasticity above baseline models buyer willingness-to-pay choking
    effective_elasticity = elasticity * seg["price_sensitivity"] * (1.0 + 1.15 * max(0.0, ratio - 1.0))
    demand_factor = ratio ** effective_elasticity

    action_boost = {
        "NO_CHANGE": 1.00,
        "PRICE_CHANGE": 1.00,
        "price_optimization": 1.00,
        "bundle_offer": 1.12 * seg["bundle_affinity"] / 1.15,
        "superlink_reorder": 1.10 if superlink_rank > 1 else 1.03,
        "checkout_offer": 1.07,
    }.get(action_type, 1.0)

    cvr = base_cvr * demand_factor * action_boost
    return min(0.35, max(0.004, cvr))


def run_ab_experiment(
    *,
    baseline_price_cents: int,
    current_price_cents: int,
    proposed_price_cents: int,
    cost_cents: int,
    elasticity: float,
    action_type: str,
    segment: str,
    superlink_rank: int,
    base_cvr: float,
    visitors_per_arm: int = 500,
    seed: int = 42,
) -> SimulatedABResult:
    """Run a reproducible Control vs Treatment A/B experiment using integer cents."""
    rng = random.Random(seed)
    p_control = true_conversion_probability(
        baseline_price_cents=baseline_price_cents,
        offered_price_cents=current_price_cents,
        elasticity=elasticity,
        action_type="NO_CHANGE",
        segment=segment,
        superlink_rank=superlink_rank,
        base_cvr=base_cvr,
    )
    p_treatment = true_conversion_probability(
        baseline_price_cents=baseline_price_cents,
        offered_price_cents=proposed_price_cents,
        elasticity=elasticity,
        action_type=action_type,
        segment=segment,
        superlink_rank=superlink_rank,
        base_cvr=base_cvr,
    )

    control_conv = sum(1 for _ in range(visitors_per_arm) if rng.random() < p_control)
    treatment_conv = sum(1 for _ in range(visitors_per_arm) if rng.random() < p_treatment)

    control_gross_cents = control_conv * current_price_cents
    treatment_gross_cents = treatment_conv * proposed_price_cents

    zyrelyx_fee_cents = compute_platform_fee_cents(treatment_gross_cents)
    creator_net_payout_cents = treatment_gross_cents - zyrelyx_fee_cents
    refund_cents = compute_platform_fee_cents(treatment_gross_cents, fee_bps=200)
    variable_cost_cents = treatment_conv * cost_cents
    net_contribution_cents = (
        treatment_gross_cents - refund_cents - variable_cost_cents - zyrelyx_fee_cents
    )

    control_fee_cents = compute_platform_fee_cents(control_gross_cents)
    control_refund_cents = compute_platform_fee_cents(control_gross_cents, fee_bps=200)
    control_net_contrib_cents = (
        control_gross_cents
        - control_refund_cents
        - (control_conv * cost_cents)
        - control_fee_cents
    )

    # Per-visitor net contribution mean & sample variance for Welch's t-test
    n = max(1, visitors_per_arm)
    unit_net_c = (
        current_price_cents
        - compute_platform_fee_cents(current_price_cents)
        - compute_platform_fee_cents(current_price_cents, fee_bps=200)
        - cost_cents
    )
    unit_net_t = (
        proposed_price_cents
        - compute_platform_fee_cents(proposed_price_cents)
        - compute_platform_fee_cents(proposed_price_cents, fee_bps=200)
        - cost_cents
    )
    p_hat_c = control_conv / n
    p_hat_t = treatment_conv / n
    mu_c = control_net_contrib_cents / n
    mu_t = net_contribution_cents / n
    var_c = (n / max(1, n - 1)) * p_hat_c * max(0.0, 1.0 - p_hat_c) * (unit_net_c ** 2)
    var_t = (n / max(1, n - 1)) * p_hat_t * max(0.0, 1.0 - p_hat_t) * (unit_net_t ** 2)

    rpv_lift_pct = (
        round(((mu_t - mu_c) / mu_c) * 100.0, 2)
        if mu_c > 0
        else 0.0
    )

    se = math.sqrt(max(1e-9, (var_c + var_t) / n))
    t_score = abs(mu_t - mu_c) / se
    p_value = round(max(0.0001, min(1.0, 2.0 * (1.0 - _normal_cdf(t_score)))), 4)

    if p_value < 0.05:
        if net_contribution_cents > control_net_contrib_cents:
            winner = "treatment"
        elif net_contribution_cents < control_net_contrib_cents:
            winner = "control"
        else:
            winner = "inconclusive"
    else:
        winner = "inconclusive"

    bandit_reward = round(min(1.0, max(0.0, 0.5 + (rpv_lift_pct / 40.0))), 4)

    return SimulatedABResult(
        visitors_per_arm=visitors_per_arm,
        control_conversions=control_conv,
        treatment_conversions=treatment_conv,
        control_gross_cents=control_gross_cents,
        treatment_gross_cents=treatment_gross_cents,
        zyrelyx_fee_cents=zyrelyx_fee_cents,
        creator_net_payout_cents=creator_net_payout_cents,
        refund_cents=refund_cents,
        variable_cost_cents=variable_cost_cents,
        net_contribution_cents=net_contribution_cents,
        rpv_lift_pct=rpv_lift_pct,
        p_value=p_value,
        winner=winner,
        bandit_reward=bandit_reward,
        is_simulated=True,
    )
