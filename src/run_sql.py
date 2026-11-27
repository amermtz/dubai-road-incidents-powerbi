"""Stage 4: run every sql/*.sql file in DuckDB and save each query to results/.

A SQL file holds one or more queries, each introduced by a line
``-- name: <query_name>``. Results are written to
``results/<file stem>__<query_name>.csv``.

Views available to the SQL:
  inc          enriched incidents on complete analysis days only
  days         one row per complete analysis day, with calendar flags
               (days with zero incidents are still listed: they are exposure)
  road_lengths named OSM roads with total length in km
  ramadan      Ramadan periods (data/calendar/ramadan.csv)
"""
from __future__ import annotations

from datetime import timedelta

import duckdb
import pandas as pd

from common import ARCHIVE, CAL, ENRICHED, PROCESSED, RESULTS, SQL_DIR, write_json
from enrich import calendar_table

MAX_PUBLICATION_LAG_H = 20   # observed max 19.4 h (results/01_data_checks.json)
GAP_THRESHOLD = 0.4          # a day with < 40% of the median count is a collection gap


def analysis_days() -> tuple[pd.DataFrame, dict]:
    raw = pd.read_csv(ARCHIVE, dtype=str, usecols=["acci_time", "load_timestamp"])
    t = pd.to_datetime(raw.acci_time)
    first_full = (t.min().normalize() + timedelta(days=1)).date()
    last_load = pd.to_datetime(raw.load_timestamp).max()
    last_full = ((last_load - timedelta(hours=MAX_PUBLICATION_LAG_H)).normalize()
                 - timedelta(days=1)).date()
    counts = t.dt.date.value_counts()
    days = pd.DataFrame({"date": pd.date_range(first_full, last_full, freq="D").date})
    days["raw_count"] = days.date.map(counts).fillna(0).astype(int)
    median = days.raw_count.median()
    gaps = days[days.raw_count < GAP_THRESHOLD * median]
    days = days[days.raw_count >= GAP_THRESHOLD * median].drop(columns="raw_count")
    cal = calendar_table(pd.Series(days.date))
    info = {
        "first_complete_day": str(first_full),
        "last_complete_day": str(last_full),
        "analysis_days": len(cal),
        "gap_days_excluded": [str(d) for d in gaps.date],
        "rule": (f"first archive day is partial (rolling feed window); a day counts as complete once "
                 f"the latest load is {MAX_PUBLICATION_LAG_H} h past its end; days under "
                 f"{int(GAP_THRESHOLD * 100)}% of the median count are treated as collection gaps"),
    }
    return cal, info


def split_queries(sql: str) -> list[tuple[str, str]]:
    out, name, buf = [], None, []
    for line in sql.splitlines():
        if line.strip().lower().startswith("-- name:"):
            if name and "".join(buf).strip():
                out.append((name, "\n".join(buf)))
            name, buf = line.split(":", 1)[1].strip(), []
        else:
            buf.append(line)
    if name and "".join(buf).strip():
        out.append((name, "\n".join(buf)))
    return out


def connect() -> tuple[duckdb.DuckDBPyConnection, dict]:
    days, info = analysis_days()
    days.to_parquet(PROCESSED / "analysis_days.parquet", index=False)
    con = duckdb.connect()
    con.execute(f"CREATE VIEW days AS SELECT * FROM read_parquet('{(PROCESSED / 'analysis_days.parquet').as_posix()}')")
    con.execute(f"""
        CREATE VIEW inc AS
        SELECT e.* EXCLUDE (date), CAST(e.date AS DATE) AS date
        FROM read_parquet('{ENRICHED.as_posix()}') e
        WHERE CAST(e.date AS DATE) IN (SELECT date FROM days)""")
    con.execute(f"CREATE VIEW road_lengths AS SELECT * FROM read_csv_auto('{(RESULTS / '03_road_lengths.csv').as_posix()}')")
    con.execute(f"CREATE VIEW ramadan AS SELECT * FROM read_csv_auto('{(CAL / 'ramadan.csv').as_posix()}')")
    con.execute(f"""CREATE VIEW maghrib AS SELECT date, maghrib FROM read_csv(
        '{(CAL / 'maghrib_times.csv').as_posix()}', header = true,
        columns = {{'date': 'DATE', 'sunset': 'VARCHAR', 'maghrib': 'VARCHAR'}})""")
    return con, info


def run() -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    con, info = connect()
    write_json(RESULTS / "04_analysis_window.json", info)
    written = []
    for path in sorted(SQL_DIR.glob("*.sql")):
        for name, q in split_queries(path.read_text(encoding="utf-8")):
            df = con.execute(q).fetchdf()
            out = RESULTS / f"{path.stem}__{name}.csv"
            df.to_csv(out, index=False)
            written.append(out.name)
    con.close()
    print(f"{len(written)} result files written; window {info['first_complete_day']}..{info['last_complete_day']}")
    return {"files": written, **info}


if __name__ == "__main__":
    run()
