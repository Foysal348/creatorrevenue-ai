"""End-to-end vertical slice tests for LangGraph pipeline, guardrails, approval, and A/B feedback."""

from app.agents.graph import build_optimization_graph
from app.ml.bandit import DEFAULT_BANDIT_ARMS, initial_linucb_matrices
from app.simulation.engine import generate_initial_storefront


def test_verifier_guardrail_triggers_revision_loop():
    """Force an unsafe baseline outlier so Verifier rejects and loops back to Pricing."""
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
    # Inject a custom arm that violates the +-25% guardrail so verifier must reject & revise
    arms.append(
        {
            "arm_id": "unsafe_markup_50",
            "label": "Unsafe +50% Markup",
            "action_type": "price_optimization",
            "price_multiplier": 1.50,
            "alpha": 50.0,
            "beta": 1.0,
            "pulls": 10,
            "total_reward": 9.5,
            "linucb_a": initial_linucb_matrices()[0],
            "linucb_b": [1.0, 1.0, 1.0, 1.0],
        }
    )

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

    assert result["revision_count"] >= 1
    assert result["final_status"] == "awaiting_approval"
    assert result["proposal"]["arm_id"] != "unsafe_markup_50"
    assert result["verification"]["passed"] is True


def test_full_api_vertical_slice_cycle_approve_and_feedback(test_client):
    client, _ = test_client
    sid = "vertical_slice_judge"

    state_before = client.get(f"/api/v1/demo/state?session_id={sid}").json()
    initial_net = state_before["kpis"]["creator_net_payout"]

    cycle_resp = client.post("/api/v1/cycles/run", json={"session_id": sid})
    assert cycle_resp.status_code == 202
    job_id = cycle_resp.json()["job_id"]

    job_resp = client.get(f"/api/v1/jobs/{job_id}")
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
        json={"decision": "approve", "visitors_per_arm": 400},
    )
    assert decide_resp.status_code == 200
    decided = decide_resp.json()
    assert decided["proposal"]["status"] == "approved"
    assert decided["experiment"]["is_simulated"] is True
    assert decided["state"]["kpis"]["creator_net_payout"] > initial_net
    assert decided["state"]["creator_profile"]["cycle_count"] == 1
    assert any(a["pulls"] == 1 for a in decided["state"]["bandit_arms"])
