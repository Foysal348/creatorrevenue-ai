"""Scikit-learn elasticity estimator, LinUCB + Thompson Sampling bandit, and benchmark helper."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from typing import Any

import numpy as np
from sklearn.linear_model import Ridge

from app.policy.rules import compute_arm_price_cents, compute_platform_fee_cents, evaluate_price_policy
from app.simulation.engine import (
    DEFAULT_PRODUCTS,
    SEGMENT_PROFILES,
    true_conversion_probability,
)

CONTEXT_DIM = 5  # [normalized_price, bot_ratio, organic_cvr, segment_sensitivity, normalized_prior_elasticity]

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
    elasticity_source: str = "catalog_prior"
    candidates: list[dict[str, Any]] = field(default_factory=list)
    context_vec: list[float] = field(default_factory=list)


def initial_linucb_matrices() -> tuple[list[list[float]], list[float]]:
    """Return identity A (d x d) and zero b (d) serialized as JSON-safe lists."""
    return np.eye(CONTEXT_DIM).tolist(), np.zeros(CONTEXT_DIM).tolist()


def _coerce_linucb_state(raw_a: Any, raw_b: Any) -> tuple[np.ndarray, np.ndarray]:
    """Ensure LinUCB A and b matrices match CONTEXT_DIM (safely upgrading legacy 4D rows)."""
    a_mat = np.eye(CONTEXT_DIM, dtype=float)
    b_vec = np.zeros(CONTEXT_DIM, dtype=float)
    if raw_a:
        arr_a = np.asarray(raw_a, dtype=float)
        if arr_a.ndim == 2:
            k = min(CONTEXT_DIM, arr_a.shape[0], arr_a.shape[1])
            a_mat[:k, :k] = arr_a[:k, :k]
    if raw_b:
        arr_b = np.asarray(raw_b, dtype=float)
        if arr_b.ndim == 1:
            k = min(CONTEXT_DIM, arr_b.shape[0])
            b_vec[:k] = arr_b[:k]
    return a_mat, b_vec


def _valid_observed_points(observed_history: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not observed_history:
        return []
    return [
        h
        for h in observed_history
        if int(h.get("clean_visits", 0)) > 0
        and int(h.get("conversions", 0)) >= 0
        and int(h.get("offered_price_cents", 0)) > 0
    ]


def estimate_price_elasticity(
    baseline_price_cents: int,
    prior_elasticity: float,
    observed_history: list[dict[str, Any]] | None = None,
    seed: int = 42,
    segment_sensitivity: float = 1.0,
    current_price_cents: int | None = None,
) -> float:
    """Fit a locally-weighted Scikit-learn Ridge log-log elasticity model from observed history."""
    _ = seed  # Preserved for deterministic interface compatibility
    effective_prior = float(prior_elasticity) * float(segment_sensitivity)
    clamped_prior = round(min(-0.4, max(-3.0, effective_prior)), 3)
    valid_points = _valid_observed_points(observed_history)
    distinct_prices = {int(h["offered_price_cents"]) for h in valid_points}
    if len(distinct_prices) < 2:
        return clamped_prior

    X = np.array(
        [
            [math.log(int(h["offered_price_cents"]) / max(1, baseline_price_cents))]
            for h in valid_points
        ],
        dtype=float,
    )
    # Laplace smoothing prevents log(0) without dropping zero-conversion rounds
    y = np.array(
        [
            math.log((int(h["conversions"]) + 0.5) / (int(h["clean_visits"]) + 1.0))
            for h in valid_points
        ],
        dtype=float,
    )
    ref_price = current_price_cents if (current_price_cents and current_price_cents > 0) else baseline_price_cents
    curr_x = math.log(ref_price / max(1, baseline_price_cents))
    weights = np.array(
        [
            math.exp(-3.5 * abs(x_row[0] - curr_x)) * max(1.0, float(h["clean_visits"]))
            for x_row, h in zip(X, valid_points)
        ],
        dtype=float,
    )
    y_centered = y - effective_prior * X[:, 0]
    model = Ridge(alpha=0.08)
    model.fit(X, y_centered, sample_weight=weights / np.mean(weights))
    slope = effective_prior + float(model.coef_[0])
    return round(min(-0.4, max(-3.0, slope)), 3)


def build_context_vector(
    *,
    current_price_cents: int,
    baseline_price_cents: int,
    bot_ratio: float,
    organic_cvr: float,
    segment_sensitivity: float,
    prior_elasticity: float = -1.2,
) -> np.ndarray:
    """Construct normalized 5D feature vector for LinUCB."""
    return np.array(
        [
            min(1.5, max(0.5, current_price_cents / max(1, baseline_price_cents))),
            min(1.0, max(0.0, bot_ratio)),
            min(0.25, max(0.0, organic_cvr)) * 4.0,
            min(2.0, max(0.5, segment_sensitivity)) / 2.0,
            min(1.0, max(0.0, abs(float(prior_elasticity)) / 2.5)),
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
    cost_cents: int = 300,
    min_price_cents: int | None = None,
    max_price_cents: int | None = None,
    observed_history: list[dict[str, Any]] | None = None,
    excluded_arms: set[str] | None = None,
    seed: int = 42,
    alpha_ucb: float = 0.45,
) -> ArmRecommendation:
    """Combine locally-weighted Scikit-learn elasticity + LinUCB + Thompson Sampling."""
    seg_info = SEGMENT_PROFILES.get(segment, SEGMENT_PROFILES["youtube_tech_learners"])
    valid_points = _valid_observed_points(observed_history)
    elasticity_source = (
        "observed_ridge_refit"
        if len({int(h["offered_price_cents"]) for h in valid_points}) >= 2
        else "catalog_prior"
    )
    estimated_elasticity = estimate_price_elasticity(
        baseline_price_cents,
        prior_elasticity,
        observed_history=observed_history,
        seed=seed,
        segment_sensitivity=seg_info["price_sensitivity"] if elasticity_source == "observed_ridge_refit" else 1.0,
        current_price_cents=current_price_cents,
    )
    x = build_context_vector(
        current_price_cents=current_price_cents,
        baseline_price_cents=baseline_price_cents,
        bot_ratio=bot_ratio,
        organic_cvr=organic_cvr,
        segment_sensitivity=seg_info["price_sensitivity"],
        prior_elasticity=prior_elasticity,
    )

    total_pulls = sum(int(a.get("pulls", 0)) for a in arm_rows)
    decay = 1.0 / math.sqrt(1.0 + 0.35 * total_pulls)
    rng = random.Random(seed + total_pulls)
    excluded = excluded_arms or set()
    candidates = [a for a in arm_rows if a["arm_id"] not in excluded] or arm_rows

    curr_unit_net = max(
        1,
        current_price_cents
        - compute_platform_fee_cents(current_price_cents)
        - compute_platform_fee_cents(current_price_cents, fee_bps=200)
        - int(cost_cents),
    )

    best_rec: ArmRecommendation | None = None
    best_combined_score = -1e9
    evaluated_candidates: list[dict[str, Any]] = []

    for arm in candidates:
        a_mat, b_vec = _coerce_linucb_state(arm.get("linucb_a"), arm.get("linucb_b"))
        a_inv = np.linalg.inv(a_mat)
        theta = a_inv @ b_vec
        ucb = float(theta @ x + (alpha_ucb * decay) * math.sqrt(max(1e-6, float(x @ a_inv @ x))))

        a_post = max(1.0, float(arm["alpha"]))
        b_post = max(1.0, float(arm["beta"]))
        ts_raw = rng.betavariate(a_post, b_post)
        ts_mean = a_post / (a_post + b_post)
        ts_sample = ts_mean + decay * (ts_raw - ts_mean)

        mult = float(arm["price_multiplier"])
        proposed_price_cents = compute_arm_price_cents(current_price_cents, mult)
        actual_mult = proposed_price_cents / max(1, current_price_cents)
        delta_pct = round(((proposed_price_cents - current_price_cents) / max(1, current_price_cents)) * 100.0, 2)
        effective_elasticity = min(
            -0.4,
            max(
                -3.0,
                estimated_elasticity
                if elasticity_source == "observed_ridge_refit"
                else estimated_elasticity * seg_info["price_sensitivity"],
            ),
        )
        expected_cvr_ratio = actual_mult ** effective_elasticity
        prop_unit_net = max(
            0,
            proposed_price_cents
            - compute_platform_fee_cents(proposed_price_cents)
            - compute_platform_fee_cents(proposed_price_cents, fee_bps=200)
            - int(cost_cents),
        )
        predicted_net_ratio = (prop_unit_net / curr_unit_net) * expected_cvr_ratio
        expected_lift_pct = round((predicted_net_ratio - 1.0) * 100.0, 2)

        pol_ok = evaluate_price_policy(
            baseline_price_cents=baseline_price_cents,
            current_price_cents=current_price_cents,
            proposed_price_cents=proposed_price_cents,
            cost_cents=cost_cents,
            min_price_cents=min_price_cents if min_price_cents is not None else 1,
            max_price_cents=max_price_cents if max_price_cents is not None else 10_000_000,
        ).passed

        if elasticity_source == "observed_ridge_refit":
            combined_score = (
                (0.30 * ucb)
                + (0.20 * ts_sample)
                + (0.50 * max(-0.35, min(0.50, expected_lift_pct / 12.0)))
            )
        else:
            prior_damp = math.exp(-4.0 * abs(math.log(max(1, proposed_price_cents) / max(1, baseline_price_cents))))
            combined_score = (
                (0.50 * ucb)
                + (0.35 * ts_sample)
                + (0.15 * max(-0.35, min(0.50, (expected_lift_pct * prior_damp) / 50.0)))
            )
        score_for_pick = combined_score if pol_ok else (combined_score - 100.0)
        evaluated_candidates.append(
            {
                "arm_id": arm["arm_id"],
                "label": arm["label"],
                "action_type": arm["action_type"],
                "proposed_price_cents": proposed_price_cents,
                "price_delta_pct": delta_pct,
                "expected_rpv_lift_pct": expected_lift_pct,
                "ucb_score": round(ucb, 4),
                "thompson_sample": round(ts_sample, 4),
                "combined_score": round(combined_score, 4),
                "selected": False,
            }
        )
        if score_for_pick > best_combined_score:
            best_combined_score = score_for_pick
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
                elasticity_source=elasticity_source,
            )

    assert best_rec is not None
    sorted_candidates = sorted(evaluated_candidates, key=lambda c: c["combined_score"], reverse=True)
    for item in sorted_candidates:
        item["selected"] = item["arm_id"] == best_rec.arm_id
    best_rec.candidates = sorted_candidates
    best_rec.context_vec = x.tolist()
    return best_rec


def update_arm_posterior(
    *,
    arm_state: dict[str, Any],
    context_vec: np.ndarray,
    reward: float,
    won: bool,
) -> dict[str, Any]:
    """Update both fractional-Bernoulli Beta TS and LinUCB matrices."""
    _ = won  # Continuous reward in [0, 1] governs conjugate Beta update with unit pseudo-count
    a_mat, b_vec = _coerce_linucb_state(arm_state.get("linucb_a"), arm_state.get("linucb_b"))
    ctx = np.asarray(context_vec, dtype=float)
    if ctx.shape[0] != CONTEXT_DIM:
        padded = np.zeros(CONTEXT_DIM, dtype=float)
        k = min(CONTEXT_DIM, ctx.shape[0])
        padded[:k] = ctx[:k]
        ctx = padded

    r = min(1.0, max(0.0, float(reward)))
    a_mat = a_mat + np.outer(ctx, ctx)
    b_vec = b_vec + r * ctx

    alpha = float(arm_state["alpha"]) + r
    beta = float(arm_state["beta"]) + (1.0 - r)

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
        static_net = (
            static_gross
            - compute_platform_fee_cents(static_gross)
            - compute_platform_fee_cents(static_gross, fee_bps=200)
            - static_conv * int(product["cost_cents"])
        )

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
        heur_net = (
            heur_gross
            - compute_platform_fee_cents(heur_gross)
            - compute_platform_fee_cents(heur_gross, fee_bps=200)
            - heur_conv * int(product["cost_cents"])
        )

        rec = score_and_select_arm(
            arm_rows=bandit_arms,
            current_price_cents=baseline_price_cents,
            baseline_price_cents=baseline_price_cents,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment=segment,
            prior_elasticity=product["elasticity_prior"],
            cost_cents=product["cost_cents"],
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
        bandit_net = (
            bandit_gross
            - compute_platform_fee_cents(bandit_gross)
            - compute_platform_fee_cents(bandit_gross, fee_bps=200)
            - bandit_conv * int(product["cost_cents"])
        )

        rpv_lift_vs_static = ((bandit_net - static_net) / max(1, static_net)) * 100.0
        reward = min(1.0, max(0.0, 0.5 + rpv_lift_vs_static / 40.0))
        ctx = build_context_vector(
            current_price_cents=baseline_price_cents,
            baseline_price_cents=baseline_price_cents,
            bot_ratio=product["bot_rate"],
            organic_cvr=product["base_cvr"],
            segment_sensitivity=SEGMENT_PROFILES[segment]["price_sensitivity"],
            prior_elasticity=product["elasticity_prior"],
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
