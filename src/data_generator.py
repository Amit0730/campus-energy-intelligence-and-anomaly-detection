"""
Campus Energy Dataset Generator
Generates realistic multi-building hourly energy consumption data with weather,
operational calendar, occupancy profiles, rooftop solar, ToU tariffs, power quality,
named academic events, and labeled anomaly scenarios.
"""

import numpy as np
import pandas as pd
from typing import Dict

from src.tariff_engine import enrich_energy_telemetry


BUILDING_PROFILES: Dict[str, dict] = {
    "Academic_Block_1": {
        "area_sqm": 25000,
        "base_load_kw": 45.0,
        "peak_multiplier": 4.5,
        "hvac_sensitivity": 0.45,
        "type": "Academic",
        "primary_hours": (8, 18),
        "weekend_factor": 0.15,
        "vacation_factor": 0.20,
        "exam_factor": 1.25,
        "meter_id": "MTR-ACB-01",
        "commissioning_year": 2016,
        "connected_load_kw": 520.0,
        "chiller_tons": 180,
        "rooftop_solar_kwp": 140.0,
        "cmd_limit_kva": 460.0,
        "ecbc_target_eui": 95.0,
        "tariff_category": "HT-Institutional",
        "zone_label": "North Academic Quad",
    },
    "Central_Library": {
        "area_sqm": 12000,
        "base_load_kw": 30.0,
        "peak_multiplier": 3.2,
        "hvac_sensitivity": 0.35,
        "type": "Library",
        "primary_hours": (7, 23),
        "weekend_factor": 0.75,
        "vacation_factor": 0.40,
        "exam_factor": 1.65,
        "meter_id": "MTR-LIB-02",
        "commissioning_year": 2018,
        "connected_load_kw": 290.0,
        "chiller_tons": 110,
        "rooftop_solar_kwp": 85.0,
        "cmd_limit_kva": 240.0,
        "ecbc_target_eui": 110.0,
        "tariff_category": "HT-Institutional",
        "zone_label": "Central Knowledge Spine",
    },
    "Hostel_Girls_Block": {
        "area_sqm": 18000,
        "base_load_kw": 25.0,
        "peak_multiplier": 3.0,
        "hvac_sensitivity": 0.25,
        "type": "Residential",
        "primary_hours": (17, 24),
        "weekend_factor": 1.30,
        "vacation_factor": 0.15,
        "exam_factor": 1.35,
        "meter_id": "MTR-HGB-03",
        "commissioning_year": 2015,
        "connected_load_kw": 340.0,
        "chiller_tons": 90,
        "rooftop_solar_kwp": 95.0,
        "cmd_limit_kva": 280.0,
        "ecbc_target_eui": 85.0,
        "tariff_category": "HT-Residential",
        "zone_label": "West Residential Sector",
    },
    "Hostel_Boys_Block": {
        "area_sqm": 22000,
        "base_load_kw": 32.0,
        "peak_multiplier": 3.1,
        "hvac_sensitivity": 0.28,
        "type": "Residential",
        "primary_hours": (17, 24),
        "weekend_factor": 1.35,
        "vacation_factor": 0.15,
        "exam_factor": 1.30,
        "meter_id": "MTR-HBB-04",
        "commissioning_year": 2014,
        "connected_load_kw": 410.0,
        "chiller_tons": 110,
        "rooftop_solar_kwp": 110.0,
        "cmd_limit_kva": 340.0,
        "ecbc_target_eui": 85.0,
        "tariff_category": "HT-Residential",
        "zone_label": "East Residential Sector",
    },
    "Dining_Hall_Mess": {
        "area_sqm": 8000,
        "base_load_kw": 20.0,
        "peak_multiplier": 5.0,
        "hvac_sensitivity": 0.30,
        "type": "Commercial",
        "primary_hours": (6, 22),
        "weekend_factor": 1.10,
        "vacation_factor": 0.10,
        "exam_factor": 1.15,
        "meter_id": "MTR-DHM-05",
        "commissioning_year": 2017,
        "connected_load_kw": 220.0,
        "chiller_tons": 65,
        "rooftop_solar_kwp": 60.0,
        "cmd_limit_kva": 180.0,
        "ecbc_target_eui": 145.0,
        "tariff_category": "HT-Commercial",
        "zone_label": "Central Commons",
    },
    "Research_Data_Center": {
        "area_sqm": 6500,
        "base_load_kw": 68.0,
        "peak_multiplier": 2.1,
        "hvac_sensitivity": 0.55,
        "type": "Research",
        "primary_hours": (0, 24),
        "weekend_factor": 0.88,
        "vacation_factor": 0.78,
        "exam_factor": 1.10,
        "meter_id": "MTR-RDC-06",
        "commissioning_year": 2021,
        "connected_load_kw": 360.0,
        "chiller_tons": 160,
        "rooftop_solar_kwp": 75.0,
        "cmd_limit_kva": 260.0,
        "ecbc_target_eui": 240.0,
        "tariff_category": "HT-Institutional",
        "zone_label": "Innovation & HPC Wing",
    },
    "Sports_Complex": {
        "area_sqm": 14000,
        "base_load_kw": 18.0,
        "peak_multiplier": 4.2,
        "hvac_sensitivity": 0.22,
        "type": "Recreation",
        "primary_hours": (6, 21),
        "weekend_factor": 1.35,
        "vacation_factor": 0.45,
        "exam_factor": 0.65,
        "meter_id": "MTR-SPC-07",
        "commissioning_year": 2019,
        "connected_load_kw": 280.0,
        "chiller_tons": 70,
        "rooftop_solar_kwp": 160.0,
        "cmd_limit_kva": 220.0,
        "ecbc_target_eui": 75.0,
        "tariff_category": "HT-Institutional",
        "zone_label": "South Athletics Park",
    },
    "Admin_Auditorium": {
        "area_sqm": 10500,
        "base_load_kw": 22.0,
        "peak_multiplier": 3.6,
        "hvac_sensitivity": 0.40,
        "type": "Administrative",
        "primary_hours": (9, 17),
        "weekend_factor": 0.25,
        "vacation_factor": 0.55,
        "exam_factor": 1.05,
        "meter_id": "MTR-ADM-08",
        "commissioning_year": 2013,
        "connected_load_kw": 260.0,
        "chiller_tons": 95,
        "rooftop_solar_kwp": 90.0,
        "cmd_limit_kva": 210.0,
        "ecbc_target_eui": 90.0,
        "tariff_category": "HT-Institutional",
        "zone_label": "Main Gate Plaza",
    },
}


def generate_building_metadata_df() -> pd.DataFrame:
    """Return structured asset & electrical metadata table for all campus facilities."""
    rows = []
    for name, p in BUILDING_PROFILES.items():
        rows.append(
            {
                "building_id": name,
                "building_name": name.replace("_", " "),
                "building_type": p["type"],
                "zone_label": p["zone_label"],
                "meter_id": p["meter_id"],
                "commissioning_year": p["commissioning_year"],
                "area_sqm": p["area_sqm"],
                "connected_load_kw": p["connected_load_kw"],
                "chiller_tons": p["chiller_tons"],
                "rooftop_solar_kwp": p["rooftop_solar_kwp"],
                "cmd_limit_kva": p["cmd_limit_kva"],
                "ecbc_target_eui": p["ecbc_target_eui"],
                "tariff_category": p["tariff_category"],
                "primary_hours": f"{p['primary_hours'][0]:02d}:00-{p['primary_hours'][1]:02d}:00",
            }
        )
    return pd.DataFrame(rows)


def generate_campus_events_df() -> pd.DataFrame:
    """Return named academic calendar periods, weather advisories, and campus events (2024-2025)."""
    events = [
        ("2024-01-01", "2024-01-05", "Winter Break (Cont.)", "Vacation", "Low (-65% academic load)", "Reduced hostel occupancy and minimal lecture hall demand."),
        ("2024-01-26", "2024-01-26", "Republic Day Holiday", "Holiday", "Low (-40% daytime load)", "Official university holiday; residential and server loads remain active."),
        ("2024-03-05", "2024-03-15", "Spring Mid-Term Exams", "Exam", "High (+25% to +65% study load)", "Extended Central Library hours and hostel late-night study demand."),
        ("2024-05-04", "2024-05-19", "Spring End-Term Exams", "Exam", "High (+35% cooling & study)", "Peak exam density coinciding with late-spring ambient heat."),
        ("2024-05-20", "2024-05-28", "Summer Heatwave Advisory", "Weather", "Peak HVAC (+20% chiller draw)", "Extreme afternoon temperatures above 40 C driving peak cooling demand."),
        ("2024-06-01", "2024-07-19", "Summer Vacation", "Vacation", "Low (Baseload + Research)", "Most hostels and lecture halls closed; Research Data Center stays active."),
        ("2024-09-20", "2024-09-22", "Annual Campus Tech Fest", "Event", "Surge (+30% Auditorium/Sports)", "High evening load in Admin Auditorium, Sports Complex, and Dining Hall."),
        ("2024-10-02", "2024-10-12", "Fall Mid-Term Exams", "Exam", "High (+30% Library/Hostel)", "Mid-semester assessments increasing evening lighting and HVAC runtime."),
        ("2024-11-30", "2024-12-15", "Fall End-Term Exams", "Exam", "High (+35% study demand)", "Winter end-term examinations across academic and residential zones."),
        ("2024-12-20", "2025-01-05", "Winter Break", "Vacation", "Low (-60% campus load)", "Year-end academic recess across campus buildings."),
        ("2025-01-26", "2025-01-26", "Republic Day Holiday", "Holiday", "Low (-40% daytime load)", "Official campus holiday."),
        ("2025-03-06", "2025-03-16", "Spring Mid-Term Exams", "Exam", "High (+25% to +65% study load)", "Extended library and residential evening usage."),
        ("2025-05-05", "2025-05-20", "Spring End-Term Exams", "Exam", "High (+35% cooling & study)", "End-of-semester assessment load during early summer."),
        ("2025-05-22", "2025-05-30", "Summer Heatwave Advisory", "Weather", "Peak HVAC (+20% chiller draw)", "Sustained peak ambient temperature stress on central chillers."),
        ("2025-06-01", "2025-07-20", "Summer Vacation", "Vacation", "Low (Baseload + Research)", "Academic break with reduced HVAC schedules except Research IT."),
        ("2025-09-19", "2025-09-21", "Annual Campus Tech Fest", "Event", "Surge (+30% Auditorium/Sports)", "Multi-venue student festival raising evening peak kVA."),
        ("2025-10-02", "2025-10-12", "Fall Mid-Term Exams", "Exam", "High (+30% Library/Hostel)", "Fall mid-semester assessment cycle."),
        ("2025-12-01", "2025-12-16", "Fall End-Term Exams", "Exam", "High (+35% study demand)", "Final fall examinations."),
        ("2025-12-20", "2025-12-31", "Winter Break", "Vacation", "Low (-60% campus load)", "Year-end academic break."),
    ]
    return pd.DataFrame(
        events,
        columns=["start_date", "end_date", "event_name", "category", "expected_load_impact", "description"],
    )


def generate_weather_series(date_range: pd.DatetimeIndex, seed: int = 42) -> pd.DataFrame:
    """Generates synthetic hourly realistic weather data."""
    rng = np.random.default_rng(seed)
    n = len(date_range)

    day_of_year = date_range.dayofyear.values
    hour = date_range.hour.values

    # Seasonal yearly temperature curve (Northern Hemisphere campus climate)
    seasonal_temp = 26.0 + 12.0 * np.sin(2 * np.pi * (day_of_year - 100) / 365.25)
    # Diurnal temperature cycle: coolest at 5am, warmest at 3pm (15:00)
    diurnal_temp = 5.5 * np.sin(2 * np.pi * (hour - 9) / 24)
    weather_noise = rng.normal(0, 1.8, size=n)
    temperature = np.clip(seasonal_temp + diurnal_temp + weather_noise, 4.0, 46.0)

    # Humidity is negatively correlated with temperature, with monsoon boost in Jul-Aug
    monsoon_boost = 15.0 * np.exp(-0.5 * ((day_of_year - 210) / 30) ** 2)
    humidity = 70.0 - 0.7 * (temperature - 25.0) + monsoon_boost + rng.normal(0, 4.0, size=n)
    humidity = np.clip(humidity, 18.0, 98.0)

    # Solar Radiation (W/m2) - 0 at night, peaks at solar noon (hour 12-13)
    solar_base = np.maximum(0, np.sin(np.pi * (hour - 6) / 12))
    cloud_cover = rng.uniform(0.7, 1.0, size=n)
    solar_radiation = 950.0 * solar_base * cloud_cover * np.where((hour >= 6) & (hour <= 18), 1.0, 0.0)

    # Wind Speed (m/s)
    wind_speed = np.clip(rng.weibull(2.0, size=n) * 3.5 + 0.5 * np.sin(2 * np.pi * hour / 24), 0.5, 18.0)

    return pd.DataFrame(
        {
            "timestamp": date_range,
            "temperature_c": np.round(temperature, 2),
            "humidity_pct": np.round(humidity, 2),
            "solar_radiation_wm2": np.round(solar_radiation, 2),
            "wind_speed_ms": np.round(wind_speed, 2),
        }
    )


def generate_campus_dataset(
    start_date: str = "2024-01-01 00:00:00",
    end_date: str = "2025-12-31 23:00:00",
    seed: int = 42,
    anomaly_rate: float = 0.025,
) -> pd.DataFrame:
    """Generates complete multi-building campus hourly dataset with anomalies and telemetry."""
    rng = np.random.default_rng(seed)
    date_range = pd.date_range(start=start_date, end=end_date, freq="h")

    weather_df = generate_weather_series(date_range, seed=seed)
    all_building_records = []

    for building_name, profile in BUILDING_PROFILES.items():
        b_df = weather_df.copy()
        b_df["building_id"] = building_name
        b_df["building_type"] = profile["type"]
        b_df["area_sqm"] = profile["area_sqm"]

        timestamps = b_df["timestamp"]
        b_df["hour"] = timestamps.dt.hour
        b_df["day_of_week"] = timestamps.dt.dayofweek
        b_df["day_name"] = timestamps.dt.day_name()
        b_df["month"] = timestamps.dt.month
        b_df["is_weekend"] = (b_df["day_of_week"] >= 5).astype(int)

        day_of_year = timestamps.dt.dayofyear
        is_exam = (
            ((day_of_year >= 65) & (day_of_year <= 75))
            | ((day_of_year >= 125) & (day_of_year <= 140))
            | ((day_of_year >= 275) & (day_of_year <= 285))
            | ((day_of_year >= 335) & (day_of_year <= 350))
        ).astype(int)
        b_df["is_exam_week"] = is_exam

        is_vacation = (
            ((day_of_year >= 152) & (day_of_year <= 201))
            | ((day_of_year >= 354) | (day_of_year <= 5))
        ).astype(int)
        b_df["is_vacation"] = is_vacation

        holidays_doy = [26, 75, 105, 227, 275, 305, 359]
        b_df["is_holiday"] = day_of_year.isin(holidays_doy).astype(int)

        # Tech fest event boost in late September (DOY 262-265)
        is_fest = ((day_of_year >= 262) & (day_of_year <= 265)).astype(int)

        # Base Occupancy Model
        occupancy = np.zeros(len(b_df))
        h = b_df["hour"].values
        is_wk = b_df["is_weekend"].values
        is_vac = b_df["is_vacation"].values
        is_ex = b_df["is_exam_week"].values
        is_hol = b_df["is_holiday"].values

        btype = profile["type"]
        if btype == "Academic":
            base_occ = np.where((h >= 8) & (h <= 17), np.sin(np.pi * (h - 8) / 9) * 0.9, 0.05)
            occupancy = base_occ * np.where(is_wk == 1, 0.10, 1.0) * np.where(is_vac == 1, 0.15, 1.0)
            occupancy = np.where(is_ex == 1, occupancy * 1.15, occupancy)
        elif btype == "Library":
            base_occ = np.where((h >= 7) & (h <= 23), 0.45 + 0.40 * np.sin(np.pi * (h - 7) / 16), 0.08)
            occupancy = base_occ * np.where(is_vac == 1, 0.35, 1.0)
            occupancy = np.where(is_ex == 1, np.minimum(1.0, occupancy * 1.5), occupancy)
        elif btype == "Residential":
            base_occ = np.where((h >= 18) | (h <= 8), 0.85, 0.25)
            occupancy = base_occ * np.where(is_wk == 1, 1.2, 1.0) * np.where(is_vac == 1, 0.20, 1.0)
        elif btype == "Commercial":
            b_peak = np.exp(-0.5 * ((h - 8.0) / 1.0) ** 2) * 0.85
            l_peak = np.exp(-0.5 * ((h - 13.0) / 1.2) ** 2) * 0.95
            d_peak = np.exp(-0.5 * ((h - 20.0) / 1.2) ** 2) * 0.90
            occupancy = np.clip(b_peak + l_peak + d_peak + 0.05, 0.02, 1.0) * np.where(is_vac == 1, 0.15, 1.0)
        elif btype == "Research":
            # Compute clusters + precision lab equipment: steady 24/7 with daytime researcher uplift
            base_occ = np.where((h >= 9) & (h <= 20), 0.78, 0.56)
            occupancy = base_occ * np.where(is_wk == 1, 0.88, 1.0) * np.where(is_vac == 1, 0.80, 1.0)
        elif btype == "Recreation":
            # Morning fitness (6-9) and late afternoon/evening athletics (16-21)
            morn = np.exp(-0.5 * ((h - 7.5) / 1.3) ** 2) * 0.65
            eve = np.exp(-0.5 * ((h - 18.5) / 1.8) ** 2) * 0.90
            occupancy = np.clip(morn + eve + 0.08, 0.03, 1.0) * np.where(is_wk == 1, 1.25, 1.0)
            occupancy = occupancy * np.where(is_vac == 1, 0.45, 1.0) * np.where(is_ex == 1, 0.65, 1.0)
            occupancy = np.where((is_fest == 1) & (h >= 16) & (h <= 22), np.minimum(1.0, occupancy * 1.25), occupancy)
        elif btype == "Administrative":
            base_occ = np.where((h >= 9) & (h <= 17), 0.72 + 0.15 * np.sin(np.pi * (h - 9) / 8), 0.04)
            occupancy = base_occ * np.where(is_wk == 1, 0.18, 1.0) * np.where(is_vac == 1, 0.55, 1.0)
            occupancy = np.where((is_fest == 1) & (h >= 10) & (h <= 21), 0.85, occupancy)

        occupancy = np.where(is_hol == 1, occupancy * (0.85 if btype in ("Research", "Residential") else 0.25), occupancy)
        occupancy = np.clip(occupancy + rng.normal(0, 0.04, size=len(b_df)), 0.01, 1.0)
        b_df["occupancy_rate"] = np.round(occupancy, 3)

        # Energy Component Modeling (Physics-based empirical formulas)
        cooling_deg = np.maximum(0, b_df["temperature_c"].values - 22.0)
        heating_deg = np.maximum(0, 16.0 - b_df["temperature_c"].values)
        thermal_load = cooling_deg * 1.2 + heating_deg * 0.8

        hvac_base = profile["base_load_kw"] * profile["hvac_sensitivity"]
        hvac_kwh = (
            hvac_base
            + thermal_load * (profile["area_sqm"] / 1000.0) * 0.45 * (0.3 + 0.7 * b_df["occupancy_rate"].values)
            + (b_df["solar_radiation_wm2"].values / 1000.0) * 4.0
        )

        daylight_available = b_df["solar_radiation_wm2"].values > 100
        lighting_multiplier = np.where(daylight_available, 0.4, 1.0)
        lighting_kwh = (
            profile["base_load_kw"] * 0.25
            + b_df["occupancy_rate"].values * (profile["area_sqm"] / 1000.0) * 1.8 * lighting_multiplier
        )

        equipment_scale = 3.4 if btype == "Research" else 2.2
        equipment_kwh = (
            profile["base_load_kw"] * (0.55 if btype == "Research" else 0.30)
            + b_df["occupancy_rate"].values * (profile["area_sqm"] / 1000.0) * equipment_scale
            + rng.normal(0, 1.0, size=len(b_df))
        )

        total_power = hvac_kwh + lighting_kwh + equipment_kwh + rng.normal(0, 1.5, size=len(b_df))
        total_power = np.clip(total_power, profile["base_load_kw"] * 0.5, None)

        b_df["hvac_power_kwh"] = np.round(np.maximum(1.0, hvac_kwh), 2)
        b_df["lighting_power_kwh"] = np.round(np.maximum(0.5, lighting_kwh), 2)
        b_df["equipment_power_kwh"] = np.round(np.maximum(0.5, equipment_kwh), 2)
        b_df["total_power_kwh"] = np.round(total_power, 2)

        b_df["is_anomaly"] = 0
        b_df["anomaly_type"] = "Normal"
        b_df["anomaly_severity"] = "None"
        b_df["expected_normal_kwh"] = b_df["total_power_kwh"]

        # Anomaly Injection Logic
        num_anomalies = int(len(b_df) * anomaly_rate)
        candidate_indices = rng.choice(len(b_df), size=num_anomalies, replace=False)

        for idx in candidate_indices:
            dice = rng.uniform()

            if dice < 0.35:
                surge_amount = float(profile["base_load_kw"] * rng.uniform(2.5, 4.2))
                b_df.iat[idx, b_df.columns.get_loc("is_anomaly")] = 1
                b_df.iat[idx, b_df.columns.get_loc("anomaly_type")] = "Off-Hours HVAC Leakage"
                b_df.iat[idx, b_df.columns.get_loc("anomaly_severity")] = "High"
                b_df.iat[idx, b_df.columns.get_loc("hvac_power_kwh")] += round(surge_amount * 0.7, 2)
                b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] += round(surge_amount, 2)

            elif dice < 0.65:
                surge_amount = float(b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] * rng.uniform(0.6, 1.3))
                b_df.iat[idx, b_df.columns.get_loc("is_anomaly")] = 1
                b_df.iat[idx, b_df.columns.get_loc("anomaly_type")] = "Heavy Equipment Overload"
                b_df.iat[idx, b_df.columns.get_loc("anomaly_severity")] = "Critical"
                b_df.iat[idx, b_df.columns.get_loc("equipment_power_kwh")] += round(surge_amount, 2)
                b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] += round(surge_amount, 2)

            elif dice < 0.85:
                drop_factor = rng.uniform(0.25, 0.45)
                b_df.iat[idx, b_df.columns.get_loc("is_anomaly")] = 1
                b_df.iat[idx, b_df.columns.get_loc("anomaly_type")] = "Power Phase Loss / Sensor Fault"
                b_df.iat[idx, b_df.columns.get_loc("anomaly_severity")] = "Medium"
                b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] = round(
                    b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] * drop_factor, 2
                )

            else:
                surge_amount = float(profile["base_load_kw"] * rng.uniform(0.8, 1.5))
                b_df.iat[idx, b_df.columns.get_loc("is_anomaly")] = 1
                b_df.iat[idx, b_df.columns.get_loc("anomaly_type")] = "Lighting Relay Jam / Basal Creep"
                b_df.iat[idx, b_df.columns.get_loc("anomaly_severity")] = "Low"
                b_df.iat[idx, b_df.columns.get_loc("lighting_power_kwh")] += round(surge_amount, 2)
                b_df.iat[idx, b_df.columns.get_loc("total_power_kwh")] += round(surge_amount, 2)

        all_building_records.append(b_df)

    full_df = pd.concat(all_building_records, ignore_index=True)
    full_df.sort_values(by=["timestamp", "building_id"], inplace=True)
    full_df.reset_index(drop=True, inplace=True)
    full_df = enrich_energy_telemetry(full_df, BUILDING_PROFILES)
    return full_df


if __name__ == "__main__":
    df = generate_campus_dataset()
    print(f"Generated {len(df)} records across {df['building_id'].nunique()} buildings.")
    print(df.head())
    print("\nAnomaly distribution:")
    print(df["anomaly_type"].value_counts())
