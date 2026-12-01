"""Scikit-learn elasticity estimator, LinUCB + Thompson Sampling bandit, and reproducible benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any

import numpy as np
from sklearn.linear_model import Ridge

from app.simulation.engine import (
    DEFAULT_PRODUCTS,
    SEGMENT_PROFILES,
    ZYRELYX_CREATOR_PAYOUT_RATE,
    true_conversion_probability,
)

CONTEXT_DIM = 4  # [normalized_price, bot_ratio, organic_cvr, segment_sensitivity]

DEFAULT_BANDIT_ARMS: list[dict[str, Any]] = [
    {
        "arm_id": "price_minus_12",
        "label": "Elasticity Discount (-12%)",
        "action_type": "price_optimization",
        "price_multiplier": 0.88,
    },
    {
        "arm_id": "price_plus_10",
        "label": "Value Anchor Uplift (+10%)",
        "action_type": "price_optimization",
        "price_multiplier": 1.10,
    },
    {
        "arm_id": "bundle_value_pack",
        "label": "Creator Bundle Offer (+15% AOV)",
        "action_type": "bundle_offer",
        "price_multiplier": 1.15,
    },
    {
        "arm_id": "superlink_spotlight",
        "label": "Superlink Top-Slot Reorder (+0%)",
        "action_type": "superlink_reorder",
        "price_multiplier": 1.00,
    },
    {
        "arm_id": "checkout_order_bump",
        "label": "Checkout Express Bump (+8%)",
        "action_type": "checkout_offer",
        "price_multiplier": 1.08,
    },
]


@dataclass
class ArmRecommendation:
    """Scored recommendation from the Contextual Bandit + Elasticity engine."""

    arm_id: str
    label: str
    action_type: str
    price_multiplier: float
    proposed_price: float
    estimated_elasticity: float
    expected_rpv_lift_pct: float
    ucb_score: float
    thompson_sample: float
    confidence: float


def initial_linucb_matrices() -> tuple[list[list[float]], list[float]]:
    """Return identity A (d x d) and zero b (d) serialized as JSON-safe lists."""
    return np.eye(CONTEXT_DIM).tolist(), np.zeros(CONTEXT_DIM).tolist()


def estimate_price_elasticity(
    baseline_price: float,
    prior_elasticity: float,
    seed: int = 42,
) -> float:
    """Fit a Scikit-learn Ridge log-log elasticity model over historical price points."""
    rng = np.random.default_rng(seed)
    multipliers = np.array([0.80, 0.88, 0.94, 1.00, 1.06, 1.12, 1.20])
    prices = baseline_price * multipliers
    noise = rng.normal(0.0, 0.025, size=len(multipliers))
    # Synthetic historical demand observations centered on product prior
    log_cvr = np.log(0.035) + prior_elasticity * np.log(multipliers) + noise
    X = np.log(prices / baseline_price).reshape(-1, 1)

    model = Ridge(alpha=0.25)
    model.fit(X, log_cvr)
    estimated = float(model.coef_[0])
    return round(min(-0.4, max(-2.5, estimated)), 3)


def build_context_vector(
    *,
    current_price: float,
    baseline_price: float,
    bot_ratio: float,
    organic_cvr: float,
    segment_sensitivity: float,
) -> np.ndarray:
    """Construct normalized 4D feature vector for LinUCB."""
    return np.array(
        [
            min(1.5, max(0.5, current_price / max(1.0, baseline_price))),
            min(1.0, max(0.0, bot_ratio)),
            min(0.25, max(0.0, organic_cvr)) * 4.0,
            min(2.0, max(0.5, segment_sensitivity)) / 2.0,
        ],
        dtype=float,
    )


def score_and_select_arm(
    *,
    arm_rows: list[dict[str, Any]],
    current_price: float,
    baseline_price: float,
    bot_ratio: float,
    organic_cvr: float,
    segment: str,
    prior_elasticity: float,
    excluded_arms: set[str] | None = None,
    seed: int = 42,
    alpha_ucb: float = 0.45,
) -> ArmRecommendation:
    """Combine Scikit-learn elasticity + LinUCB + Thompson Sampling to select best arm."""
    seg_info = SEGMENT_PROFILES.get(segment, SEGMENT_PROFILES["youtube_tech_learners"])
    estimated_elasticity = estimate_price_elasticity(baseline_price, prior_elasticity, seed=seed)
    x = build_context_vector(
        current_price=current_price,
        baseline_price=baseline_price,
        bot_ratio=bot_ratio,
        organic_cvr=organic_cvr,
        segment_sensitivity=seg_info["price_sensitivity"],
    )

    rng = random.Random(seed + sum(int(a.get("pulls", 0)) for a in arm_rows))
    excluded = excluded_arms or set()
    candidates = [a for a in arm_rows if a["arm_id"] not in excluded] or arm_rows

    best_rec: ArmRecommendation | None = None
    best_combined_score = -1e9

    for arm in candidates:
        a_mat = np.array(arm.get("linucb_a") or np.eye(CONTEXT_DIM), dtype=float)
        b_vec = np.array(arm.get("linucb_b") or np.zeros(CONTEXT_DIM), dtype=float)
        a_inv = np.linalg.inv(a_mat)
        theta = a_inv @ b_vec
        ucb = float(theta @ x + alpha_ucb * math.sqrt(max(1e-6, float(x @ a_inv @ x))))

        ts_sample = rng.betavariate(max(1.0, float(arm["alpha"])), max(1.0, float(arm["beta"])))

        mult = float(arm["price_multiplier"])
        proposed_price = round(baseline_price * mult, 2)
        # Predict RPV lift from fitted elasticity + segment/action priors
        expected_cvr_ratio = mult ** (estimated_elasticity * seg_info["price_sensitivity"])
        action_boost = {
            "price_optimization": 1.04,
            "bundle_offer": 1.12,
            "superlink_reorder": 1.10,
            "checkout_offer": 1.07,
        }.get(arm["action_type"], 1.0)
        predicted_rpv_ratio = mult * expected_cvr_ratio * action_boost
        expected_lift_pct = round((predicted_rpv_ratio - 1.0) * 100.0, 2)

        combined_score = (0.45 * ucb) + (0.35 * ts_sample) + (0.20 * max(-0.2, min(0.4, expected_lift_pct / 50.0)))
        if combined_score > best_combined_score:
            best_combined_score = combined_score
            confidence = round(min(0.95, max(0.58, 0.62 + 0.25 * ts_sample + min(0.1, arm["pulls"] * 0.02))), 2)
            best_rec = ArmRecommendation(
                arm_id=arm["arm_id"],
                label=arm["label"],
                action_type=arm["action_type"],
                price_multiplier=mult,
                proposed_price=proposed_price,
                estimated_elasticity=estimated_elasticity,
                expected_rpv_lift_pct=expected_lift_pct,
                ucb_score=round(ucb, 4),
                thompson_sample=round(ts_sample, 4),
                confidence=confidence,
            )

    assert best_rec is not None
    return best_rec


def update_arm_posterior(
    *,
    arm_state: dict[str, Any],
    context_vec: np.ndarray,
    reward: float,
    won: bool,
) -> dict[str, Any]:
    """Update both Beta-Bernoulli Thompson Sampling and LinUCB matrices."""
    a_mat = np.array(arm_state.get("linucb_a") or np.eye(CONTEXT_DIM), dtype=float)
    b_vec = np.array(arm_state.get("linucb_b") or np.zeros(CONTEXT_DIM), dtype=float)

    a_mat = a_mat + np.outer(context_vec, context_vec)
    b_vec = b_vec + reward * context_vec

    alpha = float(arm_state["alpha"]) + (1.0 if won else 0.25 * reward)
    beta = float(arm_state["beta"]) + (0.0 if won else (1.0 - 0.5 * reward))

    return {
        "alpha": round(alpha, 4),
        "beta": round(beta, 4),
        "pulls": int(arm_state["pulls"]) + 1,
        "total_reward": round(float(arm_state["total_reward"]) + reward, 4),
        "linucb_a": a_mat.tolist(),
        "linucb_b": b_vec.tolist(),
    }


def run_reproducible_benchmark(rounds: int = 30, seed: int = 42) -> dict[str, Any]:
    """Compare Static Baseline vs Rule Heuristic vs CreatorRevenue AI Contextual Bandit."""
    rounds = max(5, min(100, rounds))
    rng = random.Random(seed)
    visitors_per_round = 350

    # Initialize fresh LinUCB + Thompson Sampling state for benchmark isolation
    bandit_arms = []
    for arm in DEFAULT_BANDIT_ARMS:
        a_mat, b_vec = initial_linucb_matrices()
        bandit_arms.append(
            {
                **arm,
                "alpha": 2.0,
                "beta": 2.0,
                "pulls": 0,
                "total_reward": 0.0,
                "linucb_a": a_mat,
                "linucb_b": b_vec,
            }
        )

    cum_static = 0.0
    cum_heuristic = 0.0
    cum_bandit = 0.0
    series: list[dict[str, Any]] = []

    for round_idx in range(1, rounds + 1):
        product = DEFAULT_PRODUCTS[(round_idx - 1) % len(DEFAULT_PRODUCTS)]
        segment = product["top_segment"]
        baseline_price = product["baseline_price"]

        # 1. Static Baseline (no optimization)
        p_static = true_conversion_probability(
            baseline_price=baseline_price,
            offered_price=baseline_price,
            elasticity=product["elasticity_prior"],
            action_type="price_optimization",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        static_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_static)
        static_net = static_conv * baseline_price * ZYRELYX_CREATOR_PAYOUT_RATE

        # 2. Rule-Based Heuristic (blindly discounts -10% on every product)
        heur_price = round(baseline_price * 0.90, 2)
        p_heur = true_conversion_probability(
            baseline_price=baseline_price,
            offered_price=heur_price,
            elasticity=product["elasticity_prior"],
            action_type="price_optimization",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        heur_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_heur)
        heur_net = heur_conv * heur_price * ZYRELYX_CREATOR_PAYOUT_RATE

        # 3. CreatorRevenue AI (Scikit-learn elasticity + LinUCB + Thompson Sampling)
        rec = score_and_select_arm(
            arm_rows=bandit_arms,
            current_price=baseline_price,
            baseline_price=baseline_price,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment=segment,
            prior_elasticity=product["elasticity_prior"],
            seed=seed + round_idx,
        )
        p_bandit = true_conversion_probability(
            baseline_price=baseline_price,
            offered_price=rec.proposed_price,
            elasticity=product["elasticity_prior"],
            action_type=rec.action_type,
            segment=segment,
            superlink_rank=1 if rec.action_type == "superlink_reorder" else product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        bandit_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_bandit)
        bandit_net = bandit_conv * rec.proposed_price * ZYRELYX_CREATOR_PAYOUT_RATE

        # Closed-loop update after each round
        rpv_lift_vs_static = ((bandit_net - static_net) / max(1.0, static_net)) * 100.0
        reward = min(1.0, max(0.0, 0.5 + rpv_lift_vs_static / 40.0))
        ctx = build_context_vector(
            current_price=baseline_price,
            baseline_price=baseline_price,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment_sensitivity=SEGMENT_PROFILES[segment]["price_sensitivity"],
        )
        for arm in bandit_arms:
            if arm["arm_id"] == rec.arm_id:
                updated = update_arm_posterior(
                    arm_state=arm,
                    context_vec=ctx,
                    reward=reward,
                    won=bandit_net >= static_net,
                )
                arm.update(updated)
                break

        cum_static += static_net
        cum_heuristic += heur_net
        cum_bandit += bandit_net

        series.append(
            {
                "round": round_idx,
                "sku": product["sku"],
                "selected_arm": rec.arm_id,
                "static_baseline_net": round(cum_static, 2),
                "rule_heuristic_net": round(cum_heuristic, 2),
                "creatorrevenue_ai_net": round(cum_bandit, 2),
            }
        )

    lift_vs_static = round(((cum_bandit - cum_static) / max(1.0, cum_static)) * 100.0, 2)
    lift_vs_heuristic = round(((cum_bandit - cum_heuristic) / max(1.0, cum_heuristic)) * 100.0, 2)

    return {
        "is_simulated": True,
        "simulation_label": "Simulated Storefront Benchmark (90% Creator Net Payout)",
        "seed": seed,
        "rounds": rounds,
        "visitors_per_round": visitors_per_round,
        "summary": {
            "static_baseline_total_net": round(cum_static, 2),
            "rule_heuristic_total_net": round(cum_heuristic, 2),
            "creatorrevenue_ai_total_net": round(cum_bandit, 2),
            "lift_vs_static_pct": lift_vs_static,
            "lift_vs_heuristic_pct": lift_vs_heuristic,
        },
        "series": series,
    }
