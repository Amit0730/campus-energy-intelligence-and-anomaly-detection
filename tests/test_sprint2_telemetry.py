"""Sprint 2 Tests: Virtual Meters, Embedded MQTT 3.1.1 Pub/Sub, Deduplication, Validation & Adapters."""

import asyncio
from datetime import datetime, timezone
import json
import os
import time

from fastapi.testclient import TestClient
import paho.mqtt.client as mqtt
import pytest

from backend.main import create_app
from telemetry.adapters import MeterEndpointConfig, ModbusTCPMeterAdapter
from telemetry.mqtt_broker import EmbeddedMQTTBroker
from telemetry.validation import validate_and_normalize_packet


def test_validation_imputation_and_rejection():
    valid_pkt, q1, _ = validate_and_normalize_packet(
        {
            "building_id": "Academic_Block_1",
            "meter_id": "MTR-ACB-01",
            "timestamp": "2026-11-26T10:00:00Z",
            "total_power_kwh": 142.5,
            "temperature_c": None,
        }
    )
    assert valid_pkt is not None
    assert q1 == "IMPUTED_VALID"
    assert valid_pkt.temperature_c == 25.0

    bad_pkt, q2, errs = validate_and_normalize_packet(
        {
            "building_id": "Academic_Block_1",
            "meter_id": "MTR-ACB-01",
            "timestamp": "not-a-timestamp",
            "total_power_kwh": -10.0,
        }
    )
    assert bad_pkt is None
    assert q2 == "INVALID"
    assert len(errs) >= 1


def test_field_adapter_safety_interlock():
    cfg = MeterEndpointConfig(
        device_id="MODBUS-ACB-01",
        building_id="Academic_Block_1",
        protocol="modbus_tcp",
        host="10.0.0.50",
        port=502,
        unit_or_object_id="1",
        authorized=False,
        allow_write=False,
    )
    adapter = ModbusTCPMeterAdapter(cfg)
    with pytest.raises(PermissionError):
        adapter.connect()
    with pytest.raises(PermissionError):
        adapter.write_setpoint("chiller_setpoint_c", 26.0, approved=False)


@pytest.mark.asyncio
async def test_embedded_mqtt_broker_pubsub():
    broker = EmbeddedMQTTBroker("127.0.0.1", 0)
    await broker.start()
    received = []

    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-sub")
    sub.on_message = lambda _c, _u, msg: received.append(json.loads(msg.payload.decode("utf-8")))
    sub.connect("127.0.0.1", broker.port, keepalive=15)
    sub.subscribe("campus/nexus/telemetry/+")
    sub.loop_start()

    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-pub")
    pub.connect("127.0.0.1", broker.port, keepalive=15)
    pub.loop_start()

    await asyncio.sleep(0.2)
    pub.publish("campus/nexus/telemetry/Central_Library", json.dumps({"building_id": "Central_Library", "total_power_kwh": 95.2}))
    for _ in range(20):
        if received:
            break
        await asyncio.sleep(0.1)

    pub.loop_stop()
    pub.disconnect()
    sub.loop_stop()
    sub.disconnect()
    await broker.stop()

    assert len(received) == 1
    assert received[0]["building_id"] == "Central_Library"


def test_telemetry_ingest_deduplication_and_replay():
    app = create_app()
    pw = os.environ.get("NEXUS_DEFAULT_PASSWORD", "NexusLocal#2026")
    with TestClient(app) as client:
        token = client.post("/api/v1/auth/login", json={"username": "operator", "password": pw}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        ts = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        body = {
            "building_id": "Central_Library",
            "timestamp": ts,
            "total_power_kwh": 118.4,
            "solar_generation_kwh": 22.1,
            "temperature_c": 27.5,
            "occupancy_rate": 0.72,
            "data_source": "simulated_iot",
        }
        t0 = time.perf_counter()
        r1 = client.post("/api/v1/telemetry/ingest", json=body, headers=headers)
        latency = time.perf_counter() - t0
        assert r1.status_code == 200
        assert r1.json()["status"] == "persisted"
        assert latency < 2.0

        # Exact duplicate reading must be deduplicated cleanly
        r2 = client.post("/api/v1/telemetry/ingest", json=body, headers=headers)
        assert r2.status_code == 200
        assert r2.json()["status"] == "duplicate_dropped"

        # Switch to replay_historical and emit tick
        ctrl = client.post("/api/v1/telemetry/control", json={"mode": "replay_historical", "simulation_speed": 2.0}, headers=headers)
        assert ctrl.status_code == 200
        tick = client.post("/api/v1/telemetry/tick", headers=headers)
        assert tick.status_code == 200
        assert tick.json()["emitted"] == 8
        assert tick.json()["mode"] == "replay_historical"

        # Switch back to simulated_iot
        client.post("/api/v1/telemetry/control", json={"mode": "simulated_iot", "simulation_speed": 1.0}, headers=headers)

        live = client.get("/api/v1/telemetry/live?limit=20")
        assert live.status_code == 200
        assert live.json()["count"] >= 8
