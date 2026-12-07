"""Export only the public presentation responses from a running local API."""
import json
from pathlib import Path
from urllib.parse import urlencode

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
def get(path, body=None):
    url = "/api/v1/" + path
    response = client.get(url) if body is None else client.post(url, json=body)
    response.raise_for_status()
    return response.json()

buildings = get("buildings")
data = {"buildings": buildings, "overview": {}, "daily": {}, "forecast": {}}
for source in ("synthetic", "bdg2"):
    overview = get(f"analytics/overview?dataset={source}&days=60")
    overview = {k: overview[k] for k in ("data_origin_label", "buildings", "daily_series")}
    data["overview"][source] = overview
    data["daily"][source] = {
        b["building_id"]: get("analytics/daily?" + urlencode(dict(dataset=source, days=60, building_id=b["building_id"])))
        for b in overview["buildings"]
    }
for b in buildings:
    bid = b["building_id"]
    data["forecast"][bid] = get("ml/forecast", dict(building_id=bid, horizon_hours=24))
bench = get("ml/benchmarks")
data["benchmarks"] = {k: bench[k] for k in ("forecast_winner", "per_building_forecast", "split_dates")}
data["incidents"] = {"incidents": [
    {k: i[k] for k in ("incident_id", "building_id", "title", "state", "severity", "detected_at", "source_dataset", "recommended_action")}
    | {"supporting_evidence": {k: v for k, v in i["supporting_evidence"].items() if k in ("actual_kwh", "forecast_kwh")}}
    for i in get("incidents?limit=300&source_dataset=synthetic_historical")["incidents"]
]}
Path("frontend/lib/demand-data/public-demo.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
