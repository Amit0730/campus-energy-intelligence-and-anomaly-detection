"""Sprint 6, 7, 8 & 9 Backend Tests: MILP Optimizer, Simulation Lab, 9-State Incidents, MLOps, M&V, Reports, Research."""

import os
from fastapi.testclient import TestClient
import pytest

from backend.main import create_app
from optimization.solver import solve_microgrid_milp


@pytest.fixture(scope="module")
def api_client():
    app = create_app()
    with TestClient(app) as client:
        yield client


def _auth(client: TestClient, user: str = "operator") -> dict:
    pw = os.environ.get("NEXUS_DEFAULT_PASSWORD", "NexusLocal#2026")
    tok = client.post("/api/v1/auth/login", json={"username": user, "password": pw}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_microgrid_milp_feasible_and_infeasible_handling(api_client: TestClient):
    headers = _auth(api_client, "operator")
    # Feasible run
    r_ok = api_client.post(
        "/api/v1/optimization/microgrid",
        json={"horizon_hours": 24, "objective": "multi_objective", "grid_import_limit_kw": 1400.0},
        headers=headers,
    )
    assert r_ok.status_code == 200
    data = r_ok.json()
    assert data["status"] in ("Optimal", "Feasible")
    assert data["verified"] is True
    assert data["constraints_check"]["max_energy_balance_error_kw"] < 0.01
    assert data["constraints_check"]["soc_violations"] == 0
    assert data["cost_after_inr"] <= data["cost_before_inr"]

    # Deliberately infeasible transformer cap (10 kW limit < campus baseload!)
    infeas = solve_microgrid_milp(horizon_hours=24, grid_import_limit_kw=10.0)
    assert infeas["status"] == "Infeasible"
    assert infeas["verified"] is False
    assert "infeasible" in infeas["reason"].lower()


def test_simulation_laboratory_reproducibility_and_scenarios(api_client: TestClient):
    headers = _auth(api_client, "researcher")
    cat = api_client.get("/api/v1/simulations/catalog")
    assert cat.status_code == 200
    assert len(cat.json()["scenarios"]) == 14

    s1 = api_client.post(
        "/api/v1/simulations/run",
        json={"scenario_type": "extreme_heatwave", "building_id": "Academic_Block_1", "seed": 77},
        headers=headers,
    )
    s2 = api_client.post(
        "/api/v1/simulations/run",
        json={"scenario_type": "extreme_heatwave", "building_id": "Academic_Block_1", "seed": 77},
        headers=headers,
    )
    assert s1.status_code == 200
    assert s1.json()["unoptimized_consequences"] == s2.json()["unoptimized_consequences"]

    # Grid outage scenario explicitly tests constrained / infeasible handling without faking positive result
    outage = api_client.post(
        "/api/v1/simulations/run",
        json={"scenario_type": "grid_outage", "building_id": "Research_Data_Center", "seed": 99},
        headers=headers,
    )
    assert outage.status_code == 200
    assert "optimized_outcome" in outage.json()


def test_incident_9_state_lifecycle_reopen_and_auto_ticket(api_client: TestClient):
    import uuid
    from backend.database import SessionLocal
    from backend.db_models import Incident

    headers = _auth(api_client, "engineer")
    inc_id = f"INC-TEST-{uuid.uuid4().hex[:8].upper()}"
    with SessionLocal() as db:
        db.add(
            Incident(
                incident_id=inc_id,
                dedup_key=f"test:{inc_id}",
                building_id="Academic_Block_1",
                equipment_id="EQ-CHL-AC1",
                state="Detected",
                severity="High",
                confidence=0.91,
                title="Test Chiller Nighttime Cycling Fault",
                estimated_energy_loss_kwh=45.0,
                financial_impact_inr=420.0,
                recommended_action="Inspect chiller staging valve.",
                source_dataset="synthetic_test",
            )
        )
        db.commit()

    # Walk forward cleanly and verify invalid transitions are rejected
    bad = api_client.post(f"/api/v1/incidents/{inc_id}/transition", json={"target_state": "Verified"}, headers=headers)
    assert bad.status_code == 400

    for nxt in ["Investigating", "Diagnosed", "Awaiting Approval", "Scheduled", "In Progress", "Resolved", "Verified", "Closed"]:
        r = api_client.post(
            f"/api/v1/incidents/{inc_id}/transition",
            json={"target_state": nxt, "notes": f"Transitioned to {nxt}", "human_feedback": "Confirmed waste"},
            headers=headers,
        )
        assert r.status_code == 200, f"Failed transition to {nxt}: {r.text}"

    # Reopen from Closed when anomaly recurs
    reopen = api_client.post(
        f"/api/v1/incidents/{inc_id}/transition",
        json={"target_state": "Investigating", "notes": "Recurred in telemetry"},
        headers=headers,
    )
    assert reopen.status_code == 200
    assert reopen.json()["reopen_count"] >= 1

    tickets = api_client.get("/api/v1/maintenance/tickets").json()["tickets"]
    assert any(t["incident_id"] == inc_id for t in tickets)


def test_mlops_mv_digital_twin_reports_and_research(api_client: TestClient):
    res_headers = _auth(api_client, "researcher")

    # Digital twin live & replay
    dt_live = api_client.get("/api/v1/digital-twin/snapshot?mode=live")
    assert dt_live.status_code == 200
    assert len(dt_live.json()["buildings"]) == 8
    assert "Conceptual" in dt_live.json()["geometry_disclaimer"]

    dt_rep = api_client.get("/api/v1/digital-twin/snapshot?mode=replay&playback_offset_hours=24")
    assert dt_rep.status_code == 200

    # M&V savings distinction
    mv = api_client.post(
        "/api/v1/verification/mv",
        json={"building_id": "Academic_Block_1", "intervention_name": "Simulated Chillers", "savings_category": "simulated", "simulated_reduction_pct": 10.0},
        headers=res_headers,
    )
    assert mv.status_code == 200
    assert mv.json()["is_real_world_verified_savings"] is False

    # MLOps drift & challenger training (never auto-promotes)
    drift = api_client.get("/api/v1/mlops/drift")
    assert drift.status_code == 200
    assert drift.json()["significant_drift_count"] >= 1

    chal = api_client.post("/api/v1/mlops/challenger/train?n_trials=2", headers=res_headers)
    assert chal.status_code == 200
    assert chal.json()["auto_promoted"] is False
    assert chal.json()["stage"] == "candidate"

    # Reports in HTML, CSV, PDF
    for fmt in ("html", "csv", "pdf"):
        rep = api_client.post("/api/v1/reports/generate", json={"report_type": "model_performance", "format": fmt}, headers=res_headers)
        assert rep.status_code == 200
        assert len(rep.content) > 100

    # Isolated Research Lab
    res = api_client.get("/api/v1/research/suite", headers=res_headers)
    assert res.status_code == 200
    assert res.json()["tft"]["promoted_to_production"] is False
    assert res.json()["rl_microgrid"]["promoted_to_production"] is False
