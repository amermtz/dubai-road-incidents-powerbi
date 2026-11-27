"""Reconciliation: the dashboard must show the same headline numbers as SQL.

1. Automatic: the five KPIs are recomputed from the Power BI star-schema
   CSVs (powerbi/data/), following the DAX definitions in powerbi/measures.dax,
   and must equal results/06_kpis__headline.csv exactly.
2. Manual: once the report is built, the values read off the dashboard cards
   go in report/kpi_reconciliation.csv (column dashboard_value). Any value
   filled in there must match the SQL value exactly.
"""
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PB = ROOT / "powerbi" / "data"
HEADLINE = ROOT / "results" / "06_kpis__headline.csv"
MANUAL = ROOT / "report" / "kpi_reconciliation.csv"

pytestmark = pytest.mark.skipif(not HEADLINE.exists() or not (PB / "fact_incidents.csv").exists(),
                                reason="run `python run_all.py` first")


def _load():
    f = pd.read_csv(PB / "fact_incidents.csv")
    d = pd.read_csv(PB / "dim_date.csv")
    c = pd.read_csv(PB / "dim_category.csv")
    loc = pd.read_csv(PB / "dim_location.csv")
    return f, d, c, loc


def dashboard_kpis() -> dict:
    """Pandas re-implementation of the DAX measures, unfiltered."""
    f, d, c, loc = _load()
    total = len(f)                                               # [Total Incidents]
    days = int(d.in_analysis_window.sum())                       # [Days in Period]
    fc = f.merge(c, on="category_key")
    crash = int(fc.is_crash.sum())                               # [Crashes]
    fl = f.merge(loc, on="location_key")
    hex_n = fl.groupby("h3_cell").size().reset_index(name="n")
    top10 = hex_n.sort_values(["n", "h3_cell"], ascending=[False, True]).head(10).n.sum()
    roads = fl[fl.has_road == 1].groupby("road_name").agg(
        n=("incident_id", "size"), km=("road_km", "max"), rankable=("road_rankable", "max"))
    roads = roads[(roads.rankable == 1) & (roads.n >= 10)]
    roads["per_km"] = roads.n / roads.km
    best = roads.reset_index().sort_values(["per_km", "road_name"], ascending=[False, True]).iloc[0]
    return {
        "total_incidents": total,
        "incidents_per_day": round(total / days, 1),
        "crash_share_pct": round(100 * crash / total, 1),
        "top10_hex_share_pct": round(100 * top10 / total, 1),
        "top_road_incidents_per_km": round(float(best.per_km), 2),
        "top_road_per_km": best.road_name,
    }


KPIS = ["total_incidents", "incidents_per_day", "crash_share_pct",
        "top10_hex_share_pct", "top_road_incidents_per_km"]


def test_star_schema_matches_sql_kpis():
    sql = pd.read_csv(HEADLINE).iloc[0]
    dash = dashboard_kpis()
    for k in KPIS:
        assert dash[k] == pytest.approx(float(sql[k]), abs=1e-9), k
    assert dash["top_road_per_km"] == sql["top_road_per_km"]


def test_manual_dashboard_readings_match():
    if not MANUAL.exists():
        pytest.skip("report/kpi_reconciliation.csv not created yet")
    m = pd.read_csv(MANUAL, dtype=str)
    filled = m[m.dashboard_value.notna() & (m.dashboard_value.str.strip() != "")]
    if filled.empty:
        pytest.skip("dashboard values not entered yet (Stage 7, after the .pbix is built)")
    for _, r in filled.iterrows():
        dv = r.dashboard_value.replace(",", "").replace("%", "").strip()
        assert float(dv) == pytest.approx(float(r.sql_value), abs=1e-9), r.kpi


def test_star_schema_integrity():
    f, d, c, loc = _load()
    t = pd.read_csv(PB / "dim_time.csv")
    assert f.incident_id.is_unique
    assert d.date_key.is_unique and c.category_key.is_unique
    assert loc.location_key.is_unique and t.time_key.is_unique and len(t) == 1440
    assert set(f.date_key) <= set(d.date_key)
    assert set(f.category_key) <= set(c.category_key)
    assert set(f.location_key) <= set(loc.location_key)
    assert set(f.time_key) <= set(t.time_key)
    dates = pd.to_datetime(d.date)
    assert (dates.diff().dropna().dt.days == 1).all(), "dim_date must be contiguous"
    in_window = set(d.loc[d.in_analysis_window, "date_key"])
    assert set(f.date_key) <= in_window
