"""Tests for Scikit-learn elasticity, LinUCB/Thompson Sampling bandit, and benchmarks."""

from app.ml.bandit import (
    DEFAULT_BANDIT_ARMS,
    estimate_price_elasticity,
    initial_linucb_matrices,
    run_reproducible_benchmark,
    score_and_select_arm,
)
from app.simulation.engine import run_ab_experiment


def test_ab_experiment_requires_p_below_005_to_declare_winner():
    res = run_ab_experiment(
        baseline_price_cents=2900,
        current_price_cents=2900,
        proposed_price_cents=2683,
        cost_cents=300,
        elasticity=-1.3,
        action_type="PRICE_CHANGE",
        segment="youtube_tech_learners",
        superlink_rank=1,
        base_cvr=0.038,
        visitors_per_arm=500,
        seed=42,
    )
    if res.p_value >= 0.05:
        assert res.winner == "inconclusive"
    else:
        assert res.winner in ("treatment", "control", "inconclusive")


def test_price_elasticity_estimator_uses_prior_then_observed_ridge_refit():
    # Fewer than 3 distinct observed prices -> deterministic clamped catalog prior (no random noise)
    e_prior_1 = estimate_price_elasticity(baseline_price_cents=4900, prior_elasticity=-1.3, seed=1)
    e_prior_2 = estimate_price_elasticity(baseline_price_cents=4900, prior_elasticity=-1.3, seed=99)
    assert e_prior_1 == e_prior_2 == -1.3

    # >= 3 distinct observed prices -> Ridge refits slope from actual history
    observed = [
        {"offered_price_cents": 4165, "clean_visits": 500, "conversions": 28},
        {"offered_price_cents": 4900, "clean_visits": 500, "conversions": 18},
        {"offered_price_cents": 5635, "clean_visits": 500, "conversions": 11},
    ]
    e_fitted = estimate_price_elasticity(
        baseline_price_cents=4900,
        prior_elasticity=-1.3,
        observed_history=observed,
    )
    assert -2.5 <= e_fitted <= -0.4
    assert e_fitted != -1.3


def test_score_and_select_arm_returns_ranked_candidates_including_no_change():
    arms = []
    for arm in DEFAULT_BANDIT_ARMS:
        a_mat, b_vec = initial_linucb_matrices()
        arms.append(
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
    rec = score_and_select_arm(
        arm_rows=arms,
        current_price_cents=4900,
        baseline_price_cents=4900,
        bot_ratio=0.15,
        organic_cvr=0.034,
        segment="x_ai_builders",
        prior_elasticity=-1.15,
    )
    assert rec.elasticity_source == "catalog_prior"
    assert len(rec.candidates) == len(DEFAULT_BANDIT_ARMS)
    assert any(c["arm_id"] == "no_change" for c in rec.candidates)
    assert sum(1 for c in rec.candidates if c["selected"]) == 1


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


def test_true_conversion_probability_has_no_free_price_change_bonus():
    from app.simulation.engine import true_conversion_probability

    p_hold = true_conversion_probability(
        baseline_price_cents=2900,
        offered_price_cents=2900,
        elasticity=-1.3,
        action_type="NO_CHANGE",
        segment="youtube_tech_learners",
        superlink_rank=1,
        base_cvr=0.038,
    )
    p_change_same = true_conversion_probability(
        baseline_price_cents=2900,
        offered_price_cents=2900,
        elasticity=-1.3,
        action_type="PRICE_CHANGE",
        segment="youtube_tech_learners",
        superlink_rank=1,
        base_cvr=0.038,
    )
    assert p_hold == p_change_same


def test_ab_experiment_uses_net_contribution_welch_test():
    # +15% price hike where conversion drops vs control -> still evaluated on net contribution
    res = run_ab_experiment(
        baseline_price_cents=2900,
        current_price_cents=2900,
        proposed_price_cents=3335,
        cost_cents=300,
        elasticity=-0.6,
        action_type="PRICE_CHANGE",
        segment="linkedin_indie_founders",
        superlink_rank=3,
        base_cvr=0.04,
        visitors_per_arm=800,
        seed=11,
    )
    assert 0.0001 <= res.p_value <= 1.0
    if res.p_value >= 0.05:
        assert res.winner == "inconclusive"


def test_ridge_elasticity_keeps_zero_conversion_rounds():
    observed = [
        {"offered_price_cents": 2465, "clean_visits": 200, "conversions": 12},
        {"offered_price_cents": 2900, "clean_visits": 200, "conversions": 8},
        {"offered_price_cents": 3335, "clean_visits": 200, "conversions": 0},
    ]
    slope = estimate_price_elasticity(
        baseline_price_cents=2900,
        prior_elasticity=-1.0,
        observed_history=observed,
    )
    # Zero-conversion round at highest price pulls elasticity steeper (more negative) than prior
    assert slope < -1.0


def test_update_arm_posterior_fractional_bernoulli_and_no_double_sensitivity():
    import math
    from app.ml.bandit import (
        _coerce_linucb_state,
        build_context_vector,
        update_arm_posterior,
    )

    a_mat, b_vec = initial_linucb_matrices()
    arm_state = {
        "alpha": 2.0,
        "beta": 2.0,
        "pulls": 0,
        "total_reward": 0.0,
        "linucb_a": a_mat,
        "linucb_b": b_vec,
    }
    ctx = build_context_vector(
        current_price_cents=2900,
        baseline_price_cents=2900,
        bot_ratio=0.1,
        organic_cvr=0.038,
        segment_sensitivity=1.1,
        prior_elasticity=-1.3,
    )
    updated = update_arm_posterior(arm_state=arm_state, context_vec=ctx, reward=0.65, won=False)
    assert updated["alpha"] == 2.65
    assert updated["beta"] == 2.35
    assert updated["pulls"] == 1
    assert len(updated["linucb_b"]) == 5
    coerced_a, coerced_b = _coerce_linucb_state([[1.0] * 4] * 4, [0.5] * 4)
    assert coerced_a.shape == (5, 5)
    assert coerced_b.shape == (5,)

    arms = [
        {
            **arm,
            "alpha": 2.0,
            "beta": 2.0,
            "pulls": 0,
            "total_reward": 0.0,
            "linucb_a": a_mat,
            "linucb_b": b_vec,
        }
        for arm in DEFAULT_BANDIT_ARMS
    ]
    # Exact log-log slope of -1.0 across 3 distinct prices (with youtube_tech_learners sens=1.1)
    # Without double-counting sensitivity, expected lift for +15% uses slope ~ -1.0 rather than (-1.0 * 1.1)
    observed = [
        {"offered_price_cents": 2465, "clean_visits": 5000, "conversions": 223},
        {"offered_price_cents": 2900, "clean_visits": 5000, "conversions": 190},
        {"offered_price_cents": 3335, "clean_visits": 5000, "conversions": 165},
    ]
    rec = score_and_select_arm(
        arm_rows=arms,
        current_price_cents=2900,
        baseline_price_cents=2900,
        bot_ratio=0.1,
        organic_cvr=0.038,
        segment="youtube_tech_learners",
        prior_elasticity=-1.0,
        cost_cents=300,
        observed_history=observed,
    )
    assert rec.elasticity_source == "observed_ridge_refit"
    plus_15 = next(c for c in rec.candidates if c["arm_id"] == "price_plus_15")
    expected_cvr_ratio = (3335 / 2900) ** rec.estimated_elasticity
    curr_net = 2900 - 290 - 58 - 300
    prop_net = 3335 - 334 - 67 - 300
    expected_lift = round(((prop_net / curr_net) * expected_cvr_ratio - 1.0) * 100.0, 2)
    assert math.isclose(plus_15["expected_rpv_lift_pct"], expected_lift, abs_tol=0.05)
