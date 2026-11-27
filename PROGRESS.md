# Progress

_Last updated: 2026-11-27_

## Status: Stages 1–5, memo, automation and README done. Waiting on the Power BI build.

Real data from the Dubai Police open feed (Data.Dubai dataset 469979). The feed
only returns the latest ~7,000 incidents (about 3 weeks), so the first window is
**20 complete days, 6–25 Nov 2026 (6,739 incidents)**. A daily collector grows
the archive.

## Results (first window)
- Rows kept after cleaning: **99.07%**, with every removal logged (`results/02_cleaning_log.csv`)
- Categories mapped: **81 of 81 (100%)**. Meaning checked (`review`, notes on 9 ambiguous terms). Native-speaker check: none yet (optional)
- Motorcycles: 16% of collisions but **45% of severe incidents**
- Downtown/DIFC/SZR box: 3.6% of hexagons, 9.9% of incidents, 10 of the top 20 hexagons
- Top road per km: Financial Center Road (Upper Level), 13.5/km (95% CI 9.0–19.6), 2.1× E311
- 14:00–20:00 runs at 1.73× the rate of other hours
- Iftar test: **not estimable yet** (no Ramadan in the archive). The code is tested on synthetic data and on a simulated Ramadan, and SQL = DAX path
- Maghrib rule (NOAA sunset + 3 min) matches 30/30 published dates within ±1 min. These are press-level sources; official check pending
- Tests: **20 passed, 1 skipped** (the skip is the manual dashboard reconciliation)

## Done
- [x] 1. Download (`scripts/download_data.py`), archive, data checks (`results/01_data_checks.json`)
- [x] 2. Clean (6 logged rules incl. placeholder coordinate) + `data/category_map.csv`
- [x] 3. Enrich: H3 res 8, nearest named major road (75.4% matched), calendar flags, minutes to Maghrib/iftar
- [x] 4. SQL 01–07 → `results/` (25 CSVs)
- [x] 5. Star schema `powerbi/data/` + `powerbi/measures.dax` + `powerbi/theme.json`
- [x] Memo `report/memo.md` (auto-built from results), `NOTES.md`, figures
- [x] Automation: `run_all.py` (about 7 s), CI workflow, daily collector workflow, `scripts/collect_local.ps1`
- [x] `README.md` (findings, what is new vs the 2026 paper, data quality, how to run, limits).
- [x] Power BI build guide (kept outside the repo)
- [x] OSM extract committed in `data/osm/` so CI and every clone use the same road network

## Next (in order)
1. Optional: ask an Arabic speaker to look at the 9 rows with a `review_note` in `data/category_map.csv` and fill `native_speaker_check`
2. Optional: fill 5 official Maghrib times (Dulook DXB app) in `data/calendar/maghrib_official_check.csv`
3. Build the `.pbix` following the build guide, export the PDF, take screenshots and the GIF, and fill `report/kpi_reconciliation.csv`
4. Write `powerbi/report-design.md` from the screenshots, and replace the placeholder in the README's Dashboard section with the screenshots, PDF and GIF
5. Push the update. Check that the daily collector works on GitHub (fallback: `collect_local.ps1`)

## Later (automatic once the archive grows)
- School-holiday contrast after 14 Dec 2026 (winter break)
- Monthly trend
- Iftar test after Ramadan 2027 (about 8 Feb – 9 Mar). Confirm the Ramadan 2027 dates in `src/calendar_data.py` once announced
