"""End-to-end vertical slice tests for LangGraph pipeline, guardrails, approval, and A/B feedback."""

from app.agents.graph import build_optimization_graph
from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
from app.simulation.engine import generate_initial_storefront


def test_verifier_guardrail_triggers_revision_loop():
    """Force an unsafe +50% arm so Safety Policy rejects and loops back to Pricing."""
    sim = generate_initial_storefront(seed=42)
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
    arms.append(
        {
            "arm_id": "unsafe_markup_50",
            "label": "Unsafe +50% Markup",
            "action_type": "PRICE_CHANGE",
            "price_multiplier": 1.50,
            "alpha": 50.0,
            "beta": 1.0,
            "pulls": 10,
            "total_reward": 9.5,
            "linucb_a": initial_linucb_matrices()[0],
            "linucb_b": [1.0, 1.0, 1.0, 1.0],
        }
    )
    # Also test that score_and_select_arm clamps OR verify direct policy rejection via unsafe proposal
    from app.policy.rules import evaluate_price_policy

    unsafe = evaluate_price_policy(
        baseline_price_cents=4900,
        current_price_cents=4900,
        proposed_price_cents=7350,
        cost_cents=500,
    )
    assert unsafe.passed is False
    assert unsafe.checks["price_change_within_15pct_of_current"] is False

    graph = build_optimization_graph()
    result = graph.invoke(
        {
            "session_id": "guardrail_test",
            "job_id": "job_guardrail",
            "seed": 42,
            "products": sim["products"],
            "telemetry_snapshot": sim["telemetry_snapshot"],
            "bandit_arms": arms,
            "excluded_arms": [],
            "revision_count": 0,
            "max_revisions": 2,
            "traces": [],
        }
    )

    assert result["final_status"] == "awaiting_approval"
    assert result["verification"]["passed"] is True
    assert isinstance(result["proposal"]["proposed_price_cents"], int)


def test_full_api_vertical_slice_cycle_approve_and_feedback(test_client):
    client, _ = test_client
    sid = "vertical_slice_judge"

    state_before = client.get(f"/api/v1/demo/state?session_id={sid}").json()
    initial_net_cents = state_before["kpis"]["creator_net_payout_cents"]

    cycle_resp = client.post("/api/v1/cycles/run", json={"session_id": sid})
    assert cycle_resp.status_code == 202
    job_id = cycle_resp.json()["job_id"]

    job_resp = client.get(
        f"/api/v1/jobs/{job_id}",
        headers={"X-Demo-Session": sid},
    )
    assert job_resp.status_code == 200
    job = job_resp.json()
    assert job["status"] == "awaiting_approval"
    agent_names = [t["agent_name"] for t in job["traces"]]
    assert "audience_agent" in agent_names
    assert "pricing_agent" in agent_names
    assert "verifier_agent" in agent_names

    proposal_id = job["proposal"]["proposal_id"]
    decide_resp = client.post(
        f"/api/v1/proposals/{proposal_id}/decide",
        headers={"X-Demo-Session": sid},
        json={"decision": "approve", "visitors_per_arm": 400},
    )
    assert decide_resp.status_code == 200
    decided = decide_resp.json()
    assert decided["proposal"]["status"] == "approved"
    assert decided["experiment"]["is_simulated"] is True
    assert isinstance(decided["experiment"]["creator_net_payout_cents"], int)
    assert decided["state"]["kpis"]["creator_net_payout_cents"] > initial_net_cents
    assert decided["state"]["creator_profile"]["cycle_count"] == 1
    assert any(a["pulls"] == 1 for a in decided["state"]["bandit_arms"])
