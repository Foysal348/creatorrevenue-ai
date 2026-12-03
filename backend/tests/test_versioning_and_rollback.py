"""Tests for storefront_versions, expected_version (409), idempotent apply, and rollback."""


def _run_cycle_and_get_proposal(client, session_id: str) -> tuple[dict, dict]:
    state_before = client.get(f"/api/v1/demo/state?session_id={session_id}").json()
    cycle_resp = client.post("/api/v1/cycles/run", json={"session_id": session_id})
    assert cycle_resp.status_code == 202
    job = client.get(
        f"/api/v1/jobs/{cycle_resp.json()['job_id']}",
        headers={"X-Demo-Session": session_id},
    ).json()
    assert job["status"] == "awaiting_approval"
    return state_before, job["proposal"]


def test_apply_creates_version_plus_one_and_rollback_restores_price_as_new_version(test_client):
    client, _ = test_client
    sid = "version_rollback_judge"

    state_v1, proposal = _run_cycle_and_get_proposal(client, sid)
    assert state_v1["current_version"] == 1
    assert len(state_v1["storefront_versions"]) == 1
    assert proposal["expected_version"] == 1

    target_sku = proposal["target_sku"]
    original_price_cents = next(
        p["current_price_cents"] for p in state_v1["products"] if p["sku"] == target_sku
    )

    # Apply -> version+1
    apply_resp = client.post(
        f"/api/v1/proposals/{proposal['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={
            "decision": "approve",
            "expected_version": 1,
            "idempotency_key": "idem_apply_1",
            "visitors_per_arm": 300,
        },
    )
    assert apply_resp.status_code == 200
    applied = apply_resp.json()
    assert applied["idempotent_replay"] is False
    assert applied["action"]["before_version"] == 1
    assert applied["action"]["after_version"] == 2
    assert applied["state"]["current_version"] == 2
    assert [v["version"] for v in applied["state"]["storefront_versions"]] == [2, 1]

    applied_price_cents = next(
        p["current_price_cents"] for p in applied["state"]["products"] if p["sku"] == target_sku
    )
    if proposal["action_type"] != "NO_CHANGE":
        assert applied_price_cents == proposal["proposed_price_cents"]

    action_id = applied["action"]["action_id"]

    # Rollback -> restores price as a NEW version (v3), keeping v1 & v2 intact with audit event
    rb_resp = client.post(
        f"/api/v1/actions/{action_id}/rollback",
        headers={"X-Demo-Session": sid},
    )
    assert rb_resp.status_code == 200
    rb = rb_resp.json()
    assert rb["restored_from_version"] == 1
    assert rb["before_version"] == 2
    assert rb["after_version"] == 3
    assert rb["state"]["current_version"] == 3
    assert [v["version"] for v in rb["state"]["storefront_versions"]] == [3, 2, 1]

    restored_price_cents = next(
        p["current_price_cents"] for p in rb["state"]["products"] if p["sku"] == target_sku
    )
    assert restored_price_cents == original_price_cents
    assert any(ev["event_type"] == "ACTION_ROLLED_BACK" for ev in rb["state"]["audit_events"])
    assert any(ev["event_type"] == "ACTION_APPLIED" for ev in rb["state"]["audit_events"])


def test_duplicate_apply_returns_identical_receipt_without_version_bump(test_client):
    client, _ = test_client
    sid = "idempotent_apply_judge"
    _, proposal = _run_cycle_and_get_proposal(client, sid)

    first = client.post(
        f"/api/v1/proposals/{proposal['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={
            "decision": "approve",
            "expected_version": 1,
            "idempotency_key": "same_key_123",
            "visitors_per_arm": 250,
        },
    )
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["idempotent_replay"] is False

    second = client.post(
        f"/api/v1/proposals/{proposal['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={
            "decision": "approve",
            "expected_version": 1,
            "idempotency_key": "same_key_123",
            "visitors_per_arm": 250,
        },
    )
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["idempotent_replay"] is True
    assert second_data["action"]["action_id"] == first_data["action"]["action_id"]
    assert second_data["action"]["after_version"] == first_data["action"]["after_version"] == 2
    assert second_data["state"]["current_version"] == 2


def test_stale_expected_version_returns_409_conflict_and_logs_audit(test_client):
    client, _ = test_client
    sid = "stale_version_judge"

    # Generate two proposals both expecting v1
    _, prop_a = _run_cycle_and_get_proposal(client, sid)
    _, prop_b = _run_cycle_and_get_proposal(client, sid)
    assert prop_a["expected_version"] == 1
    assert prop_b["expected_version"] == 1

    # Apply prop_a -> storefront moves to v2
    ok_resp = client.post(
        f"/api/v1/proposals/{prop_a['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={"decision": "approve", "expected_version": 1, "visitors_per_arm": 250},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["state"]["current_version"] == 2

    # Applying prop_b with stale expected_version=1 must return 409 Conflict
    stale_resp = client.post(
        f"/api/v1/proposals/{prop_b['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={"decision": "approve", "expected_version": 1, "visitors_per_arm": 250},
    )
    assert stale_resp.status_code == 409

    state_after = client.get(f"/api/v1/demo/state?session_id={sid}").json()
    assert state_after["current_version"] == 2
    assert any(ev["event_type"] == "ACTION_STALE_CONFLICT" for ev in state_after["audit_events"])


def test_per_sku_bandit_arm_isolation_and_cross_proposal_idempotency_409(test_client):
    client, _ = test_client
    sid = "per_sku_and_idem_409"

    state_init = client.get(f"/api/v1/demo/state?session_id={sid}").json()
    assert len(state_init["bandit_arms"]) == 15
    assert {arm["sku"] for arm in state_init["bandit_arms"]} == {
        "LEARN-PY-01",
        "LEARN-ML-02",
        "LEARN-INT-03",
    }

    # Run Cycle 1 specifically targeting LEARN-PY-01
    cycle1 = client.post(
        "/api/v1/cycles/run",
        json={"session_id": sid, "focus_product_sku": "LEARN-PY-01"},
    ).json()
    prop1 = client.get(
        f"/api/v1/jobs/{cycle1['job_id']}", headers={"X-Demo-Session": sid}
    ).json()["proposal"]

    ok_resp = client.post(
        f"/api/v1/proposals/{prop1['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={
            "decision": "approve",
            "expected_version": 1,
            "idempotency_key": "shared_idem_key_test",
            "visitors_per_arm": 200,
        },
    )
    assert ok_resp.status_code == 200
    after_state = ok_resp.json()["state"]

    py_pulls = sum(a["pulls"] for a in after_state["bandit_arms"] if a["sku"] == "LEARN-PY-01")
    ml_pulls = sum(a["pulls"] for a in after_state["bandit_arms"] if a["sku"] == "LEARN-ML-02")
    int_pulls = sum(a["pulls"] for a in after_state["bandit_arms"] if a["sku"] == "LEARN-INT-03")
    assert py_pulls == 1
    assert ml_pulls == 0
    assert int_pulls == 0

    # Generate Proposal 2 and reuse the same idempotency_key -> must raise 409 Conflict
    cycle2 = client.post(
        "/api/v1/cycles/run",
        json={"session_id": sid, "focus_product_sku": "LEARN-ML-02"},
    ).json()
    prop2 = client.get(
        f"/api/v1/jobs/{cycle2['job_id']}", headers={"X-Demo-Session": sid}
    ).json()["proposal"]
    collision = client.post(
        f"/api/v1/proposals/{prop2['proposal_id']}/decide",
        headers={"X-Demo-Session": sid},
        json={
            "decision": "approve",
            "expected_version": 2,
            "idempotency_key": "shared_idem_key_test",
            "visitors_per_arm": 200,
        },
    )
    assert collision.status_code == 409
