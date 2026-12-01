"""Tests for Scikit-learn elasticity, LinUCB/Thompson Sampling bandit, and benchmarks."""

from app.ml.bandit import estimate_price_elasticity, run_reproducible_benchmark


def test_price_elasticity_estimator_returns_negative_slope():
    elasticity = estimate_price_elasticity(baseline_price_cents=4900, prior_elasticity=-1.3, seed=42)
    assert -2.5 <= elasticity <= -0.4


def test_reproducible_benchmark_determinism_and_structure():
    run1 = run_reproducible_benchmark(rounds=20, seed=42)
    run2 = run_reproducible_benchmark(rounds=20, seed=42)

    assert run1["is_simulated"] is True
    assert run1["rounds"] == 20
    assert len(run1["series"]) == 20
    assert run1["summary"] == run2["summary"]
    assert run1["summary"]["creatorrevenue_ai_total_net_cents"] > 0
    assert run1["summary"]["static_baseline_total_net_cents"] > 0


def test_benchmark_endpoint(test_client):
    client, _ = test_client
    resp = client.post("/api/v1/benchmarks/run", json={"rounds": 15, "seed": 77})
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["is_simulated"] is True
    assert payload["rounds"] == 15
    assert "lift_vs_static_pct" in payload["summary"]
