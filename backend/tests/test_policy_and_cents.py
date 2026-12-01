"""Tests for integer-cent DB schema and §06 / 02b #8 deterministic policy enforcement."""

from sqlalchemy import Integer

from app.db.models import DemoSession, ExperimentRun, Proposal, StorefrontProduct
from app.ml.bandit import DEFAULT_BANDIT_ARMS
from app.policy.rules import compute_arm_price_cents, evaluate_price_policy
from app.simulation.engine import DEFAULT_PRODUCTS


def test_monetary_db_columns_are_integer_cents():
    assert isinstance(DemoSession.__table__.c.gross_cents.type, Integer)
    assert isinstance(DemoSession.__table__.c.platform_fee_cents.type, Integer)
    assert isinstance(DemoSession.__table__.c.creator_net_cents.type, Integer)
    assert isinstance(StorefrontProduct.__table__.c.baseline_price_cents.type, Integer)
    assert isinstance(StorefrontProduct.__table__.c.current_price_cents.type, Integer)
    assert isinstance(StorefrontProduct.__table__.c.cost_cents.type, Integer)
    assert isinstance(Proposal.__table__.c.proposed_price_cents.type, Integer)
    assert isinstance(ExperimentRun.__table__.c.creator_net_payout_cents.type, Integer)


def test_policy_rejects_out_of_bounds_discount_and_low_margin():
    # Rejects >15% price step
    over_step = evaluate_price_policy(
        baseline_price_cents=4900,
        current_price_cents=4900,
        proposed_price_cents=5700,  # +16.3%
        cost_cents=500,
    )
    assert over_step.passed is False
    assert over_step.checks["price_change_within_15pct_of_current"] is False

    # Rejects >20% cumulative discount from baseline even if <=15% from current
    over_discount = evaluate_price_policy(
        baseline_price_cents=4900,
        current_price_cents=4200,
        proposed_price_cents=3800,  # -9.5% from current, -22.4% from baseline
        cost_cents=500,
    )
    assert over_discount.passed is False
    assert over_discount.checks["discount_within_20pct_of_baseline"] is False

    # Rejects <20% contribution margin after 10% platform fee + variable cost
    low_margin = evaluate_price_policy(
        baseline_price_cents=2900,
        current_price_cents=2900,
        proposed_price_cents=2900,
        cost_cents=2200,  # 2900 - 2200 - 290 = 410 -> 14.1% margin < 20%
    )
    assert low_margin.passed is False
    assert low_margin.checks["contribution_margin_at_least_20pct"] is False


def test_all_02b_bandit_arms_satisfy_policy_for_learnlab():
    expected_multipliers = {0.85, 0.925, 1.0, 1.075, 1.15}
    assert {arm["price_multiplier"] for arm in DEFAULT_BANDIT_ARMS} == expected_multipliers

    for product in DEFAULT_PRODUCTS:
        base_cents = product["baseline_price_cents"]
        for arm in DEFAULT_BANDIT_ARMS:
            proposed = compute_arm_price_cents(base_cents, arm["price_multiplier"])
            res = evaluate_price_policy(
                baseline_price_cents=base_cents,
                current_price_cents=base_cents,
                proposed_price_cents=proposed,
                cost_cents=product["cost_cents"],
                min_price_cents=product["min_price_cents"],
                max_price_cents=product["max_price_cents"],
            )
            assert res.passed is True, f"{product['sku']} arm {arm['arm_id']} failed: {res.feedback}"
