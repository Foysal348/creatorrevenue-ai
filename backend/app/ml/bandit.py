"""Scikit-learn elasticity estimator, LinUCB + Thompson Sampling bandit, and benchmark helper."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any

import numpy as np
from sklearn.linear_model import Ridge

from app.policy.rules import compute_arm_price_cents, compute_platform_fee_cents
from app.simulation.engine import (
    DEFAULT_PRODUCTS,
    SEGMENT_PROFILES,
    true_conversion_probability,
)

CONTEXT_DIM = 4  # [normalized_price, bot_ratio, organic_cvr, segment_sensitivity]

# Spec 02b #8: Bandit arms = {0.85, 0.925, 1.0, 1.075, 1.15} x current price
DEFAULT_BANDIT_ARMS: list[dict[str, Any]] = [
    {
        "arm_id": "price_minus_15",
        "label": "Bounded Discount (-15%)",
        "action_type": "PRICE_CHANGE",
        "price_multiplier": 0.85,
    },
    {
        "arm_id": "price_minus_7_5",
        "label": "Moderate Discount (-7.5%)",
        "action_type": "PRICE_CHANGE",
        "price_multiplier": 0.925,
    },
    {
        "arm_id": "no_change",
        "label": "Hold Current Price (0%)",
        "action_type": "NO_CHANGE",
        "price_multiplier": 1.0,
    },
    {
        "arm_id": "price_plus_7_5",
        "label": "Moderate Price Uplift (+7.5%)",
        "action_type": "PRICE_CHANGE",
        "price_multiplier": 1.075,
    },
    {
        "arm_id": "price_plus_15",
        "label": "Bounded Price Uplift (+15%)",
        "action_type": "PRICE_CHANGE",
        "price_multiplier": 1.15,
    },
]


@dataclass
class ArmRecommendation:
    """Scored recommendation from the Contextual Bandit + Elasticity engine."""

    arm_id: str
    label: str
    action_type: str
    price_multiplier: float
    proposed_price_cents: int
    estimated_elasticity: float
    expected_rpv_lift_pct: float
    ucb_score: float
    thompson_sample: float
    confidence: float


def initial_linucb_matrices() -> tuple[list[list[float]], list[float]]:
    """Return identity A (d x d) and zero b (d) serialized as JSON-safe lists."""
    return np.eye(CONTEXT_DIM).tolist(), np.zeros(CONTEXT_DIM).tolist()


def estimate_price_elasticity(
    baseline_price_cents: int,
    prior_elasticity: float,
    seed: int = 42,
) -> float:
    """Fit a Scikit-learn Ridge log-log elasticity model over historical price points."""
    rng = np.random.default_rng(seed)
    multipliers = np.array([0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15])
    prices = baseline_price_cents * multipliers
    noise = rng.normal(0.0, 0.025, size=len(multipliers))
    log_cvr = np.log(0.035) + prior_elasticity * np.log(multipliers) + noise
    X = np.log(prices / max(1, baseline_price_cents)).reshape(-1, 1)

    model = Ridge(alpha=0.25)
    model.fit(X, log_cvr)
    estimated = float(model.coef_[0])
    return round(min(-0.4, max(-2.5, estimated)), 3)


def build_context_vector(
    *,
    current_price_cents: int,
    baseline_price_cents: int,
    bot_ratio: float,
    organic_cvr: float,
    segment_sensitivity: float,
) -> np.ndarray:
    """Construct normalized 4D feature vector for LinUCB."""
    return np.array(
        [
            min(1.5, max(0.5, current_price_cents / max(1, baseline_price_cents))),
            min(1.0, max(0.0, bot_ratio)),
            min(0.25, max(0.0, organic_cvr)) * 4.0,
            min(2.0, max(0.5, segment_sensitivity)) / 2.0,
        ],
        dtype=float,
    )


def score_and_select_arm(
    *,
    arm_rows: list[dict[str, Any]],
    current_price_cents: int,
    baseline_price_cents: int,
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
    estimated_elasticity = estimate_price_elasticity(baseline_price_cents, prior_elasticity, seed=seed)
    x = build_context_vector(
        current_price_cents=current_price_cents,
        baseline_price_cents=baseline_price_cents,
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
        proposed_price_cents = compute_arm_price_cents(current_price_cents, mult)
        actual_mult = proposed_price_cents / max(1, current_price_cents)
        expected_cvr_ratio = actual_mult ** (estimated_elasticity * seg_info["price_sensitivity"])
        action_boost = 1.03 if arm["action_type"] == "PRICE_CHANGE" else 1.00
        predicted_rpv_ratio = actual_mult * expected_cvr_ratio * action_boost
        expected_lift_pct = round((predicted_rpv_ratio - 1.0) * 100.0, 2)

        combined_score = (
            (0.45 * ucb)
            + (0.35 * ts_sample)
            + (0.20 * max(-0.2, min(0.4, expected_lift_pct / 50.0)))
        )
        if combined_score > best_combined_score:
            best_combined_score = combined_score
            confidence = round(
                min(0.95, max(0.58, 0.62 + 0.25 * ts_sample + min(0.1, arm["pulls"] * 0.02))),
                2,
            )
            best_rec = ArmRecommendation(
                arm_id=arm["arm_id"],
                label=arm["label"],
                action_type=arm["action_type"],
                price_multiplier=mult,
                proposed_price_cents=proposed_price_cents,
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
    """Legacy interactive quick benchmark using LearnLab integer cents."""
    rounds = max(5, min(100, rounds))
    rng = random.Random(seed)
    visitors_per_round = 350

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

    cum_static_cents = 0
    cum_heur_cents = 0
    cum_bandit_cents = 0
    series: list[dict[str, Any]] = []

    for round_idx in range(1, rounds + 1):
        product = DEFAULT_PRODUCTS[(round_idx - 1) % len(DEFAULT_PRODUCTS)]
        segment = product["top_segment"]
        baseline_price_cents = int(product["baseline_price_cents"])

        p_static = true_conversion_probability(
            baseline_price_cents=baseline_price_cents,
            offered_price_cents=baseline_price_cents,
            elasticity=product["elasticity_prior"],
            action_type="NO_CHANGE",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        static_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_static)
        static_gross = static_conv * baseline_price_cents
        static_net = static_gross - compute_platform_fee_cents(static_gross)

        heur_price_cents = compute_arm_price_cents(baseline_price_cents, 0.925)
        p_heur = true_conversion_probability(
            baseline_price_cents=baseline_price_cents,
            offered_price_cents=heur_price_cents,
            elasticity=product["elasticity_prior"],
            action_type="PRICE_CHANGE",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        heur_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_heur)
        heur_gross = heur_conv * heur_price_cents
        heur_net = heur_gross - compute_platform_fee_cents(heur_gross)

        rec = score_and_select_arm(
            arm_rows=bandit_arms,
            current_price_cents=baseline_price_cents,
            baseline_price_cents=baseline_price_cents,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment=segment,
            prior_elasticity=product["elasticity_prior"],
            seed=seed + round_idx,
        )
        p_bandit = true_conversion_probability(
            baseline_price_cents=baseline_price_cents,
            offered_price_cents=rec.proposed_price_cents,
            elasticity=product["elasticity_prior"],
            action_type=rec.action_type,
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        bandit_conv = sum(1 for _ in range(visitors_per_round) if rng.random() < p_bandit)
        bandit_gross = bandit_conv * rec.proposed_price_cents
        bandit_net = bandit_gross - compute_platform_fee_cents(bandit_gross)

        rpv_lift_vs_static = ((bandit_net - static_net) / max(1, static_net)) * 100.0
        reward = min(1.0, max(0.0, 0.5 + rpv_lift_vs_static / 40.0))
        ctx = build_context_vector(
            current_price_cents=baseline_price_cents,
            baseline_price_cents=baseline_price_cents,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment_sensitivity=SEGMENT_PROFILES[segment]["price_sensitivity"],
        )
        for arm in bandit_arms:
            if arm["arm_id"] == rec.arm_id:
                arm.update(
                    update_arm_posterior(
                        arm_state=arm,
                        context_vec=ctx,
                        reward=reward,
                        won=bandit_net >= static_net,
                    )
                )
                break

        cum_static_cents += static_net
        cum_heur_cents += heur_net
        cum_bandit_cents += bandit_net

        series.append(
            {
                "round": round_idx,
                "sku": product["sku"],
                "selected_arm": rec.arm_id,
                "static_baseline_net": round(cum_static_cents / 100.0, 2),
                "rule_heuristic_net": round(cum_heur_cents / 100.0, 2),
                "creatorrevenue_ai_net": round(cum_bandit_cents / 100.0, 2),
            }
        )

    lift_vs_static = round(((cum_bandit_cents - cum_static_cents) / max(1, cum_static_cents)) * 100.0, 2)
    lift_vs_heuristic = round(((cum_bandit_cents - cum_heur_cents) / max(1, cum_heur_cents)) * 100.0, 2)

    return {
        "is_simulated": True,
        "simulation_label": "SIMULATION — LearnLab Storefront Benchmark (90% Creator Net Payout)",
        "seed": seed,
        "rounds": rounds,
        "visitors_per_round": visitors_per_round,
        "summary": {
            "static_baseline_total_net_cents": cum_static_cents,
            "rule_heuristic_total_net_cents": cum_heur_cents,
            "creatorrevenue_ai_total_net_cents": cum_bandit_cents,
            "static_baseline_total_net": round(cum_static_cents / 100.0, 2),
            "rule_heuristic_total_net": round(cum_heur_cents / 100.0, 2),
            "creatorrevenue_ai_total_net": round(cum_bandit_cents / 100.0, 2),
            "lift_vs_static_pct": lift_vs_static,
            "lift_vs_heuristic_pct": lift_vs_heuristic,
        },
        "series": series,
    }
