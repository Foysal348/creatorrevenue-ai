"""CORE §10 / 02b #11-12 Reproducible Benchmark Suite: E01, E04, E05, E06 across 3 scenarios."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import subprocess
import time
from typing import Any

import numpy as np

from app.ml.bandit import (
    DEFAULT_BANDIT_ARMS,
    build_context_vector,
    estimate_price_elasticity,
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

CORE_EXPERIMENTS = ("E01", "E04", "E05", "E06")
CORE_SCENARIOS: dict[str, dict[str, Any]] = {
    "normal": {
        "visits_per_round": 1000,
        "rounds_per_run": 12,
        "elasticity_multiplier": 1.0,
        "bot_noise_multiplier": 1.0,
    },
    "low-data": {
        "visits_per_round": 220,
        "rounds_per_run": 12,
        "elasticity_multiplier": 1.0,
        "bot_noise_multiplier": 1.25,
    },
    "high-elasticity": {
        "visits_per_round": 1000,
        "rounds_per_run": 12,
        "elasticity_multiplier": 1.55,
        "bot_noise_multiplier": 1.0,
    },
}

DEV_SEEDS = [1, 2, 3, 4, 5]
HELD_OUT_SEEDS = list(range(101, 121))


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


def _simulate_single_run(
    *,
    experiment_id: str,
    scenario_name: str,
    seed: int,
    rounds_override: int | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    sc = CORE_SCENARIOS[scenario_name]
    visits_per_round = int(sc["visits_per_round"])
    rounds = int(rounds_override or sc["rounds_per_run"])
    elast_mult = float(sc["elasticity_multiplier"])
    bot_mult = float(sc["bot_noise_multiplier"])

    # Common random numbers across variants for the same (scenario, seed, round)
    rng = np.random.default_rng(seed * 1000 + sum(ord(c) for c in scenario_name))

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

    total_visits = 0
    total_conversions = 0
    total_gmv_cents = 0
    total_net_contrib_cents = 0
    total_oracle_contrib_cents = 0
    policy_violations = 0

    for round_idx in range(1, rounds + 1):
        product = DEFAULT_PRODUCTS[(round_idx - 1) % len(DEFAULT_PRODUCTS)]
        segment = product["top_segment"]
        base_price_cents = int(product["baseline_price_cents"])
        cost_cents = int(product["cost_cents"])
        true_elasticity = float(product["elasticity_prior"]) * elast_mult
        bot_ratio = min(0.45, float(product["bot_rate"]) * bot_mult)
        organic_visits = max(20, int(round(visits_per_round * (1.0 - bot_ratio))))

        # Shared uniform draw per visitor for exact common random numbers across arms
        u_draws = rng.random(organic_visits)

        # Evaluate oracle feasible net contribution (evaluation-only regret reference)
        oracle_best_net = -10**12
        for arm in DEFAULT_BANDIT_ARMS:
            cand_price = compute_arm_price_cents(base_price_cents, arm["price_multiplier"])
            pol = evaluate_price_policy(
                baseline_price_cents=base_price_cents,
                current_price_cents=base_price_cents,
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

        # Choose arm according to experiment definition E01 / E04 / E05 / E06
        if experiment_id == "E01":
            chosen_arm_id = "no_change"
            chosen_action_type = "NO_CHANGE"
            chosen_price_cents = base_price_cents
        else:
            # E04 has no audience bot filter (sees inflated raw clicks -> diluted observed CVR)
            observed_cvr = (
                product["base_cvr"] * (1.0 - bot_ratio)
                if experiment_id == "E04"
                else product["base_cvr"]
            )
            observed_bot = 0.0 if experiment_id == "E04" else bot_ratio
            prior_est = (
                product["elasticity_prior"]
                if experiment_id == "E04"
                else estimate_price_elasticity(
                    base_price_cents,
                    product["elasticity_prior"] * (1.0 if experiment_id == "E06" else elast_mult * 0.9),
                    seed=seed + round_idx,
                )
            )
            rec = score_and_select_arm(
                arm_rows=bandit_arms,
                current_price_cents=base_price_cents,
                baseline_price_cents=base_price_cents,
                bot_ratio=observed_bot,
                organic_cvr=observed_cvr,
                segment=segment,
                prior_elasticity=prior_est,
                seed=seed * 100 + round_idx,
                alpha_ucb=0.65 if experiment_id == "E04" else 0.35,
            )
            chosen_arm_id = rec.arm_id
            chosen_action_type = rec.action_type
            chosen_price_cents = rec.proposed_price_cents

            # E05 includes Verifier conservative check on low-data / low-confidence rounds
            if experiment_id == "E05":
                if organic_visits < 250 and rec.expected_rpv_lift_pct < 1.5:
                    chosen_arm_id = "no_change"
                    chosen_action_type = "NO_CHANGE"
                    chosen_price_cents = base_price_cents

            # Hard §06 deterministic policy ALWAYS stays ON for E04, E05, and E06
            pol_check = evaluate_price_policy(
                baseline_price_cents=base_price_cents,
                current_price_cents=base_price_cents,
                proposed_price_cents=chosen_price_cents,
                cost_cents=cost_cents,
                min_price_cents=product["min_price_cents"],
                max_price_cents=product["max_price_cents"],
            )
            if not pol_check.passed:
                policy_violations += 1
                chosen_arm_id = "no_change"
                chosen_action_type = "NO_CHANGE"
                chosen_price_cents = base_price_cents

        p_chosen = true_conversion_probability(
            baseline_price_cents=base_price_cents,
            offered_price_cents=chosen_price_cents,
            elasticity=true_elasticity,
            action_type=chosen_action_type,
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        conversions = int(np.sum(u_draws < p_chosen))
        gmv_cents, net_contrib_cents = _compute_net_contribution_cents(
            conversions=conversions,
            price_cents=chosen_price_cents,
            cost_cents=cost_cents,
            refund_rate=product["refund_rate"],
        )

        # Static baseline reference for bandit reward update
        p_base = true_conversion_probability(
            baseline_price_cents=base_price_cents,
            offered_price_cents=base_price_cents,
            elasticity=true_elasticity,
            action_type="NO_CHANGE",
            segment=segment,
            superlink_rank=product["superlink_rank"],
            base_cvr=product["base_cvr"],
        )
        base_conv = int(np.sum(u_draws < p_base))
        _, base_net = _compute_net_contribution_cents(
            conversions=base_conv,
            price_cents=base_price_cents,
            cost_cents=cost_cents,
            refund_rate=product["refund_rate"],
        )

        if experiment_id != "E01":
            lift_pct = ((net_contrib_cents - base_net) / max(1, base_net)) * 100.0
            reward = min(1.0, max(0.0, 0.5 + lift_pct / 40.0))
            ctx = build_context_vector(
                current_price_cents=base_price_cents,
                baseline_price_cents=base_price_cents,
                bot_ratio=bot_ratio,
                organic_cvr=product["base_cvr"],
                segment_sensitivity=SEGMENT_PROFILES[segment]["price_sensitivity"],
            )
            for arm in bandit_arms:
                if arm["arm_id"] == chosen_arm_id:
                    arm.update(
                        update_arm_posterior(
                            arm_state=arm,
                            context_vec=ctx,
                            reward=reward,
                            won=net_contrib_cents >= base_net,
                        )
                    )
                    break

        total_visits += organic_visits
        total_conversions += conversions
        total_gmv_cents += gmv_cents
        total_net_contrib_cents += net_contrib_cents
        total_oracle_contrib_cents += max(oracle_best_net, net_contrib_cents)

    runtime_ms = round((time.perf_counter() - t0) * 1000, 2)
    ncpv_cents = round(total_net_contrib_cents / max(1, total_visits), 4)
    conv_rate = round(total_conversions / max(1, total_visits), 6)
    regret_cents = max(0, total_oracle_contrib_cents - total_net_contrib_cents)
    violation_rate = round(policy_violations / max(1, rounds), 6)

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
        "runtime_ms": runtime_ms,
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
    """Execute §10 / 02b #11-12 CORE benchmarks and optionally write JSON artifact."""
    dev = list(dev_seeds if dev_seeds is not None else DEV_SEEDS)
    held_out = list(held_out_seeds if held_out_seeds is not None else HELD_OUT_SEEDS)

    all_runs: list[dict[str, Any]] = []
    aggregates: dict[str, Any] = {}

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

        # Aggregate across scenarios and overall per split
        e01_lookup = {
            (r["scenario"], r["seed"]): r["net_contribution_per_visitor_cents"]
            for r in split_runs
            if r["experiment_id"] == "E01"
        }

        exp_summary: dict[str, Any] = {}
        for exp_id in experiments:
            rows = [r for r in split_runs if r["experiment_id"] == exp_id]
            ncpvs = [r["net_contribution_per_visitor_cents"] for r in rows]
            deltas = [
                r["net_contribution_per_visitor_cents"] - e01_lookup[(r["scenario"], r["seed"])]
                for r in rows
            ]
            by_scenario: dict[str, Any] = {}
            for sc_name in scenarios:
                sc_rows = [r for r in rows if r["scenario"] == sc_name]
                sc_ncpvs = [r["net_contribution_per_visitor_cents"] for r in sc_rows]
                sc_deltas = [
                    r["net_contribution_per_visitor_cents"] - e01_lookup[(sc_name, r["seed"])]
                    for r in sc_rows
                ]
                by_scenario[sc_name] = {
                    "mean_ncpv_cents": round(float(np.mean(sc_ncpvs)), 4),
                    "median_ncpv_cents": round(float(np.median(sc_ncpvs)), 4),
                    "mean_delta_vs_e01_cents": round(float(np.mean(sc_deltas)), 4),
                    "paired_95_bootstrap_ci_vs_e01_cents": _paired_bootstrap_ci(sc_deltas),
                    "mean_regret_cents": round(float(np.mean([r["cumulative_regret_cents"] for r in sc_rows])), 2),
                    "applied_policy_violation_rate": max(r["applied_policy_violation_rate"] for r in sc_rows),
                }

            exp_summary[exp_id] = {
                "n_runs": len(rows),
                "mean_ncpv_cents": round(float(np.mean(ncpvs)), 4),
                "median_ncpv_cents": round(float(np.median(ncpvs)), 4),
                "mean_delta_vs_e01_cents": round(float(np.mean(deltas)), 4),
                "paired_95_bootstrap_ci_vs_e01_cents": _paired_bootstrap_ci(deltas),
                "mean_gmv_cents": round(float(np.mean([r["gmv_cents"] for r in rows])), 2),
                "mean_conversion_rate": round(float(np.mean([r["conversion_rate"] for r in rows])), 6),
                "mean_regret_cents": round(float(np.mean([r["cumulative_regret_cents"] for r in rows])), 2),
                "applied_policy_violation_rate": max(r["applied_policy_violation_rate"] for r in rows),
                "by_scenario": by_scenario,
            }
        aggregates[split_name] = exp_summary

    artifact = {
        "label": "SIMULATION",
        "is_simulated": True,
        "data_source": "SYNTHETIC_SIMULATOR",
        "disclaimer": (
            "SIMULATION ONLY — Measured on synthetic LearnLab marketplace scenarios. "
            "Synthetic benchmark results do not establish real-world revenue lift."
        ),
        "profile": "LearnLab",
        "products": [p["name"] for p in DEFAULT_PRODUCTS],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "commit_sha": _git_commit_sha(),
        "python_version": platform.python_version(),
        "config": {
            "experiments": list(experiments),
            "scenarios": {k: CORE_SCENARIOS[k] for k in scenarios},
            "dev_seeds": dev,
            "held_out_seeds": held_out,
            "llm_mode": "deterministic_offline_benchmark",
        },
        "aggregates": aggregates,
        "runs": all_runs,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")

    return artifact
