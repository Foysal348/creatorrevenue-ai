"""Tests for reproducible E01..E06 benchmark suite, zero oracle leakage, and shared hyperparameters."""

import json
from pathlib import Path

import pytest

from app.ml.benchmark_suite import (
    DEV_SEEDS,
    EXPERIMENT_BANDIT_HYPERPARAMS,
    HELD_OUT_SEEDS,
    SHARED_ALPHA_UCB,
    SHARED_ARM_SET,
    SHARED_PRIOR_ALPHA,
    SHARED_PRIOR_BETA,
    GuardedProductView,
    GuardedScenarioView,
    OracleLeakageError,
    run_core_benchmark_suite,
    select_experiment_action,
)
from app.ml.bandit import initial_linucb_matrices
from app.simulation.engine import DEFAULT_PRODUCTS


def test_experiments_cannot_access_hidden_scenario_or_ground_truth_fields():
    """Trap test: any optimizer access to hidden scenario/product fields must raise OracleLeakageError."""
    trap_scenario = GuardedScenarioView(
        {
            "visits_per_round": 500,
            "rounds_per_run": 12,
            "elasticity_multiplier": 1.55,
            "bot_noise_multiplier": 1.25,
        }
    )
    trap_product = GuardedProductView(DEFAULT_PRODUCTS[0])

    # Prove the trap itself triggers on hidden fields
    with pytest.raises(OracleLeakageError):
        _ = trap_scenario["elasticity_multiplier"]
    with pytest.raises(OracleLeakageError):
        _ = trap_scenario.bot_noise_multiplier
    with pytest.raises(OracleLeakageError):
        _ = trap_product["base_cvr"]
    with pytest.raises(OracleLeakageError):
        _ = trap_product["bot_rate"]

    arms = []
    for arm in SHARED_ARM_SET:
        a_mat, b_vec = initial_linucb_matrices()
        arms.append(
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

    history = [
        {
            "offered_price_cents": 2900,
            "raw_visits": 500,
            "bot_clicks_detected": 30,
            "clean_visits": 470,
            "conversions": 18,
            "net_contribution_cents": 41000,
        }
    ]

    for exp_id in ("E01", "E02", "E03", "E04", "E05", "E06"):
        action = select_experiment_action(
            experiment_id=exp_id,
            scenario_view=trap_scenario,
            product_view=trap_product,
            bandit_arms=arms,
            sku_history=history,
            seed=7,
            round_idx=1,
        )
        assert action["policy_violation"] is False
        assert action["proposed_price_cents"] > 0


def test_bandit_hyperparameters_identical_across_e04_e05_e06():
    for exp_id in ("E04", "E05", "E06"):
        cfg = EXPERIMENT_BANDIT_HYPERPARAMS[exp_id]
        assert cfg["alpha_ucb"] == SHARED_ALPHA_UCB
        assert cfg["prior_alpha"] == SHARED_PRIOR_ALPHA
        assert cfg["prior_beta"] == SHARED_PRIOR_BETA
        assert cfg["arm_set"] == SHARED_ARM_SET


def test_core_benchmark_suite_runs_all_experiments_scenarios_and_splits(tmp_path):
    out_file = tmp_path / "core_benchmark_test.json"
    run_core_benchmark_suite(
        rounds_override=4,
        output_path=out_file,
    )

    assert out_file.exists()
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["label"] == "SIMULATION"
    assert loaded["is_simulated"] is True
    assert loaded["profile"] == "LearnLab"
    assert loaded["config"]["dev_seeds"] == DEV_SEEDS
    assert loaded["config"]["held_out_seeds"] == HELD_OUT_SEEDS
    assert set(loaded["config"]["scenarios"].keys()) == {"normal", "low-data", "high-elasticity"}
    assert set(loaded["config"]["experiments"]) == {"E01", "E02", "E03", "E04", "E05", "E06"}
    assert len(loaded["runs"]) == 450

    for split in ("dev", "held_out"):
        for exp_id in ("E01", "E02", "E03", "E04", "E05", "E06"):
            agg = loaded["aggregates"][split][exp_id]
            assert agg["applied_policy_violation_rate"] == 0.0
            assert len(agg["paired_95_bootstrap_ci_vs_e01_cents"]) == 2
            assert len(agg["paired_95_bootstrap_ci_vs_e04_cents"]) == 2
            assert len(agg["paired_95_bootstrap_ci_vs_e06_cents"]) == 2
            assert "mean_price_changes_per_run" in agg
            assert "mean_abs_price_change_pct" in agg
            assert "mean_risky_change_rate" in agg
            assert "mean_risky_round_rate" in agg
            assert "mean_risky_change_rate" in agg["by_scenario"]["low-data"]
            assert "mean_price_changes_per_run" in agg["by_scenario"]["low-data"]

    assert loaded["aggregates"]["held_out"]["E01"]["mean_price_changes_per_run"] == 0.0
    assert loaded["aggregates"]["held_out"]["E01"]["mean_abs_price_change_pct"] == 0.0
    assert loaded["aggregates"]["held_out"]["E01"]["mean_risky_change_rate"] == 0.0

    for split in ("dev", "held_out"):
        assert "all" in loaded["learning_curves"][split]
        assert len(loaded["learning_curves"][split]["all"]) == 4
        assert "E05_cents" in loaded["learning_curves"][split]["low-data"][0]


def test_benchmarks_artifact_file_exists_and_endpoint_serves_simulation(test_client):
    repo_root = Path(__file__).resolve().parents[2]
    artifact_path = repo_root / "benchmarks" / "results" / "core_benchmark_latest.json"
    bundled_path = repo_root / "backend" / "app" / "data" / "core_benchmark_latest.json"
    assert artifact_path.exists()
    assert bundled_path.exists()

    client, _ = test_client
    resp = client.get("/api/v1/benchmarks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["label"] == "SIMULATION"
    assert data["is_simulated"] is True
    assert set(data["aggregates"]["held_out"].keys()) == {"E01", "E02", "E03", "E04", "E05", "E06"}


def test_bundled_benchmark_fallback_works_when_repo_root_absent(test_client, monkeypatch):
    import app.api.routes as routes_mod

    bundled_path = Path(routes_mod.__file__).resolve().parents[1] / "data" / "core_benchmark_latest.json"
    assert bundled_path.is_file()

    # Simulate Docker /app/app/api/routes.py where parents[3] lacks benchmarks/results/
    monkeypatch.setattr(routes_mod, "_resolve_benchmark_artifact_path", lambda: bundled_path)
    client, _ = test_client
    resp = client.get("/api/v1/benchmarks")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["label"] == "SIMULATION"
    assert set(payload["aggregates"]["held_out"].keys()) == {"E01", "E02", "E03", "E04", "E05", "E06"}
