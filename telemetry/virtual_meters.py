"""Virtual IoT Smart Meters supporting Real-Time Simulation & Historical Replay."""

from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Literal, Optional
import numpy as np
import pandas as pd

from backend.config import LEGACY_WEBAPP_DIR
from backend.legacy_bridge import load_preserved_academic_benchmarks


class VirtualCampusMeters:
    """Generates or replays timestamped 8-building telemetry with sub-meters, weather, and BESS SoC."""

    def __init__(self, seed: int = 42):
        self.rng = np.random.default_rng(seed)
        self.mode: Literal["simulated_iot", "replay_historical"] = "simulated_iot"
        self.simulation_speed: float = 1.0
        self.battery_soc_pct: float = 56.0
        self._replay_df: Optional[pd.DataFrame] = None
        self._replay_cursor: int = 0
        self._sim_clock: datetime = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        self._injected_fault: Optional[Dict[str, Any]] = None

        raw_path = LEGACY_WEBAPP_DIR / "data" / "raw_campus_energy_data.csv"
        if raw_path.exists():
            # Load compact tail for rapid replay mode without holding full memory redundantly
            self._replay_df = pd.read_csv(raw_path, parse_dates=["timestamp"]).sort_values(["timestamp", "building_id"]).reset_index(drop=True)
            self._unique_timestamps = self._replay_df["timestamp"].drop_duplicates().sort_values().tolist()
            self._replay_idx = max(0, len(self._unique_timestamps) - 168)
        else:
            self._unique_timestamps = []
            self._replay_idx = 0

        from backend.seed import BUILDING_PROFILES
        self.profiles = BUILDING_PROFILES

    def resume_after(self, timestamp: datetime) -> None:
        saved = timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc)
        self._sim_clock = max(self._sim_clock, saved)

    def set_fault_injection(self, building_id: str, fault_type: str, multiplier: float = 1.6) -> None:
        self._injected_fault = {"building_id": building_id, "fault_type": fault_type, "multiplier": multiplier}

    def clear_fault_injection(self) -> None:
        self._injected_fault = None

    def next_batch(self) -> List[Dict[str, Any]]:
        """Produce one synchronized hourly tick across all 8 campus buildings."""
        if self.mode == "replay_historical" and self._replay_df is not None and len(self._unique_timestamps) > 0:
            ts = self._unique_timestamps[self._replay_idx % len(self._unique_timestamps)]
            self._replay_idx += 1
            rows = self._replay_df[self._replay_df["timestamp"] == ts]
            batch = []
            for _, r in rows.iterrows():
                b_id = str(r["building_id"])
                p = self.profiles.get(b_id, {})
                v = float(r.get("voltage_v", 415.0))
                pf = float(r.get("power_factor", 0.95))
                kw = float(r["total_power_kwh"])
                curr = (kw * 1000.0) / (1.73205 * max(v, 100.0) * max(pf, 0.3))
                batch.append(
                    {
                        "schema_version": "1.0",
                        "building_id": b_id,
                        "meter_id": p.get("meter_id", f"MTR-{b_id[:3].upper()}"),
                        "timestamp": pd.Timestamp(ts).tz_localize("UTC").isoformat() if pd.Timestamp(ts).tzinfo is None else pd.Timestamp(ts).isoformat(),
                        "data_source": "replay_historical",
                        "total_power_kwh": round(kw, 3),
                        "active_power_kw": round(kw, 3),
                        "voltage_v": round(v, 2),
                        "current_a": round(curr, 2),
                        "power_factor": round(pf, 3),
                        "solar_generation_kwh": round(float(r.get("solar_generation_kwh", 0.0)), 3),
                        "hvac_power_kwh": round(float(r.get("hvac_power_kwh", kw * 0.45)), 3),
                        "lighting_power_kwh": round(float(r.get("lighting_power_kwh", kw * 0.2)), 3),
                        "equipment_power_kwh": round(float(r.get("equipment_power_kwh", kw * 0.35)), 3),
                        "temperature_c": round(float(r.get("temperature_c", 25.0)), 2),
                        "humidity_pct": round(float(r.get("humidity_pct", 60.0)), 2),
                        "occupancy_rate": round(float(r.get("occupancy_rate", 0.5)), 3),
                        "battery_soc_pct": round(self.battery_soc_pct, 2),
                    }
                )
            return batch

        # Simulated real-time IoT stream stepping forward cleanly
        self._sim_clock += timedelta(hours=1)
        ts = self._sim_clock
        h = ts.hour
        doy = ts.timetuple().tm_yday
        is_wk = 1 if ts.weekday() >= 5 else 0

        temp = 26.0 + 9.0 * math.sin(2 * math.pi * (doy - 100) / 365.25) + 5.0 * math.sin(2 * math.pi * (h - 9) / 24.0) + float(self.rng.normal(0, 0.7))
        humidity = float(np.clip(70.0 - 0.65 * (temp - 25.0) + self.rng.normal(0, 2.0), 20.0, 96.0))
        solar_rad = max(0.0, 920.0 * math.sin(math.pi * (h - 6) / 12.0)) if 6 <= h <= 18 else 0.0
        cdh = max(0.0, temp - 22.0)

        # Update battery SoC gently (charges midday solar, discharges 17-22 peak)
        if 10 <= h <= 15:
            self.battery_soc_pct = min(92.0, self.battery_soc_pct + 4.5)
        elif 17 <= h <= 21:
            self.battery_soc_pct = max(18.0, self.battery_soc_pct - 5.2)

        batch: List[Dict[str, Any]] = []
        for b_id, p in self.profiles.items():
            btype = p["type"]
            if btype == "Academic":
                occ = 0.8 * math.sin(math.pi * (h - 8) / 9.0) if 8 <= h <= 17 else 0.06
                if is_wk:
                    occ *= 0.15
            elif btype == "Library":
                occ = 0.45 + 0.35 * math.sin(math.pi * (h - 7) / 16.0) if 7 <= h <= 23 else 0.08
            elif btype == "Residential":
                occ = 0.84 if (h >= 18 or h <= 8) else 0.25
                if is_wk:
                    occ = min(1.0, occ * 1.15)
            elif btype == "Commercial":
                occ = min(1.0, math.exp(-0.5 * ((h - 8) / 1.1) ** 2) * 0.85 + math.exp(-0.5 * ((h - 13) / 1.2) ** 2) * 0.95 + math.exp(-0.5 * ((h - 20) / 1.2) ** 2) * 0.9)
            elif btype == "Research":
                occ = 0.76 if 9 <= h <= 20 else 0.58
            elif btype == "Recreation":
                occ = min(1.0, math.exp(-0.5 * ((h - 7.5) / 1.3) ** 2) * 0.65 + math.exp(-0.5 * ((h - 18.5) / 1.8) ** 2) * 0.9)
            else:
                occ = 0.72 if 9 <= h <= 17 else 0.06
                if is_wk:
                    occ *= 0.2

            occ = float(np.clip(occ + self.rng.normal(0, 0.025), 0.02, 1.0))
            hvac = p["base_load_kw"] * p["hvac_sensitivity"] + cdh * (p["area_sqm"] / 1000.0) * 0.45 * (0.3 + 0.7 * occ)
            light = p["base_load_kw"] * 0.25 + occ * (p["area_sqm"] / 1000.0) * 1.8 * (0.4 if solar_rad > 100 else 1.0)
            equip = p["base_load_kw"] * (0.55 if btype == "Research" else 0.30) + occ * (p["area_sqm"] / 1000.0) * (3.4 if btype == "Research" else 2.2)
            total = max(p["base_load_kw"] * 0.5, hvac + light + equip + float(self.rng.normal(0, 1.4)))

            v = 415.0 + float(self.rng.normal(0, 2.5))
            pf = float(np.clip(0.96 - 0.04 * (hvac / max(total, 1.0)) + self.rng.normal(0, 0.006), 0.74, 0.99))

            if self._injected_fault and self._injected_fault["building_id"] == b_id:
                mult = float(self._injected_fault["multiplier"])
                ftype = self._injected_fault["fault_type"]
                if ftype == "phase_sag":
                    v -= 35.0
                    pf = max(0.72, pf - 0.14)
                    total *= 0.5
                elif ftype == "lighting_creep":
                    light += p["base_load_kw"] * 1.2
                    total += p["base_load_kw"] * 1.2
                else:
                    hvac *= mult
                    total = hvac + light + equip

            solar_kwh = p["rooftop_solar_kwp"] * (solar_rad / 1000.0) * 0.82 * max(0.82, 1.0 - 0.004 * max(0.0, temp - 25.0))
            curr = (total * 1000.0) / (1.73205 * max(v, 100.0) * max(pf, 0.3))

            batch.append(
                {
                    "schema_version": "1.0",
                    "building_id": b_id,
                    "meter_id": p["meter_id"],
                    "timestamp": ts.isoformat(),
                    "data_source": "simulated_iot",
                    "total_power_kwh": round(total, 3),
                    "active_power_kw": round(total, 3),
                    "voltage_v": round(v, 2),
                    "current_a": round(curr, 2),
                    "power_factor": round(pf, 3),
                    "solar_generation_kwh": round(solar_kwh, 3),
                    "hvac_power_kwh": round(hvac, 3),
                    "lighting_power_kwh": round(light, 3),
                    "equipment_power_kwh": round(equip, 3),
                    "temperature_c": round(temp, 2),
                    "humidity_pct": round(humidity, 2),
                    "occupancy_rate": round(occ, 3),
                    "battery_soc_pct": round(self.battery_soc_pct, 2),
                }
            )
        return batch
