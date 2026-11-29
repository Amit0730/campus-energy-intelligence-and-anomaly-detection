"""Sprint 1 Verification Tests: Auth, RBAC, Persistence, DuckDB Analytics, Legacy Bridge & WebSockets."""

import os
from fastapi.testclient import TestClient
import pytest

from backend.main import create_app


@pytest.fixture(scope="module")
def api_client():
    app = create_app()
    with TestClient(app) as client:
        yield client


def _login(client: TestClient, username: str) -> str:
    pw = os.environ.get("NEXUS_DEFAULT_PASSWORD", "NexusLocal#2026")
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": pw})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health_and_hardware(api_client: TestClient):
    r = api_client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "healthy"
    assert data["database_ok"] is True
    assert data["duckdb_parquet_ready"] is True
    assert data["physical_control_enabled"] is False
    assert data["emergency_stop_active"] is False

    hw = api_client.get("/api/v1/system/hardware")
    assert hw.status_code == 200
    assert hw.json()["resolved_device"] in ("cpu", "cuda")


def test_rbac_auth_and_permissions(api_client: TestClient):
    # Unauthenticated audit log request blocked
    assert api_client.get("/api/v1/audit-logs").status_code == 401

    viewer_token = _login(api_client, "viewer")
    admin_token = _login(api_client, "admin")

    # Viewer cannot read admin users list or trigger emergency stop
    assert api_client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {viewer_token}"}).status_code == 403
    assert api_client.post(
        "/api/v1/safety/emergency-stop",
        json={"active": True, "reason": "Unauthorized check"},
        headers={"Authorization": f"Bearer {viewer_token}"},
    ).status_code == 403

    # Admin can inspect users and toggle emergency stop cleanly
    users_resp = api_client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert users_resp.status_code == 200
    assert len(users_resp.json()) >= 5

    estop_on = api_client.post(
        "/api/v1/safety/emergency-stop",
        json={"active": True, "reason": "Sprint 1 safety drill"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert estop_on.status_code == 200
    assert estop_on.json()["emergency_stop_active"] is True

    estop_off = api_client.post(
        "/api/v1/safety/emergency-stop",
        json={"active": False, "reason": "Reset after drill"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert estop_off.status_code == 200
    assert estop_off.json()["emergency_stop_active"] is False


def test_buildings_equipment_and_duckdb_analytics(api_client: TestClient):
    b_resp = api_client.get("/api/v1/buildings")
    assert b_resp.status_code == 200
    buildings = b_resp.json()
    assert len(buildings) == 8
    assert all(b["is_conceptual_twin"] is True for b in buildings)

    eq_resp = api_client.get("/api/v1/equipment")
    assert eq_resp.status_code == 200
    assert len(eq_resp.json()) >= 48

    ov_syn = api_client.get("/api/v1/analytics/overview?dataset=synthetic&days=30")
    assert ov_syn.status_code == 200
    assert ov_syn.json()["summary"]["gross_energy_kwh"] > 0

    ov_bdg2 = api_client.get("/api/v1/analytics/overview?dataset=bdg2&days=30")
    assert ov_bdg2.status_code == 200
    assert len(ov_bdg2.json()["buildings"]) == 8

    legacy = api_client.get("/api/v1/analytics/legacy-benchmarks")
    assert legacy.status_code == 200
    assert "synthetic" in legacy.json() and "bdg2" in legacy.json()


def test_websocket_ping_channel(api_client: TestClient):
    with api_client.websocket_connect("/ws/telemetry") as ws:
        ws.send_text("ping")
        msg = ws.receive_json()
        assert msg["event_type"] == "pong"
