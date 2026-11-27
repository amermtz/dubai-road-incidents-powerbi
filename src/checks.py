"""Stage 1 data checks on the raw archive (before any cleaning).

Writes results/01_data_checks.json: rows, date range, nulls, duplicates,
swapped and out-of-bounds coordinates, categories, publication lag.
"""
from __future__ import annotations

import pandas as pd

from common import ARCHIVE, CATEGORY_MAP, LAT_RANGE, LON_RANGE, RESULTS, write_json


def in_box(lat: pd.Series, lon: pd.Series) -> pd.Series:
    return lat.between(*LAT_RANGE) & lon.between(*LON_RANGE)


def run() -> dict:
    raw = pd.read_csv(ARCHIVE, dtype=str, encoding="utf-8")
    src_cols = ["acci_id", "acci_name", "acci_y", "acci_x", "acci_time"]
    lat = pd.to_numeric(raw.acci_y, errors="coerce")
    lon = pd.to_numeric(raw.acci_x, errors="coerce")
    t = pd.to_datetime(raw.acci_time, errors="coerce")
    loaded = pd.to_datetime(raw.load_timestamp, errors="coerce")
    swapped = in_box(lon, lat) & ~in_box(lat, lon)
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    unmapped = sorted(set(raw.acci_name) - set(cats.category_ar))
    lag_h = (loaded - t).dt.total_seconds() / 3600
    out = {
        "rows": len(raw),
        "first_incident": str(t.min()),
        "last_incident": str(t.max()),
        "days_covered": int(t.dt.normalize().nunique()),
        "nulls": {c: int(raw[c].isna().sum()) for c in raw.columns},
        "unparseable_time": int(t.isna().sum()),
        "unparseable_coords": int((lat.isna() | lon.isna()).sum()),
        "exact_duplicate_rows": int(raw.duplicated(subset=src_cols).sum()),
        "duplicate_ids": int(raw.acci_id.duplicated().sum()),
        "swapped_lat_lon": int(swapped.sum()),
        "most_repeated_coordinate": {
            "lat_lon_raw": list(raw.groupby(["acci_y", "acci_x"]).size().idxmax()),
            "incidents": int(raw.groupby(["acci_y", "acci_x"]).size().max()),
            "next_most_repeated": int(raw.groupby(["acci_y", "acci_x"]).size().nlargest(2).iloc[-1]),
        },
        "outside_box_after_swap": int((~in_box(lat.where(~swapped, lon), lon.where(~swapped, lat))).sum()),
        "categories": int(raw.acci_name.nunique()),
        "unmapped_categories": unmapped,
        "publication_lag_hours": {
            "min": round(float(lag_h.min()), 1),
            "median": round(float(lag_h.median()), 1),
            "max": round(float(lag_h.max()), 1),
        },
        "timezone_note": (
            "acci_time is Dubai local time (UTC+4): the hourly profile bottoms out at 03:00-05:00 "
            "and rises from 07:00, and load_timestamp is only consistent with local time."
        ),
    }
    write_json(RESULTS / "01_data_checks.json", out)
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(run(), indent=2, ensure_ascii=False))
