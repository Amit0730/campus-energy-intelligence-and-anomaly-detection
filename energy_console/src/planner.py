"""Day-ahead planning and chronological evaluation for the campus demo."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .day_ahead import ID, OUTPUT, TARGET, TIME, forecast, future_features, load_predictor
from .incidents import group_incidents

ROOT = Path(__file__).resolve().parents[2]
OUTCOMES = ("Confirmed waste", "Scheduled activity", "Meter issue", "Other expected use")
FEATURES = ["hours", "difference", "occupancy", "peak_deviation"]


def scorecard(evaluation, raw, winner):
    rows = []
    for building, group in evaluation.groupby(ID):
        actual = group.set_index(TIME).sort_index()
        history = raw.loc[raw[ID].eq(building)].set_index(TIME)[TARGET]
        predictions = {winner: actual.expected}
        for name, days in [("Yesterday", 1), ("Last week", 7)]:
            lag = actual.index - pd.Timedelta(days=days)
            predictions[name] = history.reindex(lag).to_numpy()
        comparison = pd.DataFrame(predictions, index=actual.index).assign(actual=actual[TARGET]).dropna()
        for name in predictions:
            days = comparison.groupby(comparison.index.normalize())
            hits = []
            for _, day in days:
                if len(day) == 24:
                    hours = abs(day[name].idxmax() - day.actual.idxmax()).total_seconds() / 3600
                    hits.append(hours <= 1)
            rows.append({"Building": building, "Predictor": name,
                         "MAE (kWh)": (comparison[name] - comparison.actual).abs().mean(),
                         "Peak within 1 h (%)": 100 * np.mean(hits) if hits else np.nan,
                         "Complete days": len(hits)})
    return pd.DataFrame(rows)


def load_demo():
    spec = json.loads((OUTPUT / "experiment.json").read_text())
    raw = pd.read_csv(ROOT / "data/raw_campus_energy_data.csv", parse_dates=[TIME])
    evaluation = pd.read_csv(OUTPUT / "evaluation.csv.gz", parse_dates=[TIME])
    spec["planning_limits"] = raw.groupby(ID)[TARGET].quantile(0.95).round(1).clip(lower=0.1).to_dict()
    model = load_predictor(OUTPUT, spec)
    frames = []
    for building, history in raw.groupby(ID):
        features = future_features(history)
        expected = forecast(model, spec["winner"], features)
        width = spec["widths"][building]
        frames.append(pd.DataFrame({ID: building, "Expected": expected,
                      "Lower": np.maximum(0, expected-width), "Upper": expected+width}, index=features.index))
    return (pd.concat(frames), scorecard(evaluation, raw, spec["winner"]),
            spec, group_incidents(evaluation, spec), evaluation[TIME].agg(["min", "max"]))


def shift_load(demand, start, destination, duration, kw):
    if not (1 <= duration <= 24 and 0 <= start <= 24-duration and 0 <= destination <= 24-duration):
        raise ValueError("Both operating windows must fit inside the forecast day.")
    source = demand.iloc[start:start+duration]
    if kw < 0 or not np.isfinite(kw) or source.min() < kw:
        raise ValueError("The movable load exceeds the building forecast in its original window.")
    shifted = demand.copy()
    shifted.iloc[start:start+duration] -= kw
    shifted.iloc[destination:destination+duration] += kw
    return shifted


def review_ranking(events, labels):
    reviewed = events[events.event_id.isin(labels)].sort_values("start").copy()
    reviewed["useful"] = reviewed.event_id.map(labels).isin(["Confirmed waste", "Meter issue"])
    pending = events[~events.event_id.isin(labels)].copy()
    cuts = reviewed.start.drop_duplicates()
    if len(cuts) < 2:
        return pending, None
    boundary = cuts.iloc[int(0.75 * len(cuts))]
    train = reviewed[reviewed.end < boundary]
    test = reviewed[reviewed.start >= boundary]
    if len(test) < 10 or train.useful.value_counts().reindex([False, True], fill_value=0).min() < 10:
        return pending, None
    model = make_pipeline(StandardScaler(), LogisticRegression(random_state=42))
    model.fit(train[FEATURES], train.useful)
    test = test.assign(score=model.predict_proba(test[FEATURES])[:, 1])
    k = min(10, max(1, len(test)//2))
    learned = test.nlargest(k, "score").useful.mean()
    baseline = test.nlargest(k, "priority").useful.mean()
    if learned > baseline and not pending.empty:
        model.fit(reviewed[FEATURES], reviewed.useful)
        pending["Review score"] = model.predict_proba(pending[FEATURES])[:, 1]
        pending = pending.sort_values("Review score", ascending=False)
    return pending, (k, learned, baseline)

def compare_schedules(original, campus, source, duration, kw, window, limit, rates):
    """Always include the current schedule as a baseline, even outside the move window."""
    first, end = window
    starts = sorted({source, *range(first, end - duration + 1)})
    rows = []
    for start in starts:
        building = shift_load(original, source, start, duration, kw)
        total = campus + (building - original)
        rows.append({"Start hour": start, "Building peak (kW)": building.max(),
                     "Campus peak (kW)": total.max(), "Hours at or above limit": int(building.ge(limit).sum()),
                     "Campus energy charge (INR)": float(total @ rates)})
    table = pd.DataFrame(rows).set_index("Start hour")
    peaks = table["Campus peak (kW)"]
    best = peaks.idxmin()
    if peaks[source] - peaks[best] < 0.01:
        best = source
    return table, best
