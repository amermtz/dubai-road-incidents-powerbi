"""Stage 2: clean and translate.

Rules, applied in order, each logged to results/02_cleaning_log.csv:
  1. drop exact duplicate rows (same id, category, coordinates and time)
  2. drop rows with an unparseable time or coordinates
  3. drop placeholder coordinates (one exact point shared by >= 10 incidents)
  4. fix swapped latitude/longitude (kept, counted)
  5. drop points outside the Emirate of Dubai boundary (OSM polygon)
  6. drop repeated incident ids that survive rule 1 (keep the last load)
Then attach English categories from data/category_map.csv and localise the
time to Asia/Dubai (the feed already reports local time, see checks.py).
"""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from checks import in_box
from common import (ARCHIVE, BOUNDARY, CATEGORY_MAP, CLEAN, LOCAL_TZ,
                    PROCESSED, RESULTS)

SRC_COLS = ["acci_id", "acci_name", "acci_y", "acci_x", "acci_time"]
PLACEHOLDER_MIN_REPEATS = 10  # real points repeat at most 4 times in 7,000 rows


def clean(raw: pd.DataFrame, boundary: gpd.GeoDataFrame, cats: pd.DataFrame
          ) -> tuple[pd.DataFrame, pd.DataFrame]:
    log = []
    n0 = len(raw)

    def step(rule: str, before: int, after: int, action: str = "dropped") -> None:
        log.append({"step": len(log) + 1, "rule": rule, "action": action,
                    "rows_before": before, "rows_affected": before - after if action == "dropped" else after,
                    "rows_after": after if action == "dropped" else before})

    df = raw.drop_duplicates(subset=SRC_COLS).copy()
    step("exact duplicate rows", n0, len(df))

    df["lat"] = pd.to_numeric(df.acci_y, errors="coerce")
    df["lon"] = pd.to_numeric(df.acci_x, errors="coerce")
    df["incident_time"] = pd.to_datetime(df.acci_time, errors="coerce")
    n = len(df)
    df = df.dropna(subset=["lat", "lon", "incident_time"])
    step("unparseable time or coordinates", n, len(df))

    # One exact coordinate pair is shared by dozens of unrelated incidents
    # (54.94729546, 25.07575813 in the first snapshot: 50 incidents of mixed
    # categories, lat/lon also swapped). It is a placeholder, not a place.
    # No genuine location repeats more than a handful of times.
    pair_n = df.groupby(["lat", "lon"]).acci_id.transform("size")
    n = len(df)
    df = df[pair_n < PLACEHOLDER_MIN_REPEATS]
    step(f"placeholder coordinate (same exact point >= {PLACEHOLDER_MIN_REPEATS} incidents)", n, len(df))

    swapped = in_box(df.lon, df.lat) & ~in_box(df.lat, df.lon)
    df.loc[swapped, ["lat", "lon"]] = df.loc[swapped, ["lon", "lat"]].to_numpy()
    df["coords_swapped"] = swapped
    step("latitude/longitude swapped -> swapped back", len(df), int(swapped.sum()), action="fixed")

    pts = gpd.GeoSeries(gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326", index=df.index)
    inside = pts.within(boundary.to_crs("EPSG:4326").union_all())
    n = len(df)
    df = df[inside.to_numpy()]
    step("outside Emirate of Dubai boundary (OSM)", n, len(df))

    n = len(df)
    df = (df.sort_values(["acci_id", "load_timestamp"])
            .drop_duplicates(subset="acci_id", keep="last"))
    step("repeated incident id (kept last load)", n, len(df))

    df = df.merge(cats[["category_ar", "category_en", "incident_type", "severity",
                        "type_group", "is_crash"]],
                  left_on="acci_name", right_on="category_ar", how="left")
    unmapped = df.category_en.isna()
    df.loc[unmapped, ["category_en", "incident_type", "severity", "type_group"]] = (
        "Unmapped", "Unmapped", "Unspecified", "Unmapped")
    df.loc[unmapped, "is_crash"] = False
    df["is_crash"] = df.is_crash.astype(bool)

    df["incident_time"] = df.incident_time.dt.tz_localize(LOCAL_TZ)
    df["incident_id"] = df.acci_id.astype("int64")
    out = df[["incident_id", "incident_time", "lat", "lon", "coords_swapped", "acci_name",
              "category_en", "incident_type", "severity", "type_group", "is_crash"]]
    out = out.rename(columns={"acci_name": "category_ar"}).sort_values("incident_time")
    log_df = pd.DataFrame(log)
    log_df["share_of_raw_pct"] = (log_df.rows_affected / n0 * 100).round(2)
    return out.reset_index(drop=True), log_df


def run() -> dict:
    raw = pd.read_csv(ARCHIVE, dtype=str, encoding="utf-8")
    boundary = gpd.read_file(BOUNDARY)
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    df, log = clean(raw, boundary, cats)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_parquet(CLEAN, index=False)
    log.to_csv(RESULTS / "02_cleaning_log.csv", index=False)
    summary = {"raw_rows": len(raw), "clean_rows": len(df),
               "kept_pct": round(len(df) / len(raw) * 100, 2),
               "unmapped_rows": int((df.category_en == "Unmapped").sum())}
    print(log.to_string(index=False))
    print(summary)
    return summary


if __name__ == "__main__":
    run()
