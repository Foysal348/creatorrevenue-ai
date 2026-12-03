"""LangGraph StateGraph orchestrating Audience -> Pricing -> Verifier (with Safety Policy gate)."""

from __future__ import annotations

import time
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents.schemas import AudienceDiagnosis, PricingProposalSchema, VerificationResult
from app.agents.state import OptimizationGraphState
from app.llm.adapter import LLMAdapter, get_llm_adapter
from app.ml.bandit import score_and_select_arm
from app.policy.rules import evaluate_price_policy
from app.simulation.engine import DEFAULT_PRODUCTS, SEGMENT_PROFILES, ZYRELYX_CREATOR_PAYOUT_RATE

_SKU_TOP_SEGMENT = {p["sku"]: str(p["top_segment"]) for p in DEFAULT_PRODUCTS}


def _select_bottleneck_product(
    products: list[dict[str, Any]],
    focus_sku: str | None,
) -> dict[str, Any]:
    if focus_sku:
        for p in products:
            if p["sku"] == focus_sku:
                return p
    return max(
        products,
        key=lambda p: (
            (p["visitors"] - p["bot_clicks"])
            * (1.0 - (p["conversions"] / max(1, p["visitors"] - p["bot_clicks"])))
            + p["bot_clicks"] * 1.5
        ),
    )


def _deterministic_guardrail_audit(
    proposal: dict[str, Any],
    products: list[dict[str, Any]],
) -> VerificationResult:
    target_product = next((p for p in products if p["sku"] == proposal["target_sku"]), products[0])
    policy = evaluate_price_policy(
        baseline_price_cents=int(target_product["baseline_price_cents"]),
        current_price_cents=int(target_product["current_price_cents"]),
        proposed_price_cents=int(proposal["proposed_price_cents"]),
        cost_cents=int(target_product.get("cost_cents", 300)),
        min_price_cents=int(target_product.get("min_price_cents", 500)),
        max_price_cents=int(target_product.get("max_price_cents", 50000)),
        confidence=float(proposal["confidence"]),
        rationale=str(proposal["rationale"]),
    )
    checks = dict(policy.checks)
    passed = policy.passed
    feedback = policy.feedback

    # Enforce low-sample abstention guard matching benchmarked E05 verifier
    recent_clean = max(1, int(target_product.get("visitors", 0)) - int(target_product.get("bot_clicks", 0)))
    projected_lift = float(proposal.get("projected_rpv_lift_pct", 0.0))
    sufficient_support = not (
        recent_clean < 250
        and str(proposal.get("action_type", "")) != "NO_CHANGE"
        and projected_lift < 2.0
    )
    checks["sufficient_sample_support"] = sufficient_support
    positive_ev_gate = not (
        str(proposal.get("elasticity_source", "")) == "observed_ridge_refit"
        and str(proposal.get("action_type", "")) != "NO_CHANGE"
        and projected_lift < 0.35
    )
    checks["positive_expected_lift"] = positive_ev_gate
    if not sufficient_support:
        passed = False
        feedback = (
            f"Safety Policy abstained on low clean sample ({recent_clean} clean visits, "
            f"{projected_lift:+.2f}% projected lift < 2.0% threshold)."
        )
    elif not positive_ev_gate:
        passed = False
        feedback = (
            f"Safety Policy abstained on weak observed-Ridge lift ({projected_lift:+.2f}% < +0.35% threshold)."
        )

    return VerificationResult(
        passed=passed,
        checks=checks,
        feedback=feedback,
        policy_notes="Verified against deterministic Safety Policy integer-cent checks and Zyrelyx 90/10 economics.",
        contribution_margin_bps=policy.contribution_margin_bps,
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
        store_top_seg = (
            max(segments, key=lambda s: s["organic_visitors"])["segment"]
            if segments
            else "youtube_tech_learners"
        )
        top_seg = str(
            target.get("top_segment")
            or _SKU_TOP_SEGMENT.get(target["sku"])
            or store_top_seg
        )
        allowed_segments = ", ".join(SEGMENT_PROFILES.keys())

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
                    "Optimize net contribution per visitor in integer cents after Zyrelyx's 10% platform fee "
                    "using clean organic traffic signals."
                ),
            )

        prompt = (
            "System: You are the Audience Agent for CreatorRevenue AI on Zyrelyx (90/10 payout economics). "
            "Be concise, factual, and never invent analytics.\n"
            f"Product: {target['name']} (SKU {target['sku']}), current price ${int(target['current_price_cents']) / 100:.2f}, "
            f"Superlink rank #{target['superlink_rank']}.\n"
            f"Clean organic visits: {organic_visitors}, bot clicks excluded: {target['bot_clicks']}, "
            f"clean CVR: {organic_cvr_pct}%, default segment: {top_seg} (valid segments: {allowed_segments}).\n"
            "Return concise structured diagnosis."
        )
        llm_res = adapter.generate_structured(
            prompt=prompt,
            schema_model=AudienceDiagnosis,
            fallback_factory=fallback_diagnosis,
            cache_key_prefix="audience",
        )
        diagnosis_dict = llm_res.data.model_dump()
        if diagnosis_dict.get("target_segment") not in SEGMENT_PROFILES:
            diagnosis_dict["target_segment"] = top_seg
        diagnosis_dict["target_sku"] = target["sku"]
        diagnosis_dict["target_product_name"] = target["name"]
        diagnosis_dict["bot_clicks_excluded"] = int(target["bot_clicks"])
        diagnosis_dict["organic_conversion_rate_pct"] = organic_cvr_pct

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        llm_nodes = dict(state.get("llm_nodes") or {})
        llm_nodes["audience_agent"] = llm_res.metadata()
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
            "llm_nodes": llm_nodes,
            "llm_metadata": {**llm_res.metadata(), "nodes": llm_nodes},
        }

    def pricing_node(state: OptimizationGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        diagnosis = state["diagnosis"]
        products = state["products"]
        target = next((p for p in products if p["sku"] == diagnosis["target_sku"]), products[0])
        organic_visitors = max(1, target["visitors"] - target["bot_clicks"])
        bot_ratio = target["bot_clicks"] / max(1, target["visitors"])
        organic_cvr = target["conversions"] / organic_visitors

        current_price_cents = int(target["current_price_cents"])
        baseline_price_cents = int(target["baseline_price_cents"])

        excluded = set(state.get("excluded_arms") or [])
        sku_history = (state.get("observed_history") or {}).get(target["sku"])
        sku_arms = (state.get("bandit_arms_by_sku") or {}).get(target["sku"]) or state["bandit_arms"]
        rec = score_and_select_arm(
            arm_rows=sku_arms,
            current_price_cents=current_price_cents,
            baseline_price_cents=baseline_price_cents,
            bot_ratio=bot_ratio,
            organic_cvr=organic_cvr,
            segment=diagnosis["target_segment"],
            prior_elasticity=float(target["elasticity_prior"]),
            cost_cents=int(target.get("cost_cents", 300)),
            min_price_cents=int(target.get("min_price_cents", 100)),
            max_price_cents=int(target.get("max_price_cents", 100000)),
            observed_history=sku_history,
            excluded_arms=excluded,
            seed=int(state.get("seed", 42)) + int(state.get("revision_count", 0)),
        )

        proposed_price_cents = rec.proposed_price_cents
        delta_pct = round(((proposed_price_cents - current_price_cents) / max(1, current_price_cents)) * 100.0, 2)
        estimated_net_delta_cents = int(
            round(
                (organic_visitors * organic_cvr * current_price_cents)
                * (rec.expected_rpv_lift_pct / 100.0)
                * ZYRELYX_CREATOR_PAYOUT_RATE
            )
        )
        elasticity_desc = (
            "observed-history Ridge elasticity"
            if rec.elasticity_source == "observed_ridge_refit"
            else "catalog prior elasticity"
        )

        def fallback_proposal() -> PricingProposalSchema:
            return PricingProposalSchema(
                target_sku=target["sku"],
                target_product_name=target["name"],
                target_segment=diagnosis["target_segment"],
                action_type=rec.action_type,
                arm_id=rec.arm_id,
                current_price_cents=current_price_cents,
                proposed_price_cents=proposed_price_cents,
                price_delta_pct=delta_pct,
                projected_rpv_lift_pct=rec.expected_rpv_lift_pct,
                projected_net_payout_delta_cents=estimated_net_delta_cents,
                confidence=rec.confidence,
                rationale=(
                    f"Contextual Bandit selected '{rec.label}' (UCB={rec.ucb_score}, TS={rec.thompson_sample}) "
                    f"using {elasticity_desc} ({rec.estimated_elasticity}) on bot-filtered traffic "
                    f"for segment '{diagnosis['target_segment']}'."
                ),
            )

        verifier_note = ""
        if state.get("verification") and not state["verification"].get("passed", True):
            verifier_note = f"Previous verifier feedback: {state['verification'].get('feedback')}\n"

        prompt = (
            "System: You are the Pricing Agent for CreatorRevenue AI on Zyrelyx (10% fee, >=20% margin, +-15% step, <=20% max discount). "
            "Never make hype, viral, or guaranteed-money claims.\n"
            f"{verifier_note}"
            f"Product: {target['name']} ({diagnosis['target_segment']}) · Bottleneck: {diagnosis.get('bottleneck_summary', '')}\n"
            f"Selected action: {rec.label} (${current_price_cents / 100:.2f} -> ${proposed_price_cents / 100:.2f}, "
            f"elasticity {rec.estimated_elasticity}, projected net contribution lift {rec.expected_rpv_lift_pct:+.2f}%).\n"
            "Write a clear 1-2 sentence creator-friendly rationale."
        )
        llm_res = adapter.generate_structured(
            prompt=prompt,
            schema_model=PricingProposalSchema,
            fallback_factory=fallback_proposal,
            cache_key_prefix="pricing",
        )
        proposal_dict = llm_res.data.model_dump()
        proposal_dict.update(
            {
                "target_sku": target["sku"],
                "target_product_name": target["name"],
                "target_segment": diagnosis["target_segment"],
                "action_type": rec.action_type,
                "arm_id": rec.arm_id,
                "current_price_cents": current_price_cents,
                "proposed_price_cents": proposed_price_cents,
                "price_delta_pct": delta_pct,
                "projected_rpv_lift_pct": rec.expected_rpv_lift_pct,
                "projected_net_payout_delta_cents": estimated_net_delta_cents,
                "confidence": rec.confidence,
                "elasticity_source": rec.elasticity_source,
            }
        )

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        revision_num = int(state.get("revision_count", 0))
        llm_nodes = dict(state.get("llm_nodes") or {})
        llm_nodes["pricing_agent"] = llm_res.metadata()
        traces = _emit_trace(
            state,
            agent_name="pricing_agent",
            status="completed",
            summary=(
                f"Proposed {rec.label} on {target['sku']} "
                f"(${current_price_cents / 100:.2f} -> ${proposed_price_cents / 100:.2f}, "
                f"est. {rec.expected_rpv_lift_pct:+.1f}% net lift)"
            ),
            payload={
                "proposal": proposal_dict,
                "ml_metrics": {
                    "estimated_elasticity": rec.estimated_elasticity,
                    "elasticity_source": rec.elasticity_source,
                    "ucb_score": rec.ucb_score,
                    "thompson_sample": rec.thompson_sample,
                },
                "candidates": rec.candidates,
                "revision": revision_num,
                "llm": llm_res.metadata(),
            },
            duration_ms=duration_ms,
        )
        return {
            "proposal": proposal_dict,
            "traces": traces,
            "llm_nodes": llm_nodes,
            "llm_metadata": {**llm_res.metadata(), "nodes": llm_nodes},
        }

    def verifier_node(state: OptimizationGraphState) -> dict[str, Any]:
        t0 = time.perf_counter()
        proposal = state["proposal"]
        deterministic = _deterministic_guardrail_audit(proposal, state["products"])

        excluded_arms = list(state.get("excluded_arms") or [])
        revision_count = int(state.get("revision_count", 0))
        if not deterministic.passed:
            failed_checks = [k for k, ok in deterministic.checks.items() if not ok]
            copy_only_failure = failed_checks == ["no_deceptive_or_inflated_analytics_claims"]
            if not copy_only_failure and proposal["arm_id"] not in excluded_arms:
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
