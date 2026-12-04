"""Real-Time Telemetry Manager: MQTT Pub/Sub, Validation, Deduplication, Recovery & Streaming."""

import asyncio
from datetime import datetime, timezone
import json
import logging
import time
from typing import Any, Dict, List, Optional
import paho.mqtt.client as mqtt
from sqlalchemy import func

from backend.config import get_settings
from backend.database import session_scope
from backend.db_models import Building, TelemetryLive
from backend.ws_hub import ws_hub
from telemetry.mqtt_broker import EmbeddedMQTTBroker
from telemetry.validation import compute_event_id, validate_and_normalize_packet
from telemetry.virtual_meters import VirtualCampusMeters

logger = logging.getLogger("campus_nexus.telemetry")


class TelemetryService:
    """Manages virtual meters, MQTT broker/client pub-sub, validation, deduplication, and live persistence."""

    def __init__(self):
        self.settings = get_settings()
        self.meters = VirtualCampusMeters()
        self.broker = EmbeddedMQTTBroker(self.settings.mqtt_host, self.settings.mqtt_port)
        self._mqtt_pub: Optional[mqtt.Client] = None
        self._mqtt_sub: Optional[mqtt.Client] = None
        self._mqtt_connected = False
        self._running = False
        self._bg_task: Optional[asyncio.Task] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._last_valid: Dict[str, Dict[str, Any]] = {}
        self._seen_events: set[str] = set()
        self._registered_devices: Dict[str, Dict[str, Any]] = {}
        self.stats: Dict[str, Any] = {
            "packets_received": 0,
            "packets_persisted": 0,
            "duplicates_dropped": 0,
            "invalid_rejected": 0,
            "imputed_packets": 0,
            "reconnect_attempts": 0,
            "last_latency_ms": 0.0,
            "mqtt_connected": False,
        }

    def _init_device_registry(self) -> None:
        with session_scope() as db:
            for b in db.query(Building).all():
                self._registered_devices[b.meter_id] = {
                    "meter_id": b.meter_id,
                    "building_id": b.building_id,
                    "building_name": b.name,
                    "protocol": "mqtt",
                    "topic": f"campus/nexus/telemetry/{b.building_id}",
                    "schema_version": "1.0",
                    "status": "online",
                    "data_source": self.meters.mode,
                }

    def register_device(self, meter_id: str, building_id: str, protocol: str = "mqtt") -> Dict[str, Any]:
        entry = {
            "meter_id": meter_id,
            "building_id": building_id,
            "building_name": building_id.replace("_", " "),
            "protocol": protocol,
            "topic": f"campus/nexus/telemetry/{building_id}",
            "schema_version": "1.0",
            "status": "registered",
            "data_source": "authorized_meter" if protocol != "mqtt" else self.meters.mode,
        }
        self._registered_devices[meter_id] = entry
        return entry

    def _connect_mqtt(self) -> None:
        if not self.settings.mqtt_enabled:
            return
        try:
            sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nexus-telemetry-sub")
            pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nexus-telemetry-pub")

            def _on_connect(client, _userdata, _flags, reason_code, _properties=None):
                if str(reason_code) == "Success" or getattr(reason_code, "value", 0) == 0:
                    self._mqtt_connected = True
                    self.stats["mqtt_connected"] = True
                    client.subscribe("campus/nexus/telemetry/+", qos=0)

            def _on_disconnect(_client, _userdata, _flags, _reason_code, _properties=None):
                self._mqtt_connected = False
                self.stats["mqtt_connected"] = False

            def _on_message(_client, _userdata, msg):
                try:
                    raw = json.loads(msg.payload.decode("utf-8"))
                    if self._loop and self._loop.is_running():
                        asyncio.run_coroutine_threadsafe(self.ingest_packet(raw), self._loop)
                except Exception as exc:
                    logger.warning("Malformed MQTT message on %s: %s", msg.topic, exc)

            sub.on_connect = _on_connect
            sub.on_disconnect = _on_disconnect
            sub.on_message = _on_message
            sub.connect(self.settings.mqtt_host, self.broker.port, keepalive=30)
            sub.loop_start()

            pub.connect(self.settings.mqtt_host, self.broker.port, keepalive=30)
            pub.loop_start()
            self._mqtt_sub = sub
            self._mqtt_pub = pub
            self._mqtt_connected = True
            self.stats["mqtt_connected"] = True
        except Exception as exc:
            self.stats["reconnect_attempts"] += 1
            self._mqtt_connected = False
            self.stats["mqtt_connected"] = False
            logger.warning("MQTT connection fallback to direct async ingestion: %s", exc)

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._init_device_registry()
        with session_scope() as db:
            latest = db.query(func.max(TelemetryLive.timestamp)).filter_by(data_source="simulated_iot").scalar()
            if latest is not None:
                self.meters.resume_after(latest)
        if self.settings.mqtt_enabled:
            await self.broker.start()
            self._connect_mqtt()
        self._running = True
        self._bg_task = asyncio.create_task(self._stream_loop())

    async def stop(self) -> None:
        self._running = False
        if self._bg_task:
            self._bg_task.cancel()
            try:
                await self._bg_task
            except asyncio.CancelledError:
                pass
        for client in (self._mqtt_pub, self._mqtt_sub):
            if client is not None:
                try:
                    client.loop_stop()
                    client.disconnect()
                except Exception:
                    pass
        await self.broker.stop()

    async def _stream_loop(self) -> None:
        while self._running:
            try:
                await self.emit_tick(use_mqtt=True)
            except Exception as exc:
                logger.warning("Telemetry stream loop warning: %s", exc)
            delay = max(0.25, self.settings.telemetry_interval_seconds / max(self.meters.simulation_speed, 0.25))
            await asyncio.sleep(delay)

    async def emit_tick(self, use_mqtt: bool = False) -> Dict[str, Any]:
        """Generate one tick across all 8 virtual meters and publish/ingest."""
        batch = self.meters.next_batch()
        persisted = 0
        for pkt in batch:
            if use_mqtt and self._mqtt_pub is not None and self._mqtt_connected:
                topic = f"campus/nexus/telemetry/{pkt['building_id']}"
                pkt["_published_at"] = time.perf_counter()
                info = self._mqtt_pub.publish(topic, json.dumps(pkt), qos=0)
                if info.rc == mqtt.MQTT_ERR_SUCCESS:
                    persisted += 1
                    continue
            res = await self.ingest_packet(pkt)
            if res["status"] == "persisted":
                persisted += 1
        return {"emitted": len(batch), "queued_or_persisted": persisted, "mode": self.meters.mode}

    async def ingest_packet(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Validate, deduplicate, persist, and broadcast a single telemetry reading."""
        t0 = time.perf_counter()
        self.stats["packets_received"] += 1
        pub_t = raw.pop("_published_at", None)

        pkt, quality, warnings = validate_and_normalize_packet(raw, self._last_valid)
        if pkt is None:
            self.stats["invalid_rejected"] += 1
            return {"status": "rejected", "quality": "INVALID", "errors": warnings}

        if quality == "IMPUTED_VALID":
            self.stats["imputed_packets"] += 1

        event_id = compute_event_id(pkt.building_id, pkt.meter_id, pkt.timestamp)
        if event_id in self._seen_events:
            self.stats["duplicates_dropped"] += 1
            return {"status": "duplicate_dropped", "event_id": event_id}

        with session_scope() as db:
            exists = db.query(TelemetryLive.id).filter(TelemetryLive.event_id == event_id).first()
            if exists:
                self._seen_events.add(event_id)
                self.stats["duplicates_dropped"] += 1
                return {"status": "duplicate_dropped", "event_id": event_id}

            row = TelemetryLive(
                event_id=event_id,
                timestamp=pkt.timestamp,
                building_id=pkt.building_id,
                meter_id=pkt.meter_id,
                data_source=pkt.data_source,
                schema_version=pkt.schema_version,
                total_power_kwh=pkt.total_power_kwh,
                active_power_kw=pkt.active_power_kw,
                voltage_v=pkt.voltage_v,
                current_a=pkt.current_a,
                power_factor=pkt.power_factor,
                solar_generation_kwh=pkt.solar_generation_kwh,
                hvac_power_kwh=pkt.hvac_power_kwh,
                lighting_power_kwh=pkt.lighting_power_kwh,
                equipment_power_kwh=pkt.equipment_power_kwh,
                temperature_c=pkt.temperature_c,
                humidity_pct=pkt.humidity_pct,
                occupancy_rate=pkt.occupancy_rate,
                battery_soc_pct=pkt.battery_soc_pct,
                quality_status=quality,
            )
            db.add(row)

        self._seen_events.add(event_id)
        if len(self._seen_events) > 25000:
            self._seen_events = set(list(self._seen_events)[-10000:])

        self._last_valid[pkt.building_id] = pkt.model_dump()
        self.stats["packets_persisted"] += 1
        latency_ms = round(((time.perf_counter() - pub_t) if pub_t else (time.perf_counter() - t0)) * 1000.0, 2)
        self.stats["last_latency_ms"] = latency_ms

        payload = {
            "event_id": event_id,
            "building_id": pkt.building_id,
            "meter_id": pkt.meter_id,
            "timestamp": pkt.timestamp.isoformat(),
            "data_source": pkt.data_source,
            "total_power_kwh": pkt.total_power_kwh,
            "solar_generation_kwh": pkt.solar_generation_kwh,
            "net_grid_kwh": round(max(0.0, pkt.total_power_kwh - pkt.solar_generation_kwh), 3),
            "voltage_v": pkt.voltage_v,
            "power_factor": pkt.power_factor,
            "battery_soc_pct": pkt.battery_soc_pct,
            "temperature_c": pkt.temperature_c,
            "occupancy_rate": pkt.occupancy_rate,
            "quality_status": quality,
            "latency_ms": latency_ms,
        }
        await ws_hub.broadcast("telemetry", "reading", payload)
        return {"status": "persisted", "event_id": event_id, "quality": quality, "latency_ms": latency_ms, "warnings": warnings}


telemetry_service = TelemetryService()
