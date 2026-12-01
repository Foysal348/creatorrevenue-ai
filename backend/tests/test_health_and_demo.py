"""Tests for /health, isolated public Demo Mode, LearnLab 3-product catalog, and integer cents."""


def test_health_endpoint(test_client):
    client, _ = test_client
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"]["connected"] is True
    assert data["database"]["dialect"] == "sqlite"
    assert data["llm"]["primary_model"]
    assert data["llm"]["fallback_model"]


def test_isolated_demo_sessions_and_reset(test_client):
    client, _ = test_client

    r1 = client.get("/api/v1/demo/state?session_id=judge_alpha")
    r2 = client.get("/api/v1/demo/state?session_id=judge_beta")
    assert r1.status_code == 200
    assert r2.status_code == 200

    d1 = r1.json()
    d2 = r2.json()
    assert d1["is_simulated"] is True
    assert d1["session_id"] == "judge_alpha"
    assert d2["session_id"] == "judge_beta"
    assert d1["creator_profile"]["handle"] == "LearnLab"
    assert len(d1["products"]) == 3
    assert {p["name"] for p in d1["products"]} == {
        "Python Starter Kit",
        "ML Notebook Bundle",
        "Interview Guide",
    }
    assert isinstance(d1["kpis"]["creator_net_payout_cents"], int)
    assert isinstance(d1["kpis"]["gross_cents"], int)
    assert d1["kpis"]["bot_clicks_filtered"] > 0
    assert (
        d1["kpis"]["creator_net_payout_cents"] + d1["kpis"]["zyrelyx_platform_fee_cents"]
        == d1["kpis"]["gross_cents"]
    )

    reset_resp = client.post("/api/v1/demo/reset", json={"session_id": "judge_alpha", "seed": 99})
    assert reset_resp.status_code == 200
    assert reset_resp.json()["creator_profile"]["seed"] == 99
