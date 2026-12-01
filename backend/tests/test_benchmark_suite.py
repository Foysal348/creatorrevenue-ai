"""Tests for §10 / 02b #11-12 E01/E04/E05/E06 benchmark suite and SIMULATION artifact."""

import json
from pathlib import Path

from app.ml.benchmark_suite import DEV_SEEDS, HELD_OUT_SEEDS, run_core_benchmark_suite


def test_core_benchmark_suite_runs_all_experiments_scenarios_and_splits(tmp_path):
    out_file = tmp_path / "core_benchmark_test.json"
    artifact = run_core_benchmark_suite(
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
    assert set(loaded["config"]["experiments"]) == {"E01", "E04", "E05", "E06"}

    # 3 scenarios * 4 experiments * (5 dev + 20 held_out = 25 seeds) = 300 runs
    assert len(loaded["runs"]) == 300

    for split in ("dev", "held_out"):
        for exp_id in ("E01", "E04", "E05", "E06"):
            agg = loaded["aggregates"][split][exp_id]
            assert agg["applied_policy_violation_rate"] == 0.0
            assert len(agg["paired_95_bootstrap_ci_vs_e01_cents"]) == 2


def test_benchmarks_artifact_file_exists_and_endpoint_serves_simulation(test_client):
    repo_root = Path(__file__).resolve().parents[2]
    artifact_path = repo_root / "benchmarks" / "results" / "core_benchmark_latest.json"
    assert artifact_path.exists()

    client, _ = test_client
    resp = client.get("/api/v1/benchmarks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["label"] == "SIMULATION"
    assert data["is_simulated"] is True
    assert set(data["aggregates"]["held_out"].keys()) == {"E01", "E04", "E05", "E06"}
