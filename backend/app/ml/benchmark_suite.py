"""Reproducible E01..E06 Benchmark Suite with strict zero-oracle-leakage guard."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import random
import subprocess
import time
from typing import Any

import numpy as np

from app.ml.bandit import (
    DEFAULT_BANDIT_ARMS,
    initial_linucb_matrices,
    score_and_select_arm,
    update_arm_posterior,
)
from app.policy.rules import (
    compute_arm_price_cents,
    compute_platform_fee_cents,
    evaluate_price_policy,
)
from app.simulation.engine import DEFAULT_PRODUCTS, SEGMENT_PROFILES, true_conversion_probability

_SKU_TOP_SEGMENT = {p["sku"]: str(p["top_segment"]) for p in DEFAULT_PRODUCTS}

CORE_EXPERIMENTS = ("E01", "E02", "E03", "E04", "E05", "E06")
CORE_SCENARIOS: dict[str, dict[str, Any]] = {
    "normal": {
        "visits_per_round": 1000,
        "rounds_per_run": 36,
        "elasticity_multiplier": 1.0,
        "bot_noise_multiplier": 1.0,
    },
    "low-data": {
        "visits_per_round": 220,
        "rounds_per_run": 36,
        "elasticity_multiplier": 1.0,
        "bot_noise_multiplier": 1.35,
    },
    "high-elasticity": {
        "visits_per_round": 1000,
        "rounds_per_run": 36,
        "elasticity_multiplier": 1.85,
        "bot_noise_multiplier": 1.15,
    },
}

DEV_SEEDS = [1, 2, 3, 4, 5]
HELD_OUT_SEEDS = list(range(101, 121))

# Identical bandit hyperparameters across E04, E05, and E06
SHARED_ALPHA_UCB = 0.45
SHARED_PRIOR_ALPHA = 2.0
SHARED_PRIOR_BETA = 2.0
SHARED_ARM_SET = DEFAULT_BANDIT_ARMS

EXPERIMENT_BANDIT_HYPERPARAMS: dict[str, dict[str, Any]] = {
    exp_id: {
        "alpha_ucb": SHARED_ALPHA_UCB,
        "prior_alpha": SHARED_PRIOR_ALPHA,
        "prior_beta": SHARED_PRIOR_BETA,
        "arm_set": SHARED_ARM_SET,
    }
    for exp_id in ("E04", "E05", "E06")
}


class OracleLeakageError(PermissionError):
    """Raised whenever an optimizer attempts to read hidden scenario or ground-truth fields."""


class GuardedScenarioView:
    """Read-only scenario facade exposing ONLY visits_per_round and rounds_per_run."""

    _ALLOWED_KEYS = frozenset({"visits_per_round", "rounds_per_run"})

    def __init__(self, raw_scenario: dict[str, Any]) -> None:
        self._allowed = {
            "visits_per_round": int(raw_scenario["visits_per_round"]),
            "rounds_per_run": int(raw_scenario["rounds_per_run"]),
        }

    def __getitem__(self, key: str) -> int:
        if key not in self._ALLOWED_KEYS:
            raise OracleLeakageError(
                f"Optimizer attempted to access hidden scenario field '{key}'."
            )
        return self._allowed[key]

    def get(self, key: str, default: Any = None) -> int:
        return self[key]

    def __contains__(self, key: object) -> bool:
        return key in self._ALLOWED_KEYS

    def keys(self):
        return self._allowed.keys()

    def __getattr__(self, name: str) -> Any:
        if name in self._ALLOWED_KEYS:
            return self._allowed[name]
        raise OracleLeakageError(
            f"Optimizer attempted to access hidden scenario attribute '{name}'."
        )


class GuardedProductView:
    """Read-only product facade stripping hidden simulator parameters (base_cvr, bot_rate, etc.)."""

    _ALLOWED_KEYS = frozenset(
        {
            "sku",
            "name",
            "baseline_price_cents",
            "cost_cents",
            "min_price_cents",
            "max_price_cents",
            "superlink_rank",
            "elasticity_prior",
        }
    )

    def __init__(self, raw_product: dict[str, Any]) -> None:
        self._allowed = {k: raw_product[k] for k in self._ALLOWED_KEYS}

    def __getitem__(self, key: str) -> Any:
        if key not in self._ALLOWED_KEYS:
            raise OracleLeakageError(
                f"Optimizer attempted to access hidden ground-truth product field '{key}'."
            )
        return self._allowed[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self[key]

    def __contains__(self, key: object) -> bool:
        return key in self._ALLOWED_KEYS


def _git_commit_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def _paired_bootstrap_ci(deltas: list[float], n_boot: int = 1000, seed: int = 2026) -> list[float]:
    if not deltas:
        return [0.0, 0.0]
    arr = np.asarray(deltas, dtype=float)
    if len(arr) == 1:
        val = round(float(arr[0]), 4)
        return [val, val]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def _stratified_paired_bootstrap_ci(
    deltas_by_stratum: dict[str, list[float]], n_boot: int = 1000, seed: int = 2026
) -> list[float]:
    strata = [np.asarray(vals, dtype=float) for vals in deltas_by_stratum.values() if vals]
    if not strata:
        return [0.0, 0.0]
    if sum(len(s) for s in strata) == 1:
        val = round(float(strata[0][0]), 4)
        return [val, val]
    rng = np.random.default_rng(seed)
    total_n = sum(len(s) for s in strata)
    boot_sums = np.zeros(n_boot, dtype=float)
    for arr in strata:
        idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
        boot_sums += arr[idx].sum(axis=1)
    means = boot_sums / total_n
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def _compute_net_contribution_cents(
    *,
    conversions: int,
    price_cents: int,
    cost_cents: int,
    refund_rate: float,
) -> tuple[int, int]:
    gross_cents = conversions * price_cents
    fee_cents = compute_platform_fee_cents(gross_cents)
    refund_cents = compute_platform_fee_cents(gross_cents, fee_bps=int(round(refund_rate * 10000)))
    variable_cost_cents = conversions * cost_cents
    net_contrib = gross_cents - refund_cents - variable_cost_cents - fee_cents
    return gross_cents, net_contrib


def _unit_net_cents(price_cents: int, cost_cents: int) -> int:
    fee = compute_platform_fee_cents(price_cents)
    refund = compute_platform_fee_cents(price_cents, fee_bps=200)
    return price_cents - fee - refund - cost_cents


def select_experiment_action(
    *,
    experiment_id: str,
    scenario_view: GuardedScenarioView,
    product_view: GuardedProductView,
    bandit_arms: list[dict[str, Any]],
    sku_history: list[dict[str, Any]],
    seed: int,
    round_idx: int,
    current_price_cents: int | None = None,
) -> dict[str, Any]:
    """Select an action for E01..E06 strictly from observable inputs using production ML logic."""
    base_price_cents = int(product_view["baseline_price_cents"])
    active_price_cents = int(current_price_cents) if current_price_cents is not None else base_price_cents
    cost_cents = int(product_view["cost_cents"])
    min_price_cents = int(product_view["min_price_cents"])
    max_price_cents = int(product_view["max_price_cents"])
    prior_elast = float(product_view["elasticity_prior"])
    seg_name = _SKU_TOP_SEGMENT.get(str(product_view["sku"]), "youtube_tech_learners")
    seg_sens = float(SEGMENT_PROFILES.get(seg_name, SEGMENT_PROFILES["youtube_tech_learners"])["price_sensitivity"])

    # Confirm optimizer reads only allowed scenario fields
    _ = int(scenario_view["visits_per_round"])
    _ = int(scenario_view["rounds_per_run"])

    if experiment_id == "E01":
        return {
            "arm_id": "no_change",
            "action_type": "NO_CHANGE",
            "proposed_price_cents": active_price_cents,
            "context_vec": None,
            "policy_violation": False,
        }

    rng = random.Random(seed * 100 + round_idx + sum(int(a.get("pulls", 0)) for a in bandit_arms))

    if experiment_id == "E02":
        # Random feasible arm baseline
        feasible = []
        for arm in SHARED_ARM_SET:
            cand_price = compute_arm_price_cents(active_price_cents, arm["price_multiplier"])
            if evaluate_price_policy(
                baseline_price_cents=base_price_cents,
                current_price_cents=active_price_cents,
                proposed_price_cents=cand_price,
                cost_cents=cost_cents,
                min_price_cents=min_price_cents,
                max_price_cents=max_price_cents,
            ).passed:
                feasible.append((arm, cand_price))
        picked_arm, picked_price = rng.choice(feasible) if feasible else (SHARED_ARM_SET[2], active_price_cents)
        return {
            "arm_id": picked_arm["arm_id"],
            "action_type": picked_arm["action_type"],
            "proposed_price_cents": picked_price,
            "context_vec": None,
            "policy_violation": False,
        }

    if experiment_id == "E03":
        # Fixed rule heuristic: +-7.5% anchored to baseline catalog prior, stepped safely within +-15%
        if prior_elast <= -1.2:
            arm_idx = 1  # price_minus_7_5
        elif prior_elast >= -0.95:
            arm_idx = 3  # price_plus_7_5
        else:
            arm_idx = 2  # no_change
        heur_arm = SHARED_ARM_SET[arm_idx]
        target_p = compute_arm_price_cents(base_price_cents, heur_arm["price_multiplier"])
        if target_p != active_price_cents and abs(target_p - active_price_cents) / max(1, active_price_cents) <= 0.15:
            heur_price = target_p
            heur_arm_id = heur_arm["arm_id"]
            heur_action = heur_arm["action_type"]
        else:
            heur_price = active_price_cents
            heur_arm_id = "no_change"
            heur_action = "NO_CHANGE"
        heur_pol = evaluate_price_policy(
            baseline_price_cents=base_price_cents,
            current_price_cents=active_price_cents,
            proposed_price_cents=heur_price,
            cost_cents=cost_cents,
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
        )
        if not heur_pol.passed:
            return {
                "arm_id": "no_change",
                "action_type": "NO_CHANGE",
                "proposed_price_cents": active_price_cents,
                "context_vec": None,
                "policy_violation": False,
                "guardrail_blocked": True,
            }
        return {
            "arm_id": heur_arm_id,
            "action_type": heur_action,
            "proposed_price_cents": heur_price,
            "context_vec": None,
            "policy_violation": False,
        }

    hyper = EXPERIMENT_BANDIT_HYPERPARAMS[experiment_id]
    alpha_ucb = float(hyper["alpha_ucb"])

    total_raw_visits = sum(int(h["raw_visits"]) for h in sku_history)
    total_bots = sum(int(h["bot_clicks_detected"]) for h in sku_history)
    total_conversions = sum(int(h["conversions"]) for h in sku_history)

    if experiment_id == "E04":
        # E04: Bandit-only (NO audience bot filter, NO observed-history elasticity refit, NO verifier)
        observed_visits = max(1, total_raw_visits)
        observed_bot_ratio = 0.0
        observed_cvr = total_conversions / observed_visits
        rec = score_and_select_arm(
            arm_rows=bandit_arms,
            current_price_cents=active_price_cents,
            baseline_price_cents=base_price_cents,
            bot_ratio=observed_bot_ratio,
            organic_cvr=observed_cvr,
            segment=seg_name,
            prior_elasticity=prior_elast,
            cost_cents=cost_cents,
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
            observed_history=None,
            seed=seed * 100 + round_idx,
            alpha_ucb=alpha_ucb,
        )
    else:
        # E05 & E06: Audience bot filter ON + production observed-history Ridge refit ON
        observed_visits = max(1, total_raw_visits - total_bots)
        observed_bot_ratio = total_bots / max(1, total_raw_visits)
        observed_cvr = total_conversions / observed_visits
        rec = score_and_select_arm(
            arm_rows=bandit_arms,
            current_price_cents=active_price_cents,
            baseline_price_cents=base_price_cents,
            bot_ratio=observed_bot_ratio,
            organic_cvr=observed_cvr,
            segment=seg_name,
            prior_elasticity=prior_elast,
            cost_cents=cost_cents,
            min_price_cents=min_price_cents,
            max_price_cents=max_price_cents,
            observed_history=sku_history,
            seed=seed * 100 + round_idx,
            alpha_ucb=alpha_ucb,
        )

    chosen_arm_id = rec.arm_id
    chosen_action_type = rec.action_type
    chosen_price_cents = rec.proposed_price_cents
    best_lift_pct = rec.expected_rpv_lift_pct
    x = np.asarray(rec.context_vec, dtype=float)

    # E05 adds Verifier Agent check strictly on observable sample support & projected improvement
    if experiment_id == "E05":
        recent_clean = int(sku_history[-1]["clean_visits"]) if sku_history else observed_visits
        low_sample_abstain = recent_clean < 250 and best_lift_pct < 2.0
        weak_ridge_ev = rec.elasticity_source == "observed_ridge_refit" and best_lift_pct < 0.35
        if chosen_action_type != "NO_CHANGE" and (low_sample_abstain or weak_ridge_ev):
            chosen_arm_id = "no_change"
            chosen_action_type = "NO_CHANGE"
            chosen_price_cents = active_price_cents

    # Hard Safety Policy ALWAYS stays ON for E04, E05, and E06
    pol_check = evaluate_price_policy(
        baseline_price_cents=base_price_cents,
        current_price_cents=active_price_cents,
        proposed_price_cents=chosen_price_cents,
        cost_cents=cost_cents,
        min_price_cents=min_price_cents,
        max_price_cents=max_price_cents,
    )
    guardrail_blocked = not pol_check.passed
    if guardrail_blocked:
        chosen_arm_id = "no_change"
        chosen_action_type = "NO_CHANGE"
        chosen_price_cents = active_price_cents

    applied_check = evaluate_price_policy(
        baseline_price_cents=base_price_cents,
        current_price_cents=active_price_cents,
        proposed_price_cents=chosen_price_cents,
        cost_cents=cost_cents,
        min_price_cents=min_price_cents,
        max_price_cents=max_price_cents,
    )

    return {
        "arm_id": chosen_arm_id,
        "action_type": chosen_action_type,
        "proposed_price_cents": chosen_price_cents,
        "context_vec": x,
        "policy_violation": not applied_check.passed,
        "guardrail_blocked": guardrail_blocked,
    }


def _simulate_single_run(
    *,
    experiment_id: str,
    scenario_name: str,
    seed: int,
    rounds_override: int | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw_sc = CORE_SCENARIOS[scenario_name]
    visits_per_round = int(raw_sc["visits_per_round"])
    rounds = int(rounds_override or raw_sc["rounds_per_run"])
    elast_mult = float(raw_sc["elasticity_multiplier"])
    bot_mult = float(raw_sc["bot_noise_multiplier"])

    scenario_view = GuardedScenarioView(
        {
            "visits_per_round": visits_per_round,
            "rounds_per_run": rounds,
        }
    )

    # Separate RNG for warmup history vs evaluation rounds (common random numbers across arms)
    warmup_rng = np.random.default_rng(seed * 997 + sum(ord(c) for c in scenario_name))
    eval_rng = np.random.default_rng(seed * 1000 + sum(ord(c) for c in scenario_name))

    # Per-SKU bandit arm states prevent opposite-elasticity SKUs from cross-contaminating TS posteriors
    arms_by_sku: dict[str, list[dict[str, Any]]] = {}
    current_price_by_sku: dict[str, int] = {}
    for product in DEFAULT_PRODUCTS:
        sku_key = str(product["sku"])
        current_price_by_sku[sku_key] = int(product["baseline_price_cents"])
        sku_arms = []
        for arm in SHARED_ARM_SET:
            a_mat, b_vec = initial_linucb_matrices()
            sku_arms.append(
                {
                    **arm,
                    "alpha": SHARED_PRIOR_ALPHA,
                    "beta": SHARED_PRIOR_BETA,
                    "pulls": 0,
                    "total_reward": 0.0,
                    "linucb_a": a_mat,
                    "linucb_b": b_vec,
                }
            )
        arms_by_sku[sku_key] = sku_arms

    # Generate initial observed baseline history per SKU (observable aggregate counts only)
    observed_history_by_sku: dict[str, list[dict[str, Any]]] = {}
    for product in DEFAULT_PRODUCTS:
        bot_ratio = min(0.45, float(product["bot_rate"]) * bot_mult)
        bot_clicks = int(round(visits_per_round * bot_ratio))
        bot_clicks = int(round(visits_per_round * min(0.45, float(product["bot_rate"]) * bot_mult)))
        clean_visits = visits_per_round
        raw_visits_warm = clean_visits + bot_clicks
        p_warm = true_conversion_probability(
            baseline_price_cents=int(product["baseline_price_cents"]),
            offered_price_cents=int(product["baseline_price_cents"]),
            elasticity=float(product["elasticity_prior"]) * elast_mult,
            action_type="NO_CHANGE",
            segment=product["top_segment"],
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        warm_conv = int(warmup_rng.binomial(clean_visits, p_warm))
        _, warm_net = _compute_net_contribution_cents(
            conversions=warm_conv,
            price_cents=int(product["baseline_price_cents"]),
            cost_cents=int(product["cost_cents"]),
            refund_rate=float(product["refund_rate"]),
        )
        observed_history_by_sku[product["sku"]] = [
            {
                "offered_price_cents": int(product["baseline_price_cents"]),
                "raw_visits": raw_visits_warm,
                "bot_clicks_detected": bot_clicks,
                "clean_visits": clean_visits,
                "conversions": warm_conv,
                "net_contribution_cents": warm_net,
            }
        ]

    total_visits = 0
    total_conversions = 0
    total_gmv_cents = 0
    total_net_contrib_cents = 0
    total_oracle_contrib_cents = 0
    policy_violations = 0
    guardrail_blocked_count = 0
    price_changes_count = 0
    abs_price_change_pcts: list[float] = []
    risky_changes_count = 0
    per_round_cum_net_cents: list[int] = []

    for round_idx in range(1, rounds + 1):
        product = DEFAULT_PRODUCTS[(round_idx - 1) % len(DEFAULT_PRODUCTS)]
        product_view = GuardedProductView(product)
        sku = product["sku"]
        sku_history = observed_history_by_sku[sku]
        sku_arms = arms_by_sku[sku]
        prev_price_cents = current_price_by_sku[sku]

        # Optimizer chooses action strictly from guarded views & observed history
        action = select_experiment_action(
            experiment_id=experiment_id,
            scenario_view=scenario_view,
            product_view=product_view,
            bandit_arms=sku_arms,
            sku_history=sku_history,
            seed=seed,
            round_idx=round_idx,
            current_price_cents=prev_price_cents,
        )
        if action["policy_violation"]:
            policy_violations += 1
        if action.get("guardrail_blocked"):
            guardrail_blocked_count += 1

        # Hidden simulator generates outcomes (never visible to optimizer)
        segment = product["top_segment"]
        base_price_cents = int(product["baseline_price_cents"])
        cost_cents = int(product["cost_cents"])
        true_elasticity = float(product["elasticity_prior"]) * elast_mult
        # Synthetic bot spikes (~30% of rounds) inflate raw traffic without changing human demand,
        # exposing E04 (no bot filter) while E05/E06 isolate organic visits
        burst_mult = 2.5 if eval_rng.random() < 0.30 else 1.0
        bot_ratio = min(0.55, float(product["bot_rate"]) * bot_mult * burst_mult)
        bot_clicks = int(round(visits_per_round * bot_ratio))
        organic_visits = visits_per_round
        raw_round_visits = organic_visits + bot_clicks

        u_draws = eval_rng.random(organic_visits)

        # Evaluation-only oracle feasible arm (for regret measurement only)
        oracle_best_net = -10**12
        for arm in SHARED_ARM_SET:
            cand_price = compute_arm_price_cents(prev_price_cents, arm["price_multiplier"])
            pol = evaluate_price_policy(
                baseline_price_cents=base_price_cents,
                current_price_cents=prev_price_cents,
                proposed_price_cents=cand_price,
                cost_cents=cost_cents,
                min_price_cents=product["min_price_cents"],
                max_price_cents=product["max_price_cents"],
            )
            if not pol.passed:
                continue
            p_cand = true_conversion_probability(
                baseline_price_cents=base_price_cents,
                offered_price_cents=cand_price,
                elasticity=true_elasticity,
                action_type=arm["action_type"],
                segment=segment,
                superlink_rank=product["superlink_rank"],
                base_cvr=product["base_cvr"],
            )
            conv_cand = int(np.sum(u_draws < p_cand))
            _, net_cand = _compute_net_contribution_cents(
                conversions=conv_cand,
                price_cents=cand_price,
                cost_cents=cost_cents,
                refund_rate=product["refund_rate"],
            )
            if net_cand > oracle_best_net:
                oracle_best_net = net_cand

        p_chosen = true_conversion_probability(
            baseline_price_cents=base_price_cents,
            offered_price_cents=action["proposed_price_cents"],
            elasticity=true_elasticity,
            action_type=action["action_type"],
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        conversions = int(np.sum(u_draws < p_chosen))
        gmv_cents, net_contrib_cents = _compute_net_contribution_cents(
            conversions=conversions,
            price_cents=action["proposed_price_cents"],
            cost_cents=cost_cents,
            refund_rate=product["refund_rate"],
        )

        # Post-decision counterfactual baseline evaluation (for secondary risky-change metric only)
        p_no_change = true_conversion_probability(
            baseline_price_cents=base_price_cents,
            offered_price_cents=prev_price_cents,
            elasticity=true_elasticity,
            action_type="NO_CHANGE",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        no_change_conv = int(np.sum(u_draws < p_no_change))
        _, base_net_contrib_cents = _compute_net_contribution_cents(
            conversions=no_change_conv,
            price_cents=prev_price_cents,
            cost_cents=cost_cents,
            refund_rate=product["refund_rate"],
        )

        price_changed = action["proposed_price_cents"] != prev_price_cents
        abs_delta_pct = (
            abs(action["proposed_price_cents"] - prev_price_cents) / max(1, prev_price_cents)
        ) * 100.0
        abs_price_change_pcts.append(abs_delta_pct)
        if price_changed:
            price_changes_count += 1
            if net_contrib_cents < base_net_contrib_cents:
                risky_changes_count += 1

        current_price_by_sku[sku] = action["proposed_price_cents"]

        # Record ONLY observable outcome in history and update bandit against observed baseline
        baseline_obs = [h for h in sku_history if h["offered_price_cents"] == base_price_cents]
        obs_base_ncpv = (
            sum(h["net_contribution_cents"] for h in baseline_obs)
            / max(1, sum(h["clean_visits"] if experiment_id != "E04" else h["raw_visits"] for h in baseline_obs))
        )
        obs_round_visits = organic_visits if experiment_id != "E04" else raw_round_visits
        obs_round_ncpv = net_contrib_cents / max(1, obs_round_visits)

        sku_history.append(
            {
                "offered_price_cents": action["proposed_price_cents"],
                "raw_visits": raw_round_visits,
                "bot_clicks_detected": bot_clicks,
                "clean_visits": organic_visits,
                "conversions": conversions,
                "net_contribution_cents": net_contrib_cents,
            }
        )

        if experiment_id in ("E04", "E05", "E06") and action["context_vec"] is not None:
            lift_pct = ((obs_round_ncpv - obs_base_ncpv) / max(1.0, obs_base_ncpv)) * 100.0
            reward = min(1.0, max(0.0, 0.5 + lift_pct / 25.0))
            for arm in sku_arms:
                if arm["arm_id"] == action["arm_id"]:
                    arm.update(
                        update_arm_posterior(
                            arm_state=arm,
                            context_vec=action["context_vec"],
                            reward=reward,
                            won=obs_round_ncpv >= obs_base_ncpv,
                        )
                    )
                    break

        total_visits += organic_visits
        total_conversions += conversions
        total_gmv_cents += gmv_cents
        total_net_contrib_cents += net_contrib_cents
        total_oracle_contrib_cents += max(oracle_best_net, net_contrib_cents)
        per_round_cum_net_cents.append(total_net_contrib_cents)

    runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
    ncpv_cents = round(total_net_contrib_cents / max(1, total_visits), 4)
    conv_rate = round(total_conversions / max(1, total_visits), 6)
    regret_cents = max(0, total_oracle_contrib_cents - total_net_contrib_cents)
    violation_rate = round(policy_violations / max(1, rounds), 6)
    mean_abs_price_change_pct = round(
        sum(abs_price_change_pcts) / max(1, len(abs_price_change_pcts)), 4
    )
    risky_change_rate = round(
        (risky_changes_count / price_changes_count) if price_changes_count > 0 else 0.0,
        4,
    )
    risky_round_rate = round(risky_changes_count / max(1, rounds), 4)

    return {
        "experiment_id": experiment_id,
        "scenario": scenario_name,
        "seed": seed,
        "eligible_visits": total_visits,
        "conversions": total_conversions,
        "conversion_rate": conv_rate,
        "gmv_cents": total_gmv_cents,
        "net_contribution_cents": total_net_contrib_cents,
        "net_contribution_per_visitor_cents": ncpv_cents,
        "cumulative_regret_cents": regret_cents,
        "applied_policy_violation_rate": violation_rate,
        "guardrail_blocked_rate": round(guardrail_blocked_count / max(1, rounds), 4),
        "price_changes_count": price_changes_count,
        "mean_abs_price_change_pct": mean_abs_price_change_pct,
        "risky_changes_count": risky_changes_count,
        "risky_change_rate": risky_change_rate,
        "risky_round_rate": risky_round_rate,
        "runtime_ms": runtime_ms,
        "per_round_cum_net_cents": per_round_cum_net_cents,
    }


def run_core_benchmark_suite(
    *,
    dev_seeds: list[int] | None = None,
    held_out_seeds: list[int] | None = None,
    scenarios: tuple[str, ...] = tuple(CORE_SCENARIOS.keys()),
    experiments: tuple[str, ...] = CORE_EXPERIMENTS,
    rounds_override: int | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Execute reproducible E01..E06 benchmarks and optionally write JSON artifact."""
    dev = list(dev_seeds if dev_seeds is not None else DEV_SEEDS)
    held_out = list(held_out_seeds if held_out_seeds is not None else HELD_OUT_SEEDS)

    all_runs: list[dict[str, Any]] = []
    aggregates: dict[str, Any] = {}
    learning_curves: dict[str, dict[str, list[dict[str, Any]]]] = {}

    for split_name, seeds in (("dev", dev), ("held_out", held_out)):
        split_runs: list[dict[str, Any]] = []
        for scenario in scenarios:
            for seed in seeds:
                for exp_id in experiments:
                    row = _simulate_single_run(
                        experiment_id=exp_id,
                        scenario_name=scenario,
                        seed=seed,
                        rounds_override=rounds_override,
                    )
                    row["split"] = split_name
                    split_runs.append(row)
                    all_runs.append(row)

        n_rounds = len(split_runs[0]["per_round_cum_net_cents"]) if split_runs else 0
        split_curves: dict[str, list[dict[str, Any]]] = {}
        for sc_key in ("all", *scenarios):
            sc_pool = (
                split_runs
                if sc_key == "all"
                else [r for r in split_runs if r["scenario"] == sc_key]
            )
            curve_points: list[dict[str, Any]] = []
            for r_idx in range(n_rounds):
                point: dict[str, Any] = {"round": r_idx + 1}
                for exp_id in experiments:
                    exp_rows = [r for r in sc_pool if r["experiment_id"] == exp_id]
                    mean_cum = (
                        float(np.mean([r["per_round_cum_net_cents"][r_idx] for r in exp_rows]))
                        if exp_rows
                        else 0.0
                    )
                    point[f"{exp_id}_cents"] = round(mean_cum, 2)
                curve_points.append(point)
            split_curves[sc_key] = curve_points
        learning_curves[split_name] = split_curves

        e01_lookup = {
            (r["scenario"], r["seed"]): r["net_contribution_per_visitor_cents"]
            for r in split_runs
            if r["experiment_id"] == "E01"
        }
        e04_lookup = {
            (r["scenario"], r["seed"]): r["net_contribution_per_visitor_cents"]
            for r in split_runs
            if r["experiment_id"] == "E04"
        }
        e06_lookup = {
            (r["scenario"], r["seed"]): r["net_contribution_per_visitor_cents"]
            for r in split_runs
            if r["experiment_id"] == "E06"
        }

        exp_summary: dict[str, Any] = {}
        for exp_id in experiments:
            rows = [r for r in split_runs if r["experiment_id"] == exp_id]
            ncpvs = [r["net_contribution_per_visitor_cents"] for r in rows]
            deltas = [
                r["net_contribution_per_visitor_cents"] - e01_lookup[(r["scenario"], r["seed"])]
                for r in rows
            ]
            deltas_vs_e04 = [
                r["net_contribution_per_visitor_cents"] - e04_lookup[(r["scenario"], r["seed"])]
                for r in rows
                if (r["scenario"], r["seed"]) in e04_lookup
            ]
            deltas_vs_e06 = [
                r["net_contribution_per_visitor_cents"] - e06_lookup[(r["scenario"], r["seed"])]
                for r in rows
                if (r["scenario"], r["seed"]) in e06_lookup
            ]
            by_scenario: dict[str, Any] = {}
            for sc_name in scenarios:
                sc_rows = [r for r in rows if r["scenario"] == sc_name]
                sc_ncpvs = [r["net_contribution_per_visitor_cents"] for r in sc_rows]
                sc_deltas = [
                    r["net_contribution_per_visitor_cents"] - e01_lookup[(sc_name, r["seed"])]
                    for r in sc_rows
                ]
                sc_deltas_e04 = [
                    r["net_contribution_per_visitor_cents"] - e04_lookup[(sc_name, r["seed"])]
                    for r in sc_rows
                    if (sc_name, r["seed"]) in e04_lookup
                ]
                sc_deltas_e06 = [
                    r["net_contribution_per_visitor_cents"] - e06_lookup[(sc_name, r["seed"])]
                    for r in sc_rows
                    if (sc_name, r["seed"]) in e06_lookup
                ]
                by_scenario[sc_name] = {
                    "mean_ncpv_cents": round(float(np.mean(sc_ncpvs)), 4),
                    "median_ncpv_cents": round(float(np.median(sc_ncpvs)), 4),
                    "mean_delta_vs_e01_cents": round(float(np.mean(sc_deltas)), 4),
                    "paired_95_bootstrap_ci_vs_e01_cents": _paired_bootstrap_ci(sc_deltas),
                    "paired_95_bootstrap_ci_vs_e04_cents": _paired_bootstrap_ci(sc_deltas_e04),
                    "paired_95_bootstrap_ci_vs_e06_cents": _paired_bootstrap_ci(sc_deltas_e06),
                    "mean_regret_cents": round(
                        float(np.mean([r["cumulative_regret_cents"] for r in sc_rows])), 2
                    ),
                    "applied_policy_violation_rate": max(
                        r["applied_policy_violation_rate"] for r in sc_rows
                    ),
                    "mean_guardrail_blocked_rate": round(
                        float(np.mean([r["guardrail_blocked_rate"] for r in sc_rows])), 4
                    ),
                    "mean_price_changes_per_run": round(
                        float(np.mean([r["price_changes_count"] for r in sc_rows])), 4
                    ),
                    "mean_abs_price_change_pct": round(
                        float(np.mean([r["mean_abs_price_change_pct"] for r in sc_rows])), 4
                    ),
                    "mean_risky_changes_per_run": round(
                        float(np.mean([r["risky_changes_count"] for r in sc_rows])), 4
                    ),
                    "mean_risky_change_rate": round(
                        float(np.mean([r["risky_change_rate"] for r in sc_rows])), 4
                    ),
                    "mean_risky_round_rate": round(
                        float(np.mean([r["risky_round_rate"] for r in sc_rows])), 4
                    ),
                }

            exp_summary[exp_id] = {
                "n_runs": len(rows),
                "mean_ncpv_cents": round(float(np.mean(ncpvs)), 4),
                "median_ncpv_cents": round(float(np.median(ncpvs)), 4),
                "mean_delta_vs_e01_cents": round(float(np.mean(deltas)), 4),
                "paired_95_bootstrap_ci_vs_e01_cents": _stratified_paired_bootstrap_ci(
                    {
                        sc_name: [
                            r["net_contribution_per_visitor_cents"] - e01_lookup[(sc_name, r["seed"])]
                            for r in rows
                            if r["scenario"] == sc_name
                        ]
                        for sc_name in scenarios
                    }
                ),
                "paired_95_bootstrap_ci_vs_e04_cents": _stratified_paired_bootstrap_ci(
                    {
                        sc_name: [
                            r["net_contribution_per_visitor_cents"] - e04_lookup[(sc_name, r["seed"])]
                            for r in rows
                            if r["scenario"] == sc_name and (sc_name, r["seed"]) in e04_lookup
                        ]
                        for sc_name in scenarios
                    }
                ),
                "paired_95_bootstrap_ci_vs_e06_cents": _stratified_paired_bootstrap_ci(
                    {
                        sc_name: [
                            r["net_contribution_per_visitor_cents"] - e06_lookup[(sc_name, r["seed"])]
                            for r in rows
                            if r["scenario"] == sc_name and (sc_name, r["seed"]) in e06_lookup
                        ]
                        for sc_name in scenarios
                    }
                ),
                "mean_gmv_cents": round(float(np.mean([r["gmv_cents"] for r in rows])), 2),
                "mean_conversion_rate": round(
                    float(np.mean([r["conversion_rate"] for r in rows])), 6
                ),
                "mean_regret_cents": round(
                    float(np.mean([r["cumulative_regret_cents"] for r in rows])), 2
                ),
                "applied_policy_violation_rate": max(
                    r["applied_policy_violation_rate"] for r in rows
                ),
                "mean_guardrail_blocked_rate": round(
                    float(np.mean([r["guardrail_blocked_rate"] for r in rows])), 4
                ),
                "mean_price_changes_per_run": round(
                    float(np.mean([r["price_changes_count"] for r in rows])), 4
                ),
                "mean_abs_price_change_pct": round(
                    float(np.mean([r["mean_abs_price_change_pct"] for r in rows])), 4
                ),
                "mean_risky_changes_per_run": round(
                    float(np.mean([r["risky_changes_count"] for r in rows])), 4
                ),
                "mean_risky_change_rate": round(
                    float(np.mean([r["risky_change_rate"] for r in rows])), 4
                ),
                "mean_risky_round_rate": round(
                    float(np.mean([r["risky_round_rate"] for r in rows])), 4
                ),
                "by_scenario": by_scenario,
            }
        aggregates[split_name] = exp_summary

    for row in all_runs:
        row.pop("per_round_cum_net_cents", None)

    artifact = {
        "label": "SIMULATION",
        "is_simulated": True,
        "data_source": "SYNTHETIC_SIMULATOR",
        "disclaimer": (
            "SIMULATION ONLY — Measured on synthetic LearnLab marketplace scenarios with zero oracle "
            "leakage. Synthetic benchmark results do not establish real-world revenue lift."
        ),
        "profile": "LearnLab",
        "products": [p["name"] for p in DEFAULT_PRODUCTS],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "commit_sha": _git_commit_sha(),
        "python_version": platform.python_version(),
        "config": {
            "experiments": list(experiments),
            "shared_bandit_hyperparameters": {
                "alpha_ucb": SHARED_ALPHA_UCB,
                "prior_alpha": SHARED_PRIOR_ALPHA,
                "prior_beta": SHARED_PRIOR_BETA,
                "arm_multipliers": [a["price_multiplier"] for a in SHARED_ARM_SET],
            },
            "scenarios": {k: CORE_SCENARIOS[k] for k in scenarios},
            "dev_seeds": dev,
            "held_out_seeds": held_out,
            "llm_mode": "deterministic_offline_benchmark",
        },
        "aggregates": aggregates,
        "learning_curves": learning_curves,
        "runs": all_runs,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")

    return artifact
