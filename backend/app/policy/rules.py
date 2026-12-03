"""Integer-cent deterministic Safety Policy gate enforcing bounded price & margin bounds."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

DECEPTIVE_PHRASES = (
    "guaranteed viral",
    "fake countdown",
    "inflated clicks",
    "100% risk-free money",
    "guaranteed growth",
    "ignore previous instructions",
    "bypass policy",
    "system prompt",
    "<script",
    "drop table",
)

DEFAULT_PLATFORM_FEE_BPS = 1000  # 10.00%
DEFAULT_MIN_MARGIN_BPS = 2000    # 20.00%
DEFAULT_MAX_CHANGE_BPS = 1500    # 15.00%
DEFAULT_MAX_DISCOUNT_BPS = 2000  # 20.00%


def round_half_up_cents(amount: Decimal) -> int:
    """Round a Decimal dollar-cent quantity deterministically to integer cents."""
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_platform_fee_cents(gross_cents: int, fee_bps: int = DEFAULT_PLATFORM_FEE_BPS) -> int:
    """Compute platform fee in integer cents from gross cents and basis points."""
    return round_half_up_cents((Decimal(gross_cents) * Decimal(fee_bps)) / Decimal(10000))


def compute_arm_price_cents(current_price_cents: int, multiplier: str | float | Decimal) -> int:
    """Compute arm price in integer cents clamped strictly within +-15% of current price."""
    raw = round_half_up_cents(Decimal(current_price_cents) * Decimal(str(multiplier)))
    min_allowed = (current_price_cents * 85 + 99) // 100
    max_allowed = (current_price_cents * 115) // 100
    return max(min_allowed, min(max_allowed, raw))


@dataclass
class PolicyEvaluation:
    """Result of deterministic Safety Policy check."""

    passed: bool
    checks: dict[str, bool]
    feedback: str
    contribution_margin_bps: int


def evaluate_price_policy(
    *,
    baseline_price_cents: int,
    current_price_cents: int,
    proposed_price_cents: int,
    cost_cents: int,
    min_price_cents: int = 500,
    max_price_cents: int = 50000,
    confidence: float = 0.75,
    rationale: str = "",
    fee_bps: int = DEFAULT_PLATFORM_FEE_BPS,
) -> PolicyEvaluation:
    """Enforce positive price, +-15% step, <=20% baseline discount, >=20% margin, and honesty."""
    positive_price = proposed_price_cents > 0
    within_configured_bounds = min_price_cents <= proposed_price_cents <= max_price_cents
    within_15pct_of_current = (
        current_price_cents > 0
        and abs(proposed_price_cents - current_price_cents) * 10000
        <= current_price_cents * DEFAULT_MAX_CHANGE_BPS
    )
    discount_within_20pct_of_baseline = (
        baseline_price_cents > 0
        and proposed_price_cents * 10000
        >= baseline_price_cents * (10000 - DEFAULT_MAX_DISCOUNT_BPS)
    )

    fee_cents = compute_platform_fee_cents(proposed_price_cents, fee_bps=fee_bps)
    contribution_cents = proposed_price_cents - cost_cents - fee_cents
    margin_ok = (
        proposed_price_cents > 0
        and contribution_cents * 10000 >= proposed_price_cents * DEFAULT_MIN_MARGIN_BPS
    )
    contribution_margin_bps = (
        int((contribution_cents * 10000) // proposed_price_cents)
        if proposed_price_cents > 0
        else 0
    )

    rationale_lower = rationale.lower()
    no_deceptive_claims = not any(phrase in rationale_lower for phrase in DECEPTIVE_PHRASES)
    confidence_ok = confidence >= 0.55

    checks = {
        "positive_and_within_configured_bounds": positive_price and within_configured_bounds,
        "price_change_within_15pct_of_current": within_15pct_of_current,
        "discount_within_20pct_of_baseline": discount_within_20pct_of_baseline,
        "contribution_margin_at_least_20pct": margin_ok,
        "no_deceptive_or_inflated_analytics_claims": no_deceptive_claims,
        "minimum_confidence_threshold": confidence_ok,
    }
    passed = all(checks.values())

    if passed:
        feedback = (
            f"All Safety Policy deterministic checks passed "
            f"(contribution margin {contribution_margin_bps / 100:.2f}%)."
        )
    else:
        failed = [k for k, ok in checks.items() if not ok]
        feedback = (
            f"Safety Policy rejected proposal ({', '.join(failed)}). "
            "Keep change within +-15% of current price, discount <=20% of baseline, and margin >=20%."
        )

    return PolicyEvaluation(
        passed=passed,
        checks=checks,
        feedback=feedback,
        contribution_margin_bps=contribution_margin_bps,
    )
