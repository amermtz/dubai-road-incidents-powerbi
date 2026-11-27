"""Build the calendar reference files in ``data/calendar/``.

Every row carries its source. Islamic dates depend on moon sighting, so dates
that were planned or estimated rather than confirmed are marked ``status``.
When an official announcement changes a date, edit the dictionaries below and
rerun ``python run_all.py``.

Outputs
    public_holidays.csv   date, name, status, source
    ramadan.csv           year, start, end, status, source
    school_terms.csv      term, start, end, source  (student days, MoE curriculum)
    maghrib_times.csv     date, sunset, maghrib  (Dubai, every day in range)
    maghrib_verification.csv / results/00_maghrib_check.json
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from suntimes import maghrib_local, sunset_local

ROOT = Path(__file__).resolve().parents[1]
CAL = ROOT / "data" / "calendar"
RESULTS = ROOT / "results"

RANGE_START = date(2026, 1, 1)
RANGE_END = date(2027, 12, 31)

# Precautionary minutes added to astronomical sunset. Fixed before checking
# against published timetables (UAE timetables add a few minutes after sunset).
MAGHRIB_OFFSET_MIN = 3
MAGHRIB_TOLERANCE_MIN = 1

MOE_2026_27 = "UAE Ministry of Education, Academic Calendar 2026-2027 (PDF, Aug 2026)"
CABINET = "UAE Cabinet official holiday announcement"

# (date, name, status, source). status: official | school-calendar | estimated
HOLIDAYS: list[tuple[str, str, str, str]] = [
    # 2026
    ("2026-01-01", "New Year's Day", "official", CABINET),
    ("2026-03-20", "Eid al-Fitr", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-03-21", "Eid al-Fitr", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-03-22", "Eid al-Fitr", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-05-26", "Arafat Day", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-05-27", "Eid al-Adha", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-05-28", "Eid al-Adha", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-05-29", "Eid al-Adha", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-06-16", "Hijri New Year", "estimated", "moon-sighting dependent; press estimates"),
    ("2026-08-28", "Prophet's Birthday", "school-calendar", MOE_2026_27),
    ("2026-12-02", "National Day", "school-calendar", MOE_2026_27),
    ("2026-12-03", "National Day", "school-calendar", MOE_2026_27),
    ("2026-12-04", "National Day", "school-calendar", MOE_2026_27),
    # 2027 (planned in the MoE calendar; confirm when announced)
    ("2027-01-01", "New Year's Day", "school-calendar", MOE_2026_27),
    ("2027-03-08", "Eid al-Fitr", "school-calendar", MOE_2026_27),
    ("2027-03-09", "Eid al-Fitr", "school-calendar", MOE_2026_27),
    ("2027-03-10", "Eid al-Fitr", "school-calendar", MOE_2026_27),
    ("2027-03-11", "Eid al-Fitr", "school-calendar", MOE_2026_27),
    ("2027-03-12", "Eid al-Fitr", "school-calendar", MOE_2026_27),
    ("2027-05-15", "Eid al-Adha", "school-calendar", MOE_2026_27),
    ("2027-05-16", "Eid al-Adha", "school-calendar", MOE_2026_27),
    ("2027-05-17", "Eid al-Adha", "school-calendar", MOE_2026_27),
    ("2027-05-18", "Eid al-Adha", "school-calendar", MOE_2026_27),
    ("2027-06-06", "Hijri New Year", "school-calendar", MOE_2026_27),
    ("2027-12-02", "National Day", "estimated", "fixed date"),
    ("2027-12-03", "National Day", "estimated", "fixed date"),
]

# Ramadan: first and last fasting day (inclusive).
RAMADAN = [
    (2026, "2026-02-18", "2026-03-19", "official", "UAE moon-sighting committee; 30-day timetables from 18 Feb"),
    (2027, "2027-02-08", "2027-03-09", "estimated",
     "astronomical estimate, consistent with MoE Eid al-Fitr holiday 8-12 Mar 2027; confirm after sighting"),
]

# Only the 2026-27 year is listed: the incident archive starts in Nov 2026.
# Add 2027-28 from the MoE calendar before Aug 2027.
# Student days in school, MoE curriculum. Breaks inside a term are carved out
# below. Dubai private schools on other curricula follow the unified
# 2026-2029 calendar for main breaks; the flag is an approximation of
# school-run traffic, not a per-school schedule.
SCHOOL_TERMS = [
    ("2026-27 T1", "2026-08-31", "2026-12-11", MOE_2026_27),
    ("2026-27 T2", "2027-01-04", "2027-04-02", MOE_2026_27),
    ("2026-27 T3", "2027-04-12", "2027-07-02", MOE_2026_27),
]
SCHOOL_BREAKS_IN_TERM = [
    ("2026-10-12", "2026-10-16", "Mid-term break", MOE_2026_27),
]

# Published Dubai Maghrib times used to check the calculation. These are
# press reproductions (Gulf News, What's On Dubai, The First Group, Feb 2026)
# that agree with each other; none of them credits IACAD directly.
# Add official IACAD / Dulook DXB values to maghrib_official_check.csv.
PRESS_MAGHRIB_2026 = {
    "2026-02-18": "18:18", "2026-02-19": "18:19", "2026-02-20": "18:19", "2026-02-21": "18:20",
    "2026-02-22": "18:20", "2026-02-23": "18:21", "2026-02-24": "18:21", "2026-02-25": "18:22",
    "2026-02-26": "18:22", "2026-02-27": "18:23", "2026-02-28": "18:24", "2026-03-01": "18:24",
    "2026-03-02": "18:25", "2026-03-03": "18:25", "2026-03-04": "18:26", "2026-03-05": "18:26",
    "2026-03-06": "18:27", "2026-03-07": "18:27", "2026-03-08": "18:28", "2026-03-09": "18:28",
    "2026-03-10": "18:29", "2026-03-11": "18:29", "2026-03-12": "18:30", "2026-03-13": "18:30",
    "2026-03-14": "18:31", "2026-03-15": "18:31", "2026-03-16": "18:31", "2026-03-17": "18:32",
    "2026-03-18": "18:32", "2026-03-19": "18:33",
}
PRESS_SOURCE = "Gulf News / What's On Dubai / The First Group Ramadan 2026 Dubai tables"


def _days(start: date, end: date):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def build_maghrib() -> pd.DataFrame:
    rows = []
    for d in _days(RANGE_START, RANGE_END):
        rows.append({
            "date": d.isoformat(),
            "sunset": sunset_local(d).strftime("%H:%M:%S"),
            "maghrib": maghrib_local(d, MAGHRIB_OFFSET_MIN).strftime("%H:%M"),
        })
    return pd.DataFrame(rows)


def verify_maghrib(maghrib: pd.DataFrame) -> dict:
    calc = maghrib.set_index("date")["maghrib"]

    def _cmp(ref: dict[str, str], source: str, level: str) -> list[dict]:
        out = []
        for ds, published in ref.items():
            c = datetime.strptime(calc[ds], "%H:%M")
            p = datetime.strptime(published, "%H:%M")
            out.append({"date": ds, "published": published, "calculated": calc[ds],
                        "diff_min": int((c - p).total_seconds() // 60),
                        "source": source, "level": level})
        return out

    rows = _cmp(PRESS_MAGHRIB_2026, PRESS_SOURCE, "press")
    official_path = CAL / "maghrib_official_check.csv"
    if official_path.exists():
        off = pd.read_csv(official_path, dtype=str).dropna(subset=["maghrib"])
        off = off[off["maghrib"].str.strip() != ""]
        rows += _cmp(dict(zip(off["date"], off["maghrib"].str.strip())),
                     "IACAD / Dulook DXB (entered by hand)", "official")
    check = pd.DataFrame(rows)
    check.to_csv(CAL / "maghrib_verification.csv", index=False)

    n_off = int((check.level == "official").sum())
    within = check.diff_min.abs() <= MAGHRIB_TOLERANCE_MIN
    official_ok = n_off >= 5 and bool(within[check.level == "official"].all())
    summary = {
        "rule": f"NOAA sunset (Dubai 25.2048N 55.2708E, -0.833 deg) + {MAGHRIB_OFFSET_MIN} min, rounded",
        "tolerance_min": MAGHRIB_TOLERANCE_MIN,
        "dates_checked": int(len(check)),
        "within_tolerance": int(within.sum()),
        "max_abs_diff_min": int(check.diff_min.abs().max()),
        "press_dates": int((check.level == "press").sum()),
        "official_dates": n_off,
        "verification_level": "official" if official_ok else ("press" if within.all() else "failed"),
    }
    return summary


def build_all() -> dict:
    CAL.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(HOLIDAYS, columns=["date", "name", "status", "source"]).to_csv(
        CAL / "public_holidays.csv", index=False)
    pd.DataFrame(RAMADAN, columns=["year", "start", "end", "status", "source"]).to_csv(
        CAL / "ramadan.csv", index=False)
    pd.DataFrame(SCHOOL_TERMS, columns=["term", "start", "end", "source"]).to_csv(
        CAL / "school_terms.csv", index=False)
    pd.DataFrame(SCHOOL_BREAKS_IN_TERM, columns=["start", "end", "name", "source"]).to_csv(
        CAL / "school_breaks_in_term.csv", index=False)
    official = CAL / "maghrib_official_check.csv"
    if not official.exists():
        pd.DataFrame({"date": ["2026-11-27", "2026-12-15", "2027-01-15", "2027-02-10", "2027-03-01"],
                      "maghrib": [""] * 5}).to_csv(official, index=False)
    maghrib = build_maghrib()
    maghrib.to_csv(CAL / "maghrib_times.csv", index=False)
    summary = verify_maghrib(maghrib)
    (RESULTS / "00_maghrib_check.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(build_all(), indent=2))
