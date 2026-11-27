"""Stage 5: write the star schema for Power BI to powerbi/data/.

    fact_incidents   one row per incident (complete analysis days only)
    dim_date         every date from first to last analysis day (incl. zero-incident days)
    dim_time         one row per minute of the day (1,440 rows)
    dim_category     Arabic -> English categories, type group, severity, crash flag
    dim_location     one row per (H3 hexagon, nearest named major road)

Relationships (all single-direction, many-to-one from the fact):
    fact_incidents[date_key]     -> dim_date[date_key]
    fact_incidents[time_key]     -> dim_time[time_key]
    fact_incidents[category_key] -> dim_category[category_key]
    fact_incidents[location_key] -> dim_location[location_key]

The fact table uses the same `inc` and `days` views as the SQL in sql/, so the
dashboard and the SQL results describe exactly the same rows.
"""
from __future__ import annotations

import h3
import pandas as pd

from common import CATEGORY_MAP, POWERBI_DATA, write_json
from run_sql import connect

IFTAR_SQL = """
WITH rp AS (SELECT CAST("start" AS DATE) AS r_start, CAST("end" AS DATE) AS r_end FROM ramadan),
grp AS (
    SELECT d.date, 'Ramadan' AS iftar_group, d.date AS matched_date FROM days d WHERE d.is_ramadan
    UNION ALL
    SELECT d.date, 'Comparison' AS iftar_group,
           CASE WHEN d.date < rp.r_start THEN rp.r_start ELSE rp.r_end END AS matched_date
    FROM days d JOIN rp
      ON (d.date BETWEEN rp.r_start - INTERVAL 28 DAY AND rp.r_start - INTERVAL 1 DAY)
      OR (d.date BETWEEN rp.r_end + INTERVAL 4 DAY AND rp.r_end + INTERVAL 31 DAY)
    WHERE NOT d.is_ramadan AND NOT d.is_public_holiday
)
SELECT g.date, g.iftar_group,
       CAST(split_part(m.maghrib, ':', 1) AS INT) * 60 + CAST(split_part(m.maghrib, ':', 2) AS INT) AS iftar_window_end
FROM grp g JOIN maghrib m ON m.date = g.matched_date
"""


def _date_key(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.strftime("%Y%m%d").astype(int)


def build() -> dict[str, pd.DataFrame]:
    con, info = connect()
    inc = con.execute("SELECT * FROM inc").fetchdf()
    days = con.execute("SELECT * FROM days").fetchdf()
    iftar = con.execute(IFTAR_SQL).fetchdf()
    con.close()
    # DuckDB DATE columns arrive as datetime64; calendar code uses datetime.date.
    # Use datetime.date everywhere so joins and isin() match.
    for df in (inc, days, iftar):
        df["date"] = pd.to_datetime(df["date"]).dt.date

    # ---- dim_category
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    cats = cats.reset_index(names="category_key")
    cats["category_key"] += 1
    dim_category = cats[["category_key", "category_ar", "category_en", "incident_type",
                         "severity", "type_group", "is_crash"]]
    unmapped = sorted(set(inc.category_ar) - set(dim_category.category_ar))
    if unmapped:
        extra = pd.DataFrame({
            "category_key": range(len(dim_category) + 1, len(dim_category) + 1 + len(unmapped)),
            "category_ar": unmapped, "category_en": "Unmapped", "incident_type": "Unmapped",
            "severity": "Unspecified", "type_group": "Unmapped", "is_crash": False})
        dim_category = pd.concat([dim_category, extra], ignore_index=True)

    # ---- dim_location: hexagon x nearest named major road
    inc["road_name"] = inc.major_road_name.fillna("(no major road within 150 m)")
    loc = (inc.groupby(["h3_cell", "road_name"], dropna=False)
              .agg(road_name_en=("major_road_name_en", "first"),
                   road_type=("major_road_type", "first"), road_km=("major_road_km", "first"))
              .reset_index().sort_values(["h3_cell", "road_name"]).reset_index(drop=True))
    loc.insert(0, "location_key", loc.index + 1)
    centers = {c: h3.cell_to_latlng(c) for c in loc.h3_cell.unique()}
    loc["hex_lat"] = loc.h3_cell.map(lambda c: round(centers[c][0], 6))
    loc["hex_lon"] = loc.h3_cell.map(lambda c: round(centers[c][1], 6))
    loc["hex_wkt"] = loc.h3_cell.map(
        lambda c: "POLYGON((" + ", ".join(f"{lon:.6f} {lat:.6f}" for lat, lon in
                                          list(h3.cell_to_boundary(c)) + [h3.cell_to_boundary(c)[0]]) + "))")
    has_road = loc.road_name != "(no major road within 150 m)"
    loc["has_road"] = has_road.astype(int)                       # 0/1 for DAX MAX()
    loc["road_rankable"] = (has_road & (loc.road_km >= 2)).astype(int)
    dim_location = loc

    # ---- dim_date: contiguous range, flag analysis days
    all_dates = pd.date_range(days.date.min(), days.date.max(), freq="D")
    from enrich import calendar_table  # same flags as the SQL
    cal = calendar_table(pd.Series(all_dates.date))
    window_days = set(pd.to_datetime(days.date).dt.date)
    cal["in_analysis_window"] = cal.date.isin(window_days)
    cal = cal.merge(iftar[["date", "iftar_group"]], on="date", how="left")
    cal["date"] = pd.to_datetime(cal.date)
    cal.insert(0, "date_key", _date_key(cal.date))
    cal["year"] = cal.date.dt.year
    cal["month_num"] = cal.date.dt.month
    cal["month_name"] = cal.date.dt.strftime("%b %Y")
    cal["month_start"] = cal.date.dt.to_period("M").dt.start_time
    cal["week_start"] = cal.date - pd.to_timedelta(cal.date.dt.day_of_week, unit="D")
    cal["weekday_short"] = cal.date.dt.strftime("%a")
    dim_date = cal

    # ---- dim_time: every minute
    t = pd.DataFrame({"time_key": range(1440)})
    t["hour"] = t.time_key // 60
    t["minute"] = t.time_key % 60
    t["time_label"] = t.apply(lambda r: f"{r.hour:02d}:{r.minute:02d}", axis=1)
    t["hour_label"] = t.hour.map(lambda h: f"{h:02d}:00")
    t["is_school_run_hour"] = t.hour.isin({6, 7, 8, 13, 14, 15})
    t["part_of_day"] = pd.cut(t.hour, bins=[-1, 5, 11, 16, 20, 23],
                              labels=["Night 00-05", "Morning 06-11", "Afternoon 12-16",
                                      "Evening 17-20", "Late 21-23"]).astype(str)
    dim_time = t

    # ---- fact
    f = inc.copy()
    f["date_key"] = _date_key(f.date)
    f["time_key"] = f.time_minute.astype(int)
    f = f.merge(dim_category[["category_key", "category_ar"]], on="category_ar", how="left")
    f = f.merge(dim_location[["location_key", "h3_cell", "road_name"]], on=["h3_cell", "road_name"], how="left")
    f = f.merge(iftar.rename(columns={"date": "date"}), on="date", how="left")
    f["in_iftar_window"] = (f.iftar_window_end.notna()
                            & (f.time_minute >= f.iftar_window_end - 60)
                            & (f.time_minute < f.iftar_window_end))
    fact = f[["incident_id", "date_key", "time_key", "category_key", "location_key",
              "lat", "lon", "minutes_to_maghrib", "minutes_to_iftar", "in_iftar_window",
              "coords_swapped"]].sort_values(["date_key", "time_key", "incident_id"])
    assert fact.category_key.notna().all() and fact.location_key.notna().all()

    return {"fact_incidents": fact, "dim_date": dim_date, "dim_time": dim_time,
            "dim_category": dim_category, "dim_location": dim_location}


def run() -> dict:
    tables = build()
    POWERBI_DATA.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        out = df.copy()
        for c in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[c]):
                out[c] = out[c].dt.strftime("%Y-%m-%d")
        out.to_csv(POWERBI_DATA / f"{name}.csv", index=False, encoding="utf-8-sig")
    summary = {name: len(df) for name, df in tables.items()}
    write_json(POWERBI_DATA / "_row_counts.json", summary)
    print(summary)
    return summary


if __name__ == "__main__":
    run()
