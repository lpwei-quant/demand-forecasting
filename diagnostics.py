"""Post-hoc checks on saved forecasts. No model fitting, selection or third-party packages."""
import csv
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import fmean

RESULTS = Path(__file__).resolve().parent / "results"
START, END = date(2012, 10, 1), date(2013, 1, 1)  # END is exclusive


def load_forecasts():
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    rows = {}
    with (RESULTS / "test_predictions.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            t = datetime.fromisoformat(row["timestamp"])
            origin = datetime.fromisoformat(row["forecast_origin"])
            if t in rows or t.minute or t.second or t.microsecond or not START <= t.date() < END:
                raise ValueError(f"Duplicate, non-hourly or out-of-range timestamp: {t}")
            if origin != t.replace(hour=0):
                raise ValueError(f"Expected midnight forecast origin for {t}")
            y, model, baseline = (float(row[k]) for k in ("actual", "prediction", "baseline"))
            if any(not math.isfinite(x) or x < 0 for x in (y, model, baseline)):
                raise ValueError(f"Invalid count at {t}")
            rows[t] = (model - y, baseline - y)
    for i, key in enumerate(("test", "baseline")):
        expected = summary[key]
        if (len(rows) != expected["n"]
                or not math.isclose(fmean(abs(e[i]) for e in rows.values()), expected["mae"])):
            raise ValueError(f"{key} count or MAE differs from summary.json")
    return rows


def time_band(hour):
    if hour in (7, 8, 9):
        return "AM"
    if hour in (17, 18, 19):
        return "PM"
    return "other"


def decompose(errors):
    """All hours enter both denominators, including zero residuals."""
    under = fmean(max(-x, 0) for x in errors)
    over = fmean(max(x, 0) for x in errors)
    return under, over, under + over


def leave_window_out(rows, start=START, end=END, days=7):
    """Remove each consecutive calendar window, keeping each remaining hour equally weighted."""
    span = (end - start).days
    if not 0 < days < span:
        raise ValueError("Window must leave at least one calendar day")
    totals = [0.0] * span
    counts = [0] * span
    for t, (model_error, ref_error) in rows.items():
        i = (t.date() - start).days
        if not 0 <= i < span:
            raise ValueError("Forecast outside evaluation period")
        totals[i] += abs(model_error) - abs(ref_error)
        counts[i] += 1
    total = math.fsum(totals)
    gaps = {}
    for i in range(span - days + 1):
        remaining = len(rows) - sum(counts[i:i+days])
        if not remaining:
            raise ValueError("No forecasts outside this window")
        gaps[start + timedelta(days=i)] = (total - math.fsum(totals[i:i+days])) / remaining
    return gaps


def main():
    rows = load_forecasts()
    bands = defaultdict(list)
    for t, errors in rows.items():
        bands[time_band(t.hour)].append(errors)
    print("Band        N        Under        Over         MAE   (model / baseline)")
    for name in ("AM", "PM", "other"):
        band = bands[name]
        model, baseline = zip(*band)
        metrics = zip(decompose(model), decompose(baseline))
        print(f"{name:6} {len(band):6}", *(f"{a:7.2f}/{b:.2f}" for a, b in metrics))
    gaps = leave_window_out(rows)
    print(f"Drop one calendar week, {len(gaps)} overlapping windows. Remaining MAE difference:")
    for label, fn in (("min", min), ("max", max)):
        first = fn(gaps, key=gaps.get)
        print(f"{label} {gaps[first]:.4f} after dropping {first} to {first + timedelta(days=6)}")


if __name__ == "__main__":
    main()
