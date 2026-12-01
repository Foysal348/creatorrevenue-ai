"""LangGraph StateGraph orchestrating Audience -> Pricing -> Verifier (with retry loop)."""

from __future__ import annotations

import time
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents.schemas import AudienceDiagnosis, PricingProposalSchema, VerificationResult
from app.agents.state import OptimizationGraphState
from app.llm.adapter import LLMAdapter, get_llm_adapter
from app.ml.bandit import score_and_select_arm
from app.simulation.engine import SEGMENT_PROFILES, ZYRELYX_CREATOR_PAYOUT_RATE

DECEPTIVE_PHRASES = ("guaranteed viral", "fake countdown", "inflated clicks", "100% risk-free money")


def _select_bottleneck_product(
    products: list[dict[str, Any]],
    focus_sku: str | None,
) -> dict[str, Any]:
    if focus_sku:
        for p in products:
            if p["sku"] == focus_sku:
                return p
    # Prioritize products with high traffic potential or elevated bot noise / weak conversion
    return max(
        products,
        key=lambda p: (
            (p["visitors"] - p["bot_clicks"]) * (1.0 - (p["conversions"] / max(1, p["visitors"] - p["bot_clicks"])))
            + p["bot_clicks"] * 1.5
        ),
    )


def _deterministic_guardrail_audit(proposal: dict[str, Any], products: list[dict[str, Any]]) -> VerificationResult:
    target_product = next((p for p in products if p["sku"] == proposal["target_sku"]), products[0])
    baseline_price = float(target_product["baseline_price"])
    proposed_price = float(proposal["proposed_price"])
    delta_from_baseline_pct = ((proposed_price - baseline_price) / max(1.0, baseline_price)) * 100.0

    within_price_bounds = -25.0 <= delta_from_baseline_pct <= 25.0
    net_creator_payout_positive = (proposed_price * ZYRELYX_CREATOR_PAYOUT_RATE) >= 5.0
    confidence_ok = float(proposal["confidence"]) >= 0.55
    rationale_lower = str(proposal["rationale"]).lower()
    no_deceptive_claims = not any(phrase in rationale_lower for phrase in DECEPTIVE_PHRASES)

    checks = {
        "price_bounds_within_25pct": within_price_bounds,
        "positive_net_creator_margin_after_10pct_fee": net_creator_payout_positive,
        "no_deceptive_or_inflated_analytics_claims": no_deceptive_claims,
        "minimum_confidence_threshold": confidence_ok,
    }
    passed = all(checks.values())

    if passed:
        feedback = "All Zyrelyx revenue safety and analytics integrity guardrails passed."
    else:
        failed_keys = [k for k, ok in checks.items() if not ok]
        feedback = f"Guardrail check failed: {', '.join(failed_keys)}. Tighten price delta within +-25% and keep margin positive."

    return VerificationResult(
        passed=passed,
        checks=checks,
        feedback=feedback,
        policy_notes="Verified against Zyrelyx 90/10 creator payout economics and anti-inflated-analytics rules.",
    )


def build_optimization_graph(
    llm_adapter: LLMAdapter | None = None,
    trace_callback: Callable[[dict[str, Any]], None] | None = None,
):
    """Compile the LangGraph closed-loop optimization workflow."""
    adapter = llm_adapter or get_llm_adapter()

    def _emit_trace(
        state: OptimizationGraphState,
        agent_name: str,
        status: str,
        summary: str,
        payload: dict[str, Any],
        duration_ms: int,
    ) -> list[dict[str, Any]]:
        traces = list(state.get("traces") or [])
        entry = {
            "sequence": len(traces) + 1,
            "agent_name": agent_name,
            "status": status,
            "summary": summary,
            "payload": payload,
            "duration_ms": duration_ms,
        }
        traces.append(entry)
        if trace_callback is not None:
            trace_callback(entry)
        return traces

    def audience_node(state: OptimizationGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        products = state["products"]
        target = _select_bottleneck_product(products, state.get("focus_sku"))
        organic_visitors = max(1, target["visitors"] - target["bot_clicks"])
        organic_cvr_pct = round((target["conversions"] / organic_visitors) * 100.0, 2)

        segments = state.get("telemetry_snapshot", {}).get("segments") or []
        top_seg = max(segments, key=lambda s: s["organic_visitors"])["segment"] if segments else "youtube_tech_learners"

        def fallback_diagnosis() -> AudienceDiagnosis:
            bot_note = (
                f"Filtered {target['bot_clicks']} synthetic bot clicks before scoring conversion."
                if target["bot_clicks"] > 0
                else "No significant bot anomaly detected."
            )
            return AudienceDiagnosis(
                target_sku=target["sku"],
                target_product_name=target["name"],
                target_segment=top_seg,
                bot_clicks_excluded=int(target["bot_clicks"]),
                organic_conversion_rate_pct=organic_cvr_pct,
                bottleneck_summary=(
                    f"{target['name']} shows {organic_cvr_pct}% organic CVR across {organic_visitors} clean visits "
                    f"for segment '{top_seg}'. {bot_note}"
                ),
                recommended_objective=(
                    "Optimize net creator Revenue Per Visitor (RPV) after Zyrelyx's 10% platform fee "
                    "using clean organic traffic signals."
                ),
            )

        prompt = (
            "You are the Audience Agent for CreatorRevenue AI on Zyrelyx.\n"
            f"Analyze this storefront SKU: {target}\n"
            f"Organic visitors: {organic_visitors}, bot clicks excluded: {target['bot_clicks']}, "
            f"organic CVR: {organic_cvr_pct}%, top segment: {top_seg}.\n"
            "Return concise structured diagnosis."
        )
        llm_res = adapter.generate_structured(
            prompt=prompt,
            schema_model=AudienceDiagnosis,
            fallback_factory=fallback_diagnosis,
            cache_key_prefix="audience",
        )
        diagnosis_dict = llm_res.data.model_dump()
        # Enforce ground-truth numbers even if an LLM drifts
        diagnosis_dict["target_sku"] = target["sku"]
        diagnosis_dict["target_product_name"] = target["name"]
        diagnosis_dict["bot_clicks_excluded"] = int(target["bot_clicks"])
        diagnosis_dict["organic_conversion_rate_pct"] = organic_cvr_pct

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        traces = _emit_trace(
            state,
            agent_name="audience_agent",
            status="completed",
            summary=diagnosis_dict["bottleneck_summary"],
            payload={"diagnosis": diagnosis_dict, "llm": llm_res.metadata()},
            duration_ms=duration_ms,
        )
        return {
            "diagnosis": diagnosis_dict,
            "traces": traces,
            "llm_metadata": llm_res.metadata(),
        }

    def pricing_node(state: OptimizationGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        diagnosis = state["diagnosis"]
        products = state["products"]
        target = next((p for p in products if p["sku"] == diagnosis["target_sku"]), products[0])
        organic_visitors = max(1, target["visitors"] - target["bot_clicks"])
        bot_ratio = target["bot_clicks"] / max(1, target["visitors"])
        organic_cvr = target["conversions"] / organic_visitors

        excluded = set(state.get("excluded_arms") or [])
        rec = score_and_select_arm(
            arm_rows=state["bandit_arms"],
            current_price=float(target["current_price"]),
            baseline_price=float(target["baseline_price"]),
            bot_ratio=bot_ratio,
            organic_cvr=organic_cvr,
            segment=diagnosis["target_segment"],
            prior_elasticity=float(target["elasticity_prior"]),
            excluded_arms=excluded,
            seed=int(state.get("seed", 42)) + int(state.get("revision_count", 0)),
        )

        current_price = float(target["current_price"])
        proposed_price = rec.proposed_price
        delta_pct = round(((proposed_price - current_price) / max(1.0, current_price)) * 100.0, 2)
        estimated_net_delta = round(
            (organic_visitors * organic_cvr * current_price)
            * (rec.expected_rpv_lift_pct / 100.0)
            * ZYRELYX_CREATOR_PAYOUT_RATE,
            2,
        )

        def fallback_proposal() -> PricingProposalSchema:
            return PricingProposalSchema(
                target_sku=target["sku"],
                target_product_name=target["name"],
                target_segment=diagnosis["target_segment"],
                action_type=rec.action_type,
                arm_id=rec.arm_id,
                current_price=current_price,
                proposed_price=proposed_price,
                price_delta_pct=delta_pct,
                projected_rpv_lift_pct=rec.expected_rpv_lift_pct,
                projected_net_payout_delta=estimated_net_delta,
                confidence=rec.confidence,
                rationale=(
                    f"Contextual Bandit selected '{rec.label}' (UCB={rec.ucb_score}, TS={rec.thompson_sample}) "
                    f"using Scikit-learn elasticity {rec.estimated_elasticity} on bot-filtered traffic "
                    f"for segment '{diagnosis['target_segment']}'."
                ),
            )

        verifier_note = ""
        if state.get("verification") and not state["verification"].get("passed", True):
            verifier_note = f"Previous verifier feedback: {state['verification'].get('feedback')}\n"

        prompt = (
            "You are the Pricing & Merchandising Agent for CreatorRevenue AI on Zyrelyx.\n"
            f"{verifier_note}"
            f"Diagnosis: {diagnosis}\n"
            f"ML Bandit recommendation: arm={rec.arm_id}, action={rec.action_type}, "
            f"current_price=${current_price}, proposed_price=${proposed_price}, "
            f"elasticity={rec.estimated_elasticity}, projected_rpv_lift_pct={rec.expected_rpv_lift_pct}%.\n"
            "Write a clear, factual rationale without any deceptive claims."
        )
        llm_res = adapter.generate_structured(
            prompt=prompt,
            schema_model=PricingProposalSchema,
            fallback_factory=fallback_proposal,
            cache_key_prefix="pricing",
        )
        proposal_dict = llm_res.data.model_dump()
        # Keep deterministic ML pricing & identifier fields authoritative
        proposal_dict.update(
            {
                "target_sku": target["sku"],
                "target_product_name": target["name"],
                "target_segment": diagnosis["target_segment"],
                "action_type": rec.action_type,
                "arm_id": rec.arm_id,
                "current_price": current_price,
                "proposed_price": proposed_price,
                "price_delta_pct": delta_pct,
                "projected_rpv_lift_pct": rec.expected_rpv_lift_pct,
                "projected_net_payout_delta": estimated_net_delta,
                "confidence": rec.confidence,
            }
        )

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        revision_num = int(state.get("revision_count", 0))
        traces = _emit_trace(
            state,
            agent_name="pricing_agent",
            status="completed",
            summary=(
                f"Proposed {rec.label} on {target['sku']} "
                f"(${current_price:.2f} -> ${proposed_price:.2f}, est. {rec.expected_rpv_lift_pct:+.1f}% RPV)"
            ),
            payload={
                "proposal": proposal_dict,
                "ml_metrics": {
                    "estimated_elasticity": rec.estimated_elasticity,
                    "ucb_score": rec.ucb_score,
                    "thompson_sample": rec.thompson_sample,
                },
                "revision": revision_num,
                "llm": llm_res.metadata(),
            },
            duration_ms=duration_ms,
        )
        return {
            "proposal": proposal_dict,
            "traces": traces,
            "llm_metadata": llm_res.metadata(),
        }

    def verifier_node(state: OptimizationGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        proposal = state["proposal"]
        deterministic = _deterministic_guardrail_audit(proposal, state["products"])

        excluded_arms = list(state.get("excluded_arms") or [])
        revision_count = int(state.get("revision_count", 0))
        if not deterministic.passed:
            excluded_arms.append(proposal["arm_id"])
            revision_count += 1

        max_revisions = int(state.get("max_revisions", 2))
        if deterministic.passed:
            final_status = "awaiting_approval"
        elif revision_count >= max_revisions:
            final_status = "rejected_by_guardrail"
        else:
            final_status = "revising"

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        traces = _emit_trace(
            state,
            agent_name="verifier_agent",
            status="passed" if deterministic.passed else "failed_guardrail",
            summary=deterministic.feedback,
            payload={
                "verification": deterministic.model_dump(),
                "revision_count": revision_count,
                "next_state": final_status,
            },
            duration_ms=duration_ms,
        )
        return {
            "verification": deterministic.model_dump(),
            "excluded_arms": excluded_arms,
            "revision_count": revision_count,
            "final_status": final_status,
            "traces": traces,
        }

    def route_after_verifier(state: OptimizationGraphState) -> str:
        verification = state.get("verification") or {}
        if verification.get("passed"):
            return END
        if int(state.get("revision_count", 0)) < int(state.get("max_revisions", 2)):
            return "pricing_node"
        return END

    graph = StateGraph(OptimizationGraphState)
    graph.add_node("audience_node", audience_node)
    graph.add_node("pricing_node", pricing_node)
    graph.add_node("verifier_node", verifier_node)

    graph.add_edge(START, "audience_node")
    graph.add_edge("audience_node", "pricing_node")
    graph.add_edge("pricing_node", "verifier_node")
    graph.add_conditional_edges(
        "verifier_node",
        route_after_verifier,
        {
            "pricing_node": "pricing_node",
            END: END,
        },
    )
    return graph.compile()
