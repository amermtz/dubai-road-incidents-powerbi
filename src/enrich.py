"""Stage 3: enrich clean incidents.

Adds
  * H3 cell (resolution 8, about 0.74 km2 per hexagon) and its centre
  * nearest OSM road (any drive road) and nearest *major* road within 150 m,
    with road name, type and the length of the named road
  * calendar flags: hour, weekday, weekend (Sat/Sun), month, public holiday,
    school day, school-run hours, Ramadan, Maghrib time, minutes to Maghrib
    and minutes to iftar (Ramadan days only)

Road matching statistics go to results/03_road_match.json.
"""
from __future__ import annotations

from datetime import time

import geopandas as gpd
import h3
import numpy as np
import pandas as pd

from common import (CAL, CLEAN, EDGES, ENRICHED, H3_RES, RESULTS, ROADS,
                    write_json)

UTM = "EPSG:32640"  # UTM zone 40N, metres
MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary",
         "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
ANY_ROAD_MAX_M = 100
MAJOR_ROAD_MAX_M = 150
SCHOOL_RUN_HOURS = {6, 7, 8, 13, 14, 15}  # 06:00-08:59 and 13:00-15:59
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ---------------------------------------------------------------- roads
def build_roads(edges: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One row per physical road segment (two-way roads appear twice in the
    drive graph, once per direction; keep one)."""
    e = edges.copy()
    e["a"] = np.minimum(e.u, e.v)
    e["b"] = np.maximum(e.u, e.v)
    e = e.drop_duplicates(subset=["a", "b", "key"])
    e = e.to_crs(UTM)
    e["highway"] = e.highway.fillna("unclassified").astype(str)
    e["name"] = e.name.astype("string").str.strip()
    if "name_en" not in e.columns:
        e["name_en"] = pd.NA
    e["name_en"] = e.name_en.astype("string").str.strip()
    if "oneway" not in e.columns:
        e["oneway"] = False
    e["is_major"] = e.highway.isin(MAJOR)
    e["segment_id"] = np.arange(len(e))
    e["segment_km"] = e.geometry.length / 1000
    # Divided roads are mapped as two one-way carriageways, so summing every
    # segment counts the road twice. Road length = two-way segments + half of
    # one-way main segments. Link roads (ramps) are single, so they count fully.
    is_link = e.highway.str.endswith("_link")
    e["road_km_weight"] = np.where(e.oneway.astype(bool) & ~is_link, 0.5, 1.0)
    return e[["segment_id", "osmid", "name", "name_en", "highway", "oneway", "is_major",
              "segment_km", "road_km_weight", "geometry"]]


def road_lengths(roads: gpd.GeoDataFrame) -> pd.DataFrame:
    named = roads.dropna(subset=["name"])
    named = named[named.name != ""].copy()
    named["centre_km"] = named.segment_km * named.road_km_weight
    agg = named.groupby("name").agg(
        road_km=("centre_km", "sum"),
        carriageway_km=("segment_km", "sum"),
        name_en=("name_en", lambda s: s.dropna().value_counts().index[0] if s.notna().any() else pd.NA),
        main_type=("highway", lambda s: s.value_counts().index[0]),
        major_share=("is_major", "mean"),
    ).reset_index()
    agg["road_km"] = agg.road_km.round(3)
    agg["carriageway_km"] = agg.carriageway_km.round(3)
    agg["name_display"] = agg.name_en.fillna(agg.name)
    return agg


def match_roads(df: pd.DataFrame, roads: gpd.GeoDataFrame) -> tuple[pd.DataFrame, dict]:
    pts = gpd.GeoDataFrame(df[["incident_id"]].copy(),
                           geometry=gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326").to_crs(UTM)
    cols = ["segment_id", "name", "highway", "geometry"]

    def nearest(cands: gpd.GeoDataFrame, max_m: int, prefix: str) -> pd.DataFrame:
        j = gpd.sjoin_nearest(pts, cands[cols], how="left", max_distance=max_m, distance_col="dist")
        j = j.sort_values("dist").drop_duplicates("incident_id")  # ties: keep one
        j = j.set_index("incident_id").reindex(df.incident_id)
        return pd.DataFrame({
            f"{prefix}_segment_id": j.segment_id.astype("Int64").to_numpy(),
            f"{prefix}_name": j["name"].to_numpy(),
            f"{prefix}_type": j.highway.to_numpy(),
            f"{prefix}_dist_m": j.dist.round(1).to_numpy(),
        }, index=df.index)

    anyr = nearest(roads, ANY_ROAD_MAX_M, "road")
    named_major = roads[roads.is_major & roads.name.notna() & (roads.name != "")]
    major = nearest(named_major, MAJOR_ROAD_MAX_M, "major_road")
    any_major = nearest(roads[roads.is_major], MAJOR_ROAD_MAX_M, "any_major")
    out = pd.concat([df, anyr, major], axis=1)

    n = len(out)
    t = out.road_type.fillna("unmatched")
    stats = {
        "incidents": n,
        "any_road_max_m": ANY_ROAD_MAX_M,
        "major_road_max_m": MAJOR_ROAD_MAX_M,
        "matched_any_road_pct": round(out.road_segment_id.notna().mean() * 100, 2),
        "matched_named_any_road_pct": round(out.road_name.notna().mean() * 100, 2),
        "matched_any_major_road_pct": round(any_major.any_major_segment_id.notna().mean() * 100, 2),
        "nearest_major_road_unnamed_pct": round(
            (any_major.any_major_segment_id.notna() & any_major.any_major_name.isna()).mean() * 100, 2),
        "matched_named_major_road_pct": round(out.major_road_name.notna().mean() * 100, 2),
        "median_dist_any_m": round(float(out.road_dist_m.median()), 1),
        "nearest_road_type_pct": (t.value_counts(normalize=True) * 100).round(2).to_dict(),
        "nearest_is_minor_pct": round(float((~t.isin(MAJOR | {"unmatched"})).mean() * 100), 2),
        "decision": (
            "Road rankings use the nearest NAMED major road (motorway..tertiary and links) within "
            f"{MAJOR_ROAD_MAX_M} m. Matching to any road sends many points to residential/service "
            "roads beside the main carriageway, and many OSM motorway links and segments carry no "
            "name, so they cannot be ranked by road. Unmatched incidents stay in all non-road analyses."
        ),
    }
    return out, stats


# ---------------------------------------------------------------- calendar
def _date_set(df: pd.DataFrame, start: str = "start", end: str = "end") -> set:
    days = set()
    for s, e in zip(df[start], df[end]):
        days.update(pd.date_range(s, e, freq="D").date)
    return days


def calendar_table(dates: pd.Series) -> pd.DataFrame:
    hol = pd.read_csv(CAL / "public_holidays.csv")
    ram = pd.read_csv(CAL / "ramadan.csv")
    terms = pd.read_csv(CAL / "school_terms.csv")
    breaks = pd.read_csv(CAL / "school_breaks_in_term.csv")
    magh = pd.read_csv(CAL / "maghrib_times.csv")

    hol_days = dict(zip(pd.to_datetime(hol.date).dt.date, hol.name))
    ram_days = _date_set(ram)
    term_days = _date_set(terms) - _date_set(breaks)
    magh_map = dict(zip(pd.to_datetime(magh.date).dt.date, magh.maghrib))

    d = pd.DataFrame({"date": sorted(set(dates))})
    d["weekday_num"] = [x.isoweekday() for x in d.date]          # Mon=1..Sun=7
    d["weekday"] = [WEEKDAYS[x.weekday()] for x in d.date]
    d["is_weekend"] = d.weekday_num >= 6                           # UAE: Sat-Sun since 2022
    d["holiday_name"] = [hol_days.get(x) for x in d.date]
    d["is_public_holiday"] = d.holiday_name.notna()
    d["is_ramadan"] = [x in ram_days for x in d.date]
    d["is_school_term"] = [x in term_days for x in d.date]
    d["is_school_day"] = d.is_school_term & ~d.is_weekend & ~d.is_public_holiday
    d["maghrib"] = [magh_map.get(x) for x in d.date]
    d["day_type"] = np.select(
        [d.is_public_holiday, d.is_weekend, d.is_school_day],
        ["Public holiday", "Weekend", "School day"], default="Working day, school holiday")
    missing = d.maghrib.isna().sum()
    if missing:
        raise ValueError(f"{missing} dates have no Maghrib time; extend calendar_data.RANGE_END")
    return d


def add_time_flags(df: pd.DataFrame) -> pd.DataFrame:
    t = df.incident_time.dt.tz_localize(None)  # local wall-clock time
    df = df.copy()
    df["date"] = t.dt.date
    df["hour"] = t.dt.hour.astype(int)
    df["month"] = t.dt.strftime("%Y-%m")
    df["time_minute"] = (t.dt.hour * 60 + t.dt.minute).astype(int)
    cal = calendar_table(df.date)
    df = df.merge(cal, on="date", how="left")
    mg = pd.to_datetime(df.date.astype(str) + " " + df.maghrib)
    df["minutes_to_maghrib"] = ((mg - t).dt.total_seconds() / 60).round(1)
    df["minutes_to_iftar"] = df.minutes_to_maghrib.where(df.is_ramadan)
    df["is_school_run_hour"] = df.hour.isin(SCHOOL_RUN_HOURS)
    df["is_pre_maghrib_hour"] = df.minutes_to_maghrib.between(0, 60, inclusive="right")
    return df


# ---------------------------------------------------------------- main
def run() -> dict:
    df = pd.read_parquet(CLEAN)
    df["h3_cell"] = [h3.latlng_to_cell(a, b, H3_RES) for a, b in zip(df.lat, df.lon)]

    if ROADS.exists() and ROADS.stat().st_mtime > EDGES.stat().st_mtime:
        roads = gpd.read_parquet(ROADS)
    else:
        roads = build_roads(gpd.read_parquet(EDGES))
        roads.to_parquet(ROADS)
    df, stats = match_roads(df, roads)
    lengths = road_lengths(roads)
    df = df.merge(lengths[["name", "road_km", "name_display"]].rename(
                      columns={"name": "major_road_name", "road_km": "major_road_km",
                               "name_display": "major_road_name_en"}),
                  on="major_road_name", how="left")
    lengths.to_csv(RESULTS / "03_road_lengths.csv", index=False)
    write_json(RESULTS / "03_road_match.json", stats)

    df = add_time_flags(df)
    df.to_parquet(ENRICHED, index=False)
    print(f"Enriched {len(df):,} incidents; named major-road match {stats['matched_named_major_road_pct']}%")
    return stats


if __name__ == "__main__":
    run()
