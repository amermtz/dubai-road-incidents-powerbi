"""Run the real SQL files against small synthetic views with known answers."""
from datetime import date, timedelta

import duckdb
import pandas as pd
import pytest

from common import SQL_DIR
from run_sql import split_queries


def _query(file: str, name: str) -> str:
    return dict(split_queries((SQL_DIR / file).read_text(encoding="utf-8")))[name]


def _con(days: pd.DataFrame, inc: pd.DataFrame, maghrib: pd.DataFrame,
         ramadan: pd.DataFrame | None = None) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.register("days_df", days)
    con.register("inc_df", inc)
    con.register("mag_df", maghrib)
    con.register("ram_df", ramadan if ramadan is not None else
                 pd.DataFrame({"year": [2027], "start": ["2027-02-08"], "end": ["2027-03-09"]}))
    con.execute("CREATE VIEW days AS SELECT * FROM days_df")
    con.execute("CREATE VIEW inc AS SELECT * FROM inc_df")
    con.execute("CREATE VIEW maghrib AS SELECT * FROM mag_df")
    con.execute("CREATE VIEW ramadan AS SELECT * FROM ram_df")
    return con


def _days(start: date, n: int, ramadan: tuple[date, date] | None = None) -> pd.DataFrame:
    ds = [start + timedelta(days=i) for i in range(n)]
    return pd.DataFrame({
        "date": ds,
        "weekday_num": [d.isoweekday() for d in ds],
        "weekday": [d.strftime("%A") for d in ds],
        "is_ramadan": [bool(ramadan and ramadan[0] <= d <= ramadan[1]) for d in ds],
        "is_public_holiday": False,
        "day_type": ["Weekend" if d.isoweekday() >= 6 else "School day" for d in ds],
    })


def _inc(rows: list[tuple[date, int]]) -> pd.DataFrame:
    """rows: (date, minute_of_day)."""
    return pd.DataFrame({
        "incident_id": range(1, len(rows) + 1),
        "date": [r[0] for r in rows],
        "time_minute": [r[1] for r in rows],
        "hour": [r[1] // 60 for r in rows],
        "weekday_num": [r[0].isoweekday() for r in rows],
        "is_crash": True,
        "is_school_run_hour": [(r[1] // 60) in {6, 7, 8, 13, 14, 15} for r in rows],
        "day_type": ["Weekend" if r[0].isoweekday() >= 6 else "School day" for r in rows],
    })


def test_iftar_rate_ratio_known_answer():
    r0, r1 = date(2027, 2, 8), date(2027, 3, 9)
    days = _days(date(2027, 1, 11), 87, (r0, r1))           # 11 Jan .. 7 Apr
    mag = pd.DataFrame({"date": days.date, "maghrib": "18:20"})
    rows = []
    for d, is_r in zip(days.date, days.is_ramadan):
        rows += [(d, 18 * 60 + 0)] * (3 if is_r else 1)     # inside 17:20-18:19 window
        rows += [(d, 10 * 60)] * 5                          # outside the window
    con = _con(days, _inc(rows), mag)
    res = con.execute(_query("04_iftar.sql", "iftar_rate_ratio")).fetchdf().iloc[0]
    assert res.ramadan_days == 30
    # comparison: 28 days before + days r1+4 .. r1+31 inside the window (13 Mar .. 7 Apr = 26 days)
    assert res.comparison_days == 28 + 26
    assert res.rate_ratio == pytest.approx(3.0)
    assert res.rr_ci_low < 3.0 < res.rr_ci_high
    assert res.ratio_of_ratios == pytest.approx(3.0)
    assert res.status == "estimated"


def test_iftar_not_estimable_without_ramadan():
    days = _days(date(2026, 11, 6), 20)
    mag = pd.DataFrame({"date": days.date, "maghrib": "17:33"})
    con = _con(days, _inc([(date(2026, 11, 7), 600)]), mag)
    res = con.execute(_query("04_iftar.sql", "iftar_rate_ratio")).fetchdf().iloc[0]
    assert res.ramadan_days == 0
    assert pd.isna(res.rate_ratio)
    assert res.status.startswith("not estimable")


def test_window_edges_are_half_open():
    """An incident exactly at Maghrib is outside; 60 min before is inside."""
    days = _days(date(2026, 11, 9), 2)
    mag = pd.DataFrame({"date": days.date, "maghrib": "17:30"})
    rows = [(date(2026, 11, 9), 17 * 60 + 30), (date(2026, 11, 9), 16 * 60 + 30),
            (date(2026, 11, 10), 16 * 60 + 29)]
    con = _con(days, _inc(rows), mag)
    res = con.execute(_query("04_iftar.sql", "sunset_hour_baseline")).fetchdf().iloc[0]
    assert res.pre_maghrib_incidents == 1


def test_heatmap_divides_by_exposure_days():
    days = _days(date(2026, 11, 9), 14)      # two of every weekday
    rows = [(date(2026, 11, 9), 7 * 60)] * 4  # Monday 07:xx, 4 incidents
    con = _con(days, _inc(rows), pd.DataFrame({"date": days.date, "maghrib": "17:30"}))
    hm = con.execute(_query("01_when.sql", "hour_by_weekday")).fetchdf()
    assert len(hm) == 7 * 24
    cell = hm[(hm.weekday_num == 1) & (hm.hour == 7)].iloc[0]
    assert cell.n_days == 2 and cell.incidents_per_day == 2.0
    assert hm.incidents.sum() == 4


def test_split_queries():
    q = split_queries("-- name: a\nSELECT 1;\n-- name: b\nSELECT 2;\n")
    assert [n for n, _ in q] == ["a", "b"]
