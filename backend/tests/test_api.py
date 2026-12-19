import os
import tempfile
import pytest
from fastapi.testclient import TestClient

from app.cost_engine import compute_savings, evaluate_resource_opportunity
from app.database import init_db
from app.seed import seed_database
from app.agent_engine import generate_recommendations, get_evaluation_date
from app.config import get_settings


@pytest.fixture()
def temp_client(monkeypatch):
    fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("DATABASE_PATH", tmp_path)
    get_settings.cache_clear()

    from app.main import app

    init_db(tmp_path)
    seed_database(tmp_path, force=True)
    generate_recommendations(db_path=tmp_path)

    with TestClient(app) as client:
        yield client, tmp_path

    get_settings.cache_clear()
    try:
        os.remove(tmp_path)
    except OSError:
        pass


def test_deterministic_cost_math():
    fin = compute_savings(1420.0, 680.0)
    assert fin["estimated_monthly_savings"] == 740.0
    assert fin["estimated_annual_savings"] == 8880.0
    assert fin["reduction_pct"] == 52.1

    healthy_db = {
        "id": "res-ok",
        "name": "orders-primary-db",
        "resource_type": "database",
        "instance_class": "db.r6g.2xlarge",
        "cpu_utilization": 72.5,
        "memory_utilization": 78.1,
        "storage_utilization": None,
        "monthly_cost": 1420.0,
        "business_criticality": "tier1",
    }
    assert evaluate_resource_opportunity(healthy_db) is None


def test_health_and_dashboard_overview(temp_client):
    client, _ = temp_client
    h = client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["simulated_data"] is True
    assert body["memory_mode"] == "local"

    ov = client.get("/api/dashboard/overview")
    assert ov.status_code == 200
    kpis = ov.json()["kpis"]
    assert kpis["total_monthly_spend"] > 0
    assert kpis["recommendations_generated"] >= 10
    assert kpis["active_constraints"] >= 2


def test_generalization_and_suppression_on_seeded_data(temp_client):
    client, _ = temp_client
    recs = client.get("/api/recommendations").json()["items"]
    by_name = {r["resource_name"]: r for r in recs}

    # payments-db must be suppressed by seeded month-end settlement constraint
    assert by_name["payments-db"]["status"] == "suppressed"
    assert "settlement" in by_name["payments-db"]["why_status"].lower()

    # payments-reporting-db shares Payments team + DB pattern -> MUST ask targeted clarification
    assert by_name["payments-reporting-db"]["status"] == "needs_clarification"
    assert "settlement" in by_name["payments-reporting-db"]["clarification_question"].lower()

    # checkout-api-prod is Platform prod -> suppressed by holiday freeze until 2027-01-05
    assert by_name["checkout-api-prod"]["status"] == "suppressed"

    # analytics-warehouse-db must be modified/cautious due to ml-feature-store latency alert
    assert by_name["analytics-warehouse-db"]["status"] == "modified"
    assert by_name["analytics-warehouse-db"]["risk_level"] == "high"


def test_clarify_yes_creates_constraint_and_persists(temp_client):
    client, tmp_path = temp_client
    resp = client.post(
        "/api/recommendations/rec-payments-reporting-db/clarify",
        json={"applies": True, "explanation": "Yes, month-end close runs on this replica too."},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["clarification_applied"] is True
    assert data["recommendation"]["status"] == "suppressed"

    # Verify persistence after fresh re-evaluation (simulating restart)
    generate_recommendations(db_path=tmp_path)
    rec = client.get("/api/recommendations/rec-payments-reporting-db").json()
    assert rec["status"] == "suppressed"


def test_decision_extraction_and_constraint_expiry(temp_client):
    client, _ = temp_client
    # Reject search-index-node-02 with natural-language month-end reason
    dec = client.post(
        "/api/recommendations/rec-search-node-02/decide",
        json={
            "decision": "reject",
            "explanation": "Do not downsize this node. It handles month-end settlement indexing.",
        },
    )
    assert dec.status_code == 200
    extracted = dec.json()["extracted_constraint"]
    assert extracted["constraint_type"] == "scheduled_workload"
    assert extracted["validity"] == "recurring"
    assert dec.json()["recommendation"]["status"] == "suppressed"

    # Time-travel past January 5, 2027 freeze expiry -> checkout-api-prod must reactivate!
    sim = client.post("/api/constraints/simulate-date", json={"evaluation_date": "2027-01-06"})
    assert sim.status_code == 200
    assert "checkout-api-prod" in sim.json()["reactivated_resources"]

    checkout = client.get("/api/recommendations/rec-checkout-api").json()
    assert checkout["status"] == "pending"
    assert "expired on 2027-01-05" in checkout["why_status"].lower()


def test_outcome_updates_beliefs_and_caution(temp_client):
    client, _ = temp_client
    out = client.post(
        "/api/recommendations/rec-core-auth/outcome",
        json={
            "outcome_type": "rollback",
            "monthly_savings_actual": 0,
            "latency_delta_ms": 210,
            "notes": "Auth login latency spiked +210ms after downsizing; rolled back immediately.",
        },
    )
    assert out.status_code == 200
    assert "caution" in out.json()["belief_update_summary"].lower()

    mems = client.get("/api/memory", params={"team": "Core-API"}).json()["items"]
    assert any("rollback" in m["content"].lower() for m in mems)


def test_memory_recall_and_reflect(temp_client):
    client, _ = temp_client
    rec = client.post("/api/memory/recall", json={"query": "payments month-end settlement", "limit": 5})
    assert rec.status_code == 200
    assert rec.json()["count"] >= 1

    ref = client.post("/api/memory/reflect", json={"query": "Should I downsize Payments databases?"})
    assert ref.status_code == 200
    assert "payments" in ref.json()["synthesis"].lower()


def test_four_week_simulation_off_vs_on(temp_client):
    client, _ = temp_client
    sim = client.post("/api/simulation/run")
    assert sim.status_code == 200
    body = sim.json()
    assert body["simulated"] is True
    assert len(body["weeks"]) == 4
    off = body["comparison"]["memory_off"]
    on = body["comparison"]["memory_on"]
    assert on["repeated_rejections"] < off["repeated_rejections"]
    assert on["constraints_identified"] > off["constraints_identified"]
    assert on["estimated_monthly_savings"] > off["estimated_monthly_savings"]
    assert len(body["progression_curve"]) == 3
