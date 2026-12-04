"""Rebuild the offline UI evidence with: python -m scripts.build_demo_evidence."""
from datetime import datetime, timezone
import json
import math

import joblib
import numpy as np
import pandas as pd

from backend.config import LEGACY_WEBAPP_DIR, ROOT_DIR, get_settings
from ml_engine.forecasting.forecaster import DAY_AHEAD_FEATURES, build_causal_day_ahead_features
from telemetry.virtual_meters import VirtualCampusMeters


def reference(frame, calibration_start):
    """Month, day type and UTC hour predict the median. Later errors calibrate each band."""
    frame = frame.copy()
    ts = frame.timestamp.dt
    frame["month"] = ts.month
    frame["slot"] = (ts.day_of_week >= 5).astype(int) * 24 + ts.hour
    train = frame[frame.timestamp < calibration_start]
    cal = frame[frame.timestamp >= calibration_start].copy()
    keys = ["building_id", "month", "slot"]
    centers = train.groupby(keys).total_power_kwh.median().rename("expected")
    cal = cal.join(centers, on=keys, validate="many_to_one")
    if cal.expected.isna().any():
        raise ValueError("Missing reference for calibration row")
    cal["error"] = (cal.total_power_kwh - cal.expected).abs()

    def radius(errors):
        ordered = np.sort(errors)
        rank = min(len(ordered), math.ceil(.8 * (len(ordered) + 1)))
        return ordered[rank - 1]

    widths = cal.groupby(["building_id", "slot"]).error.agg(radius)
    result = {}
    for building, rows in centers.groupby(level=0):
        values = rows.droplevel(0).reindex(pd.MultiIndex.from_product([range(1, 13), range(48)]))
        band = widths.loc[building].reindex(range(48))
        if values.isna().any() or band.isna().any():
            raise ValueError(f"Incomplete reference for {building}")
        result[building] = dict(center=values.round(3).tolist(), radius=band.round(3).tolist())
    return result


def virtual_history():
    # Isolated simulator instance. Training and calibration each span a full seasonal cycle.
    meters = VirtualCampusMeters(seed=714)
    meters._sim_clock = datetime(2021, 12, 31, 23, tzinfo=timezone.utc)
    rows = []
    for _ in range(365 * 2 * 24):
        for packet in meters.next_batch():
            rows.append((packet["building_id"], packet["timestamp"], packet["active_power_kw"]))
    frame = pd.DataFrame(rows, columns=["building_id", "timestamp", "total_power_kwh"])
    frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True).dt.tz_localize(None)
    return frame


def main():
    out = ROOT_DIR / "frontend/lib/demand-data"
    out.mkdir(exist_ok=True)
    bundle = joblib.load(get_settings().model_registry_dir / "nexus_v2/nexus_day_ahead_bundle.joblib")
    raw = pd.read_csv(LEGACY_WEBAPP_DIR / "data/raw_campus_energy_data.csv", parse_dates=["timestamp"])
    splits = bundle["split_dates"]
    test_start, test_end = map(pd.Timestamp, splits["test"])
    references = {
        "simulated_iot": reference(virtual_history(), pd.Timestamp("2023-01-01")),
        "replay_historical": reference(raw[raw.timestamp < test_start], pd.Timestamp(splits["cal"][0])),
    }
    start = test_end - pd.Timedelta(hours=167)
    assert start >= test_start
    features = build_causal_day_ahead_features(raw)
    week = features[features.timestamp.between(start, test_end)].copy()
    week["predicted"] = np.maximum(0, bundle["winner_model"].predict(week[DAY_AHEAD_FEATURES]))
    buildings = {}
    for building, group in week.groupby("building_id"):
        group = group.sort_values("timestamp")
        if not pd.DatetimeIndex(group.timestamp).equals(pd.date_range(start, periods=168, freq="h")):
            raise ValueError(f"Incomplete held-out week for {building}")
        values = group[["total_power_kwh", "predicted", "last_week"]]
        if not np.isfinite(values).all().all():
            raise ValueError(f"Missing comparison for {building}")
        buildings[building] = values.round(4).values.tolist()
    result = {
        "references": {"replayStart":test_start.isoformat(), "profiles":references},
        "week": {"start":start.isoformat()+"Z", "model":bundle["winner_model_name"], "buildings":buildings},
    }
    for name, data in result.items():
        (out / f"{name}.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf8")
    print(f"{len(buildings)} buildings, {len(week)} matched test hours, {start} to {test_end}")


if __name__ == "__main__":
    main()
