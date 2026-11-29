"""Authorized Field-Bus & Smart Meter Integration Adapters (Read-Only by Default).

Provides standard adapter contracts for Modbus TCP, BACnet/IP, MQTT, and Smart Meter APIs.
Physical control / write commands are strictly blocked unless explicitly authorized,
human-approved, and validated against independent safety interlocks.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class MeterEndpointConfig:
    device_id: str
    building_id: str
    protocol: str  # "mqtt" | "modbus_tcp" | "bacnet_ip" | "smart_meter_rest"
    host: str
    port: int
    unit_or_object_id: str
    authorized: bool = False
    allow_write: bool = False  # Enforced False by default


class FieldProtocolAdapter(ABC):
    """Abstract base adapter for authorized campus meter integration."""

    def __init__(self, config: MeterEndpointConfig):
        self.config = config
        self.connected = False

    @abstractmethod
    def connect(self) -> bool:
        ...

    @abstractmethod
    def read_telemetry(self) -> Dict[str, Any]:
        ...

    def write_setpoint(self, register: str, value: float, approved: bool = False) -> Dict[str, Any]:
        if not self.config.authorized or not self.config.allow_write or not approved:
            raise PermissionError(
                f"Physical actuation blocked on {self.config.device_id} ({self.config.protocol}): "
                "physical_control_enabled=False or missing explicit human authorization."
            )
        return {"status": "blocked_in_local_mode", "register": register, "value": value}


class ModbusTCPMeterAdapter(FieldProtocolAdapter):
    """Stubbed/read-only Modbus TCP holding-register meter adapter requiring explicit authorization."""

    def connect(self) -> bool:
        if not self.config.authorized:
            raise PermissionError("Unauthorized Modbus TCP endpoint cannot be polled.")
        self.connected = False  # Real pyModbus client connects only to authorized campus gateways
        return self.connected

    def read_telemetry(self) -> Dict[str, Any]:
        if not self.config.authorized:
            raise PermissionError("Unauthorized Modbus TCP endpoint.")
        raise RuntimeError("No authorized physical Modbus TCP gateway configured in local environment.")


class BACnetIPMeterAdapter(FieldProtocolAdapter):
    """Stubbed/read-only BACnet/IP BMS analog-input adapter requiring explicit authorization."""

    def connect(self) -> bool:
        if not self.config.authorized:
            raise PermissionError("Unauthorized BACnet/IP endpoint cannot be polled.")
        self.connected = False
        return self.connected

    def read_telemetry(self) -> Dict[str, Any]:
        if not self.config.authorized:
            raise PermissionError("Unauthorized BACnet/IP endpoint.")
        raise RuntimeError("No authorized physical BACnet/IP router configured in local environment.")


class MQTTGatewayAdapter(FieldProtocolAdapter):
    """MQTT smart meter topic adapter supporting simulated and authorized topics."""

    def connect(self) -> bool:
        self.connected = True
        return True

    def read_telemetry(self) -> Dict[str, Any]:
        return {"protocol": "mqtt", "topic": f"campus/nexus/telemetry/{self.config.building_id}", "status": "listening"}


def list_supported_adapters() -> List[Dict[str, Any]]:
    return [
        {"protocol": "mqtt", "status": "active_local_virtual", "write_enabled": False},
        {"protocol": "smart_meter_csv_rest", "status": "active_upload_api", "write_enabled": False},
        {"protocol": "modbus_tcp", "status": "ready_requires_authorized_gateway", "write_enabled": False},
        {"protocol": "bacnet_ip", "status": "ready_requires_authorized_gateway", "write_enabled": False},
    ]
