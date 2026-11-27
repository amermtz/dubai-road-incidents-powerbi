"""Build report/memo.md (one page, three recommendations) from results/.

Every number in the memo is read from a results file, so the memo is rebuilt
whenever the archive grows. Also writes report/kpi_reconciliation.csv, the
sheet for checking the dashboard cards against SQL (Stage 7).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
REPORT = ROOT / "report"


def r(name: str) -> pd.DataFrame:
    return pd.read_csv(RES / f"{name}.csv")


def one(name: str) -> pd.Series:
    return r(name).iloc[0]


def _d(s: str) -> str:
    t = pd.Timestamp(s)
    return f"{t.day} {t.strftime('%b %Y')}"


def build_memo() -> str:
    k = one("06_kpis__headline")
    peak = one("07_memo_facts__afternoon_peak")
    sev = r("07_memo_facts__severe_by_road_user").set_index("road_user")
    sevrate = r("07_memo_facts__severity_rate_by_road_user").set_index("road_user")
    corr = one("07_memo_facts__downtown_corridor")
    roads = r("03_where_roads__top20_roads_per_km")
    by_count = r("03_where_roads__top20_roads_by_count")
    brk = r("07_memo_facts__breakdowns_by_road")
    groups = r("01_when__by_type_group").set_index("type_group")
    school = r("05_school_run__school_run_morning_vs_afternoon")
    base = one("04_iftar__sunset_hour_baseline")
    iftar = one("04_iftar__iftar_rate_ratio")
    conc = one("02_where_hex__hex_concentration")
    clean_log = r("02_cleaning_log")
    raw_rows = int(clean_log.rows_before.iloc[0])
    placeholder = int(clean_log[clean_log.rule.str.startswith('placeholder')].rows_affected.sum())

    moto_sev_pct = sev.loc["Motorcycle", "pct_of_severe"]
    moto_coll = int(sevrate.loc["Motorcycle", "collisions"])
    moto_coll_pct = round(100 * moto_coll / sevrate.collisions.sum(), 1)
    vuln_sev_pct = round(sev.loc[["Motorcycle", "Pedestrian", "Bicycle / two bikes"], "pct_of_severe"].sum(), 1)

    top = roads.iloc[0]
    longest = by_count.iloc[0]
    brk_named = brk[brk.road != "(no named major road)"]
    b1, b2 = brk_named.iloc[0], brk_named.iloc[1]
    brk_two_pct = round(b1.pct_of_breakdowns + b2.pct_of_breakdowns, 1)
    brk_two_heavy = int(b1.heavy_vehicle + b2.heavy_vehicle)
    brk_two = int(b1.breakdowns + b2.breakdowns)

    m_s = school[(school.time_window.str.startswith("Morning")) & (school.day_type == "School day")].iloc[0]
    m_w = school[(school.time_window.str.startswith("Morning")) & (school.day_type == "Weekend")].iloc[0]

    if str(iftar.status).startswith("not estimable"):
        iftar_line = (
            f"**Iftar test: not estimable yet.** The archive starts in November 2026 and has no "
            f"Ramadan days. The code and the comparison design are in place and tested "
            f"(`sql/04_iftar.sql`). The collector will have Ramadan 2027 (about 8 Feb to 9 Mar) "
            f"and the comparison weeks by mid-April 2027. For context, on ordinary days the hour "
            f"before Maghrib already runs at **{base.pre_maghrib_vs_average:.2f}×** the average "
            f"hour, so any iftar effect must be measured against the same clock time, not the "
            f"daily average."
        )
    else:
        iftar_line = (
            f"**Iftar test ({iftar.status}).** Pre-iftar rate ratio **{iftar.rate_ratio:.2f}** "
            f"(95% CI {iftar.rr_ci_low:.2f} to {iftar.rr_ci_high:.2f}); relative to the rest of "
            f"the day {iftar.ratio_of_ratios:.2f} ({iftar.ror_ci_low:.2f} to {iftar.ror_ci_high:.2f}). "
            f"{int(iftar.ramadan_days)} Ramadan days vs {int(iftar.comparison_days)} comparison days."
        )

    text = f"""# Memo: where and when to act on Dubai road incidents

**To:** road-safety and traffic-operations teams · **Data:** Dubai Police open
incident feed, {int(k.total_incidents):,} incidents on {int(k.analysis_days)} complete days
({_d(k.first_day)} to {_d(k.last_day)}) · **Method:** SQL on H3 hexagons and
OpenStreetMap roads ([repo README](../README.md))

**Context.** Dubai Police log about **{k.incidents_per_day:.0f} incidents a day**. Only
{groups.loc['Collision', 'pct']:.0f}% are collisions. The rest are breakdowns
({groups.loc['Breakdown', 'pct']:.0f}%), violations such as double parking
({groups.loc['Violation', 'pct']:.0f}%) and road hazards. Incidents are spread widely:
the 10 busiest hexagons hold only {k.top10_hex_share_pct:.1f}%, and half of all incidents
fall in {conc.pct_of_hexes_holding_50pct:.0f}% of the hexagons that have any. So the gains
come from **corridors, times and road users**, not from a handful of single spots.

## 1. Make motorcyclists the first priority

Motorcycles are involved in **{moto_coll_pct:.0f}% of collisions but {moto_sev_pct:.0f}% of
severe incidents**. {sevrate.loc['Motorcycle', 'pct_severe']:.0f}% of motorcycle collisions
are classed severe, against {sevrate.loc['Vehicle only', 'pct_severe']:.0f}% for
vehicle-only collisions. Together with pedestrians and cyclists, vulnerable road users
account for **{vuln_sev_pct:.0f}% of all severe incidents**.

*Action:* work with delivery platforms on rider speed, lane discipline and shift-length
rules, and focus motorcycle enforcement on the corridor in recommendation 2, where
riders and traffic density meet.

## 2. Manage the Downtown–DIFC–Trade Centre stretch of Sheikh Zayed Road as one hotspot

A box of about 6.5 × 6 km around Sheikh Zayed Road (Business Bay to Trade Centre) covers
{corr.corridor_pct_of_hexes:.1f}% of the hexagons with incidents but holds
**{corr.corridor_pct_of_all:.1f}% of incidents**. That is {corr.corridor_incidents_per_hex:.0f}
per hexagon against {corr.elsewhere_incidents_per_hex:.1f} elsewhere, and
**{int(corr.corridor_hexes_in_top20)} of the 20 busiest hexagons** are inside it.
Per km of road, **{top.road_en}** is the highest in Dubai at **{top.incidents_per_km:.1f}
incidents per km** in {int(k.analysis_days)} days (95% CI {top.per_km_ci_low:.1f} to
{top.per_km_ci_high:.1f}). That is {top.incidents_per_km / longest.incidents_per_km:.1f}× the rate of {longest.road_en}
({longest.incidents_per_km:.1f} per km), which has the most incidents in total only
because it is {longest.road_km:.0f} km long.

*Action:* a corridor incident-response unit for {top.road_en}, Sheikh Mohammed bin Rashid
Boulevard and the Sheikh Zayed Road interchanges, staffed for **14:00–20:00**. Those six
hours carry {peak.pct_in_14_to_20h:.0f}% of the day's incidents at
**{peak.ratio:.2f}×** the rate of other hours.

## 3. Pre-position recovery for breakdowns on the outer motorways

Breakdowns are {groups.loc['Breakdown', 'pct']:.0f}% of all incidents, and a stopped vehicle
on a motorway is a collision risk until it is cleared. **{b1.road} and {b2.road} alone
account for {brk_two_pct:.0f}% of breakdowns** ({brk_two} in {int(k.analysis_days)} days),
and {brk_two_heavy} of those are heavy vehicles.

*Action:* station recovery trucks along these two roads at peak hours, and run a
heavy-vehicle roadworthiness campaign (tyres, overheating) at the industrial and logistics
entries that feed them.

---

**When, in brief.** The busiest hour is {int(one('01_when__peak_hours').peak_hour):02d}:00. On
school days the morning 06:00–09:00 window runs at {m_s.per_hour:.1f} incidents an hour,
against {m_w.per_hour:.1f} at weekends. That is an upper bound on the school-run effect,
because weekends also lack commuters. The cleaner school-holiday comparison becomes
possible after winter break starts on 14 Dec 2026.

{iftar_line}

**Limits.** These are incidents reported to the police, not all crashes. Severity is
coarse (minor/severe from the category text). The window is {int(k.analysis_days)} days of
school term 1, so seasonal effects are not yet visible. Of {raw_rows:,} raw rows,
{int(k.total_incidents):,} were analysed: duplicates and points outside Dubai were removed,
along with one placeholder coordinate shared by {placeholder} incidents, and partial days were left out.
"""
    return text


def write_reconciliation() -> Path:
    path = REPORT / "kpi_reconciliation.csv"
    k = one("06_kpis__headline")
    fresh = pd.DataFrame({
        "kpi": ["Total Incidents", "Incidents per Day", "Crash Share %", "Top-10 Hex Share",
                "Top Road Incidents per km"],
        "sql_column": ["total_incidents", "incidents_per_day", "crash_share_pct",
                       "top10_hex_share_pct", "top_road_incidents_per_km"],
        "sql_value": [str(int(k.total_incidents)), str(k.incidents_per_day), str(k.crash_share_pct),
                      str(k.top10_hex_share_pct), str(k.top_road_incidents_per_km)],
        "dashboard_value": ["", "", "", "", ""],
        "window": f"{k.first_day}..{k.last_day}",
    })
    if path.exists():
        old = pd.read_csv(path, dtype=str).fillna("")
        if (old.dashboard_value.str.strip() != "").any():
            # Frozen once the dashboard has been read off: the check compares
            # the dashboard with the SQL values of the same window.
            return path
    fresh.to_csv(path, index=False)
    return path


def run() -> dict:
    REPORT.mkdir(parents=True, exist_ok=True)
    memo = build_memo()
    (REPORT / "memo.md").write_text(memo, encoding="utf-8")
    recon = write_reconciliation()
    words = len(memo.split())
    print(f"memo.md written ({words} words); {recon.name} ready")
    return {"memo_words": words}


if __name__ == "__main__":
    run()
