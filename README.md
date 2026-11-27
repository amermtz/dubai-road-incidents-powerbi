# Dubai Road Incident Hotspots

When and where traffic incidents cluster in Dubai. Built with Dubai Police open
data, SQL (DuckDB), H3 hexagons, OpenStreetMap roads and a Power BI dashboard.

**Data window:** 6,739 incidents on 20 complete days, **6–25 Nov 2026**. A daily
collector keeps adding to the archive, and every number below is rebuilt from it
by `python run_all.py`.

> The open feed only returns the latest ~7,000 incidents, which is about three
> weeks. There is no public historical extract, so this repo keeps its own
> archive (`data/archive/`). The window gets longer with every collection run.

## Key findings (6–25 Nov 2026)

This section is a fixed snapshot of the first 20-day window. The memo and every file
in `results/` are rebuilt on each collection, so they cover the latest window.

| | Finding | Source |
|---|---|---|
| 1 | **Motorcycles are in 16% of collisions but 45% of severe incidents.** 58% of motorcycle collisions are severe, against 9% of vehicle-only collisions. | `results/07_memo_facts__*` |
| 2 | **The Downtown–DIFC–Trade Centre stretch of Sheikh Zayed Road is the main hotspot.** It covers 3.6% of hexagons with incidents but has 9.9% of incidents and 10 of the 20 busiest hexagons. | `results/07_memo_facts__downtown_corridor.csv` |
| 3 | **Per km, Financial Center Road (Upper Level) ranks first:** 13.5 incidents per km in 20 days (95% CI 9.0–19.6). That is 2.1× Sheikh Mohammed Bin Zayed Road, which has the highest raw count only because it is 64 km long. | `results/03_where_roads__top20_roads_per_km.csv` |
| 4 | **14:00–20:00 has 36% of incidents,** at 1.73× the rate of other hours. The busiest single hour is 14:00. | `results/07_memo_facts__afternoon_peak.csv` |
| 5 | **Incidents are spread out.** The 10 busiest hexagons have only 4.2% of incidents, and half of all incidents are in 17% of the hexagons. Corridors, times and road users matter more than single black spots. | `results/02_where_hex__hex_concentration.csv` |
| 6 | **Only 55% of incidents are collisions.** Breakdowns are 22%, and 23% of those are on just two roads (Sheikh Mohammed Bin Zayed Road and Emirates Road). | `results/01_when__by_type_group.csv` |
| 7 | **Iftar test: not estimable yet.** The archive has no Ramadan days. The design is built and tested, and it will run after Ramadan 2027 (about 8 Feb – 9 Mar). | `results/04_iftar__iftar_rate_ratio.csv` |

The three recommendations are in the one-page memo: [`report/memo.md`](report/memo.md).

| Incidents by hour and weekday | Top roads per km |
|---|---|
| ![Hour x weekday heat map](report/figures/heatmap_hour_weekday.png) | ![Roads per km](report/figures/roads_per_km.png) |
| **Incidents per H3 hexagon** | **Daily trend** |
| ![Hexagon map](report/figures/hex_map.png) | ![Daily trend](report/figures/daily_trend.png) |

## Dashboard

Power BI report with 3 pages: Overview, When and Where. It is built on the star
schema in `powerbi/data/` and the measures in `powerbi/measures.dax`.

_Screenshots, the PDF export and a short GIF will be added once the report is built._

## What is new compared with the 2026 paper

Alsaleh, Falis, Alsaleh and Ba Fakih (2026), [*Traffic Collisions: Temporal
Patterns and Severity-Weighted Hotspot Analysis*](https://arxiv.org/abs/2601.12548),
arXiv:2601.12548, analysed the same Dubai Police feed (via Dubai Pulse). They used
71,375 incidents from 5 Nov 2024 to 2 Jun 2025. They found severity-weighted hotspots
with Getis-Ord Gi* and IDW interpolation, and tested time patterns using four 6-hour
periods and chi-square tests. Their data covers about 7 months, against 20 days here,
so their seasonal picture is broader. This project adds:

- **Road-level rankings per km.** The paper reports hotspot areas and corridors, not
  named roads. Here incidents are matched to the nearest named major OpenStreetMap
  road. Each road is ranked by incidents per km with a Poisson 95% CI, so long roads
  don't top the list just because they are long. Divided roads are not counted twice.
- **A fixed H3 grid.** It needs no neighbourhood or distance settings, the cells are
  the same size everywhere, and the cell ids can be joined to other data.
- **School-run hours.** The paper's time periods are 6-hour blocks. Here the
  06:00–09:00 window on school days is compared with weekends now, and with school
  holidays once the archive covers winter break (from 14 Dec 2026).
- **A pre-iftar test design.** The paper's window included Ramadan 2025 but did not
  test it. This design compares the 60 minutes before Maghrib on Ramadan days with the
  same clock times on nearby ordinary days. It reports a rate ratio and a ratio of
  ratios, each with a 95% CI. Maghrib times are computed and checked against published
  tables.
- **Severity by road user.** The paper lists vehicle type as missing from the records.
  Here the road user (motorcycle, pedestrian, bicycle) and the minor or severe label
  are read from the category text. This shows that 45% of severe incidents involve
  motorcycles.
- **Data-quality fixes made visible.** One placeholder coordinate was shared by 50
  incidents and would have been the #1 "hotspot". It is found, logged and removed.
- **A growing, reproducible archive.** A daily collector, CI, and tests that check the
  SQL against the DAX logic.

## Data quality

7,000 raw rows from the first pull (5–26 Nov 2026). Every rule is logged in
`results/02_cleaning_log.csv`.

| Step | Rule | Rows affected | Rows after |
|---|---|---:|---:|
| 1 | Exact duplicate rows dropped | 3 | 6,997 |
| 2 | Unparseable time or coordinates dropped | 0 | 6,997 |
| 3 | Placeholder coordinate (one exact point shared by ≥ 10 incidents) dropped | 50 | 6,947 |
| 4 | Latitude/longitude swapped back | 0 left | 6,947 |
| 5 | Outside the Emirate of Dubai boundary (OSM) dropped | 12 | 6,935 |
| 6 | Repeated incident id dropped (latest load kept) | 0 | 6,935 |
| | **Kept after cleaning** | | **6,935 (99.07%)** |
| | First and last days are partial (publication lag 5.8–19.4 h), so complete days only | | **6,739 analysed** |

Other checks (`results/01_data_checks.json`, `results/03_road_match.json`):

| Check | Result |
|---|---|
| Time zone | `acci_time` is Dubai local time. The hourly low is at 03:00–05:00, and the load timestamps only fit local time. |
| Categories mapped Arabic → English | 80 of 80 (100%; 81 by 27 Nov). Each meaning was checked against Modern Standard Arabic and Gulf police usage (`review`), with notes on 9 ambiguous terms (`review_note`). There is no native-speaker check yet (`native_speaker_check` is blank). New categories make CI fail until they are mapped. |
| Matched to a named major road within 150 m | 75.4%. Unmatched incidents still count in every analysis that isn't by road. |
| Maghrib rule (NOAA sunset + 3 min) | Matches 30 of 30 published Dubai Ramadan 2026 times within 1 minute (20 exactly). The sources are press tables, so the check is logged as press-level. |
| Dashboard KPIs vs SQL | 5 headline KPIs are reconciled in `report/kpi_reconciliation.csv` and checked by `tests/test_reconciliation.py`. |

## How it works

```
Data.Dubai feed ─► data/archive/ ─► clean ─► enrich ─► SQL (DuckDB) ─► results/
    (daily)         (committed)              H3 res 8      sql/01–07      ├─► report/memo.md
                                             nearest road                 ├─► report/figures/
                                             calendar, Maghrib            └─► powerbi/data/ (star schema)
```

| Folder | What is in it |
|---|---|
| `scripts/download_data.py` | Fetches the feed (Data.Dubai dataset 469979) and merges it into the archive. Also fetches the OSM drive network. |
| `src/` | `clean.py`, `enrich.py`, `calendar_data.py`, `suntimes.py`, `run_sql.py`, `export_powerbi.py`, `figures.py` |
| `sql/` | `01_when`, `02_where_hex`, `03_where_roads`, `04_iftar`, `05_school_run`, `06_kpis`, `07_memo_facts` |
| `data/` | `category_map.csv`, the calendar tables (holidays, Ramadan, school terms, Maghrib times), the archive |
| `results/` | Every query result as CSV, plus the check and cleaning logs |
| `powerbi/` | Star schema CSVs (`fact_incidents`, `dim_date`, `dim_time`, `dim_category`, `dim_location`), `measures.dax`, `theme.json` |
| `report/` | Memo, figures, KPI reconciliation |
| `tests/` | Cleaning rules, calendar and Maghrib, SQL logic (including the iftar test on synthetic data), reconciliation |

`NOTES.md` explains the main ideas: the star schema, measures vs calculated
columns, why H3, why per km, and how the iftar comparison is built.
`DEVLOG.md` records the decisions and the bugs the tests caught.

## How to run

Python 3.12.

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python run_all.py                 # fetch the latest feed, then rebuild everything
python run_all.py --no-download   # rebuild from the committed archive only
python run_all.py --from sql      # resume from one step
python -m pytest
```

The first run downloads the OpenStreetMap drive network for Dubai, which can
take 30–40 minutes through Overpass. After that it is cached, and a full rebuild
takes about 7 seconds.

**Collection.** `.github/workflows/collect.yml` runs every day at 06:00 Dubai time.
It adds new incidents to `data/archive/` and refreshes the outputs. If Data.Dubai
blocks GitHub runners, run `scripts/collect_local.ps1` (for example from Windows
Task Scheduler). The feed keeps about three weeks, so a collection must run at
least once every ~2 weeks or incidents are lost.

## Limits

- **Not every incident is a crash.** This is the Dubai Police operations log. It
  includes breakdowns, parking violations and road hazards. Each number says which
  group it uses, and every analysis can be filtered to collisions.
- **Reported incidents only.** Minor crashes settled through apps, or never
  reported, are missing. Busy, visible places may be over-represented.
- **Severity is coarse.** It is minor or severe from the category text. There are
  no injury or fatality counts.
- **Short window.** 20 days of school term 1. Monthly trends, school holidays and
  Ramadan need the archive to grow.
- **No traffic volumes.** Per km and per hour rates adjust for road length and time,
  not for exposure. More incidents can simply mean more cars.
- **Point accuracy.** The locations are good enough for 0.74 km² hexagons and
  nearest-road matching, but not for junction-level design.

## Data and licence

- Incidents: Dubai Police, published on [Data.Dubai](https://data.dubai) (formerly Dubai Pulse), dataset 469979.
- Roads and boundary: © OpenStreetMap contributors, ODbL.
- School calendar: UAE Ministry of Education 2026–27 academic calendar.
- Code: MIT, see [`LICENSE`](LICENSE).
