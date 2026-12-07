from io import BytesIO
import json
import numpy as np
import pandas as pd
from .day_ahead import TIME, boost, errors

def records(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso"))

def inspect_meter(body):
    """Return valid complete UTC days, or actionable diagnostics without imputing readings."""
    df = pd.read_csv(BytesIO(body), usecols=lambda c: c in (TIME, "kwh"))
    if set(df) != {TIME, "kwh"} or df.empty:
        raise ValueError("Provide a nonempty CSV with timestamp and kwh columns.")
    if len(df) > 24 * 1100:
        raise ValueError("The upload exceeds 1,100 days of hourly readings.")
    times = pd.to_datetime(df[TIME], format="mixed", errors="coerce", utc=True).dt.tz_localize(None)
    values = pd.to_numeric(df.kwh, errors="coerce")
    valid = times.notna() & times.eq(times.dt.floor("h")) & np.isfinite(values) & values.ge(0)
    issues = []
    if not valid.all():
        i = valid[~valid].index[0]
        issues.append(f"First invalid data row {i+1}: timestamp={df.at[i,TIME]!r}, kwh={df.at[i,'kwh']!r}. Use whole hours and finite nonnegative energy.")
    aligned = times[times.notna() & times.eq(times.dt.floor("h"))].sort_values()
    duplicates = aligned[aligned.duplicated()]
    if len(duplicates):
        issues.append(f"First duplicate UTC hour: {duplicates.iloc[0]}.")
    unique = aligned.drop_duplicates()
    gaps = unique.diff() / pd.Timedelta(hours=1)
    missing = int((gaps.dropna()-1).sum())
    if missing:
        ranges = []
        previous = unique.shift()
        for i in gaps[gaps.gt(1)].index[:5]:
            start = previous.loc[i] + pd.Timedelta(hours=1)
            end = unique.loc[i] - pd.Timedelta(hours=1)
            ranges.append(str(start) if start == end else f"{start} through {end}")
        issues.append(f"{missing} missing UTC hours. First missing ranges: " + ", ".join(ranges))
    counts = times[valid & ~times.duplicated(keep=False)].groupby(times.dt.normalize()).size()
    complete = counts[counts.eq(24)].sort_index()
    last = str(complete.index[-1].date()) if len(complete) else "none"
    summary = f"{len(complete)} complete UTC days. Last complete day: {last}. Offset-free timestamps use UTC."
    if len(complete) < 35:
        issues.append("Training requires at least 35 complete consecutive UTC days.")
    if issues:
        raise ValueError(summary + " " + " ".join(issues))
    series = pd.Series(values.to_numpy(), index=times).sort_index()
    return series.loc[complete.index[0]:complete.index[-1]+pd.Timedelta(hours=23)], summary, len(df)


def analyze_meter(body):
    y, _, rows = inspect_meter(body)
    future = pd.date_range(y.index[-1]+pd.Timedelta(hours=1), periods=24, freq="h")
    y = y.reindex(y.index.append(future))
    x = pd.DataFrame({"hour":y.index.hour, "weekday":y.index.dayofweek, "yesterday":y.shift(24), "last_week":y.shift(168)}, index=y.index)
    x = x.iloc[168:]
    y = y.loc[x.index]
    count = (len(y)-24)//24
    cutoff = int(count*.75)*24
    train, test, next_day = x.iloc[:cutoff], x.iloc[cutoff:-24], x.iloc[-24:]
    fitted = boost().fit(train, y.loc[train.index])
    prediction = np.maximum(0, fitted.predict(test))
    fitted.fit(x.iloc[:-24], y.iloc[:-24])
    return dict(rows=rows, test_hours=len(test), test_start=str(test.index.min().date()), test_end=str(test.index.max().date()),
        scores={"XGBoost":errors(y.loc[test.index], prediction), "Same hour yesterday":errors(y.loc[test.index], test.yesterday), "Same hour last week":errors(y.loc[test.index], test.last_week)},
        forecast=records(pd.DataFrame({TIME:future, "expected":np.maximum(0, fitted.predict(next_day))})))

