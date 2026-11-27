# Dev log

## 2026-11-27: Stages 1–5, memo, automation

**Data source.** Dubai Pulse now redirects to data.dubai. The incidents dataset
is id 469979. Its download button calls
`/o/dda/data-services/dataset-metadata?datasetId=469979&download=true`, which
returns JSON (`acci_id, acci_name, acci_y, acci_x, acci_time, load_timestamp`).
The feed only holds the **latest 7,000 incidents** (5–26 Nov 2026 at the
first pull). No historical extract is public; the 2026 paper's GitHub repo has
no raw data either. Decision: archive every pull (`data/archive/`, committed)
and collect daily.

**Checks** (`results/01_data_checks.json`)
- `acci_time` is Dubai local time. The hourly trough is at 03–05 and the
  morning rise starts at 07; `load_timestamp` is only consistent with local time.
- Publication lag: 5.8–19.4 h. So the first and last days are partial and the
  analysis uses complete days only (20 days, 6–25 Nov).
- 3 exact duplicates and 50 rows with lat/lon swapped. **All 50 swapped rows
  share one exact point (25.0758 N, 54.9473 E)**, with mixed categories. It is
  a placeholder, not a hotspot. Before this was caught it was the #1 hexagon.
  New rule: drop any exact point shared by ≥ 10 incidents (no real point
  repeats more than 4 times).
- 12 points fall outside the Dubai boundary. Kept: 99.07%.

**Categories.** 80 Arabic categories mapped to English, with severity from the
suffix (بسيط minor / بليغ severe), a type group and `is_crash`. Only ~55% of
incidents are collisions; the rest are breakdowns, violations and hazards.

**Roads.** osmnx drive network for the Emirate (127k edges; the Overpass
download took about 40 min, then it is cached).
- Nearest-any-road sends 30% of points to residential/service roads, and 31%
  of the nearest major segments have no name. So the match is to the nearest
  **named** major road within 150 m (75.4%).
- **Divided roads were counted twice** (two one-way carriageways). E311 showed
  127 km. Road length is now two-way segments + half of the one-way main
  segments (links count fully), which gives E311 63.7 km and SZR 59 km.
- English names come from OSM `name:en`.

**Calendar.**
- Official MoE 2026-27 calendar (PDF): term dates, mid-term break, winter
  break 14 Dec, Eid holiday 8–12 Mar 2027.
- Maghrib = NOAA sunset + 3 min (rule fixed before checking). It matches 30/30
  published Dubai Ramadan 2026 times within 1 min (20 exact). Those sources are
  press tables (Gulf News, What's On, First Group) that don't credit IACAD.
  IACAD blocks scripted access (403), so the official check is left as
  a manual step (`maghrib_official_check.csv`).

**Bugs caught by tests**
- `dim_date[in_analysis_window]` was all False (datetime64 vs date in
  `isin`). That would have made every per-day DAX measure blank. Fixed, and
  all dates are normalised in the export.
- DuckDB: `GROUP BY ALL` can't mix an aggregate and a column in one
  expression; `window` is reserved; `read_csv_auto` typed Maghrib as TIME.

**Iftar path check.** Swapped in a fake Ramadan (14–21 Nov) temporarily: SQL
rate ratio 1.076 = the DAX-equivalent computed from the star schema. Then the
real calendar was restored and everything was rebuilt.

**Automation.** `run_all.py` (about 7 s without download).
`.github/workflows/ci.yml` runs pipeline + tests. `collect.yml` runs daily at
06:00 Dubai and commits the archive and outputs as github-actions[bot].
`scripts/collect_local.ps1` is the fallback if Data.Dubai blocks GitHub runners.

## 2026-11-27: README

Wrote `README.md`: key findings for 6–25 Nov with the result file behind each one,
what is new vs the 2026 paper, the data-quality table (taken from the cleaning log),
how to run, collection and limits. The paper's citation isn't recorded anywhere, so
the README has a TODO marker instead of a guess. Rebuilt with `run_all.py --no-download`
(9.4 s); headline KPIs are unchanged. Tests: 20 passed, 1 skipped (manual dashboard
reconciliation).

**Correction: the 2026 paper.** It is Alsaleh et al. (2026), arXiv:2601.12548:
71,375 incidents from 5 Nov 2024 to 2 Jun 2025, using Getis-Ord Gi* and IDW. It does
**not** use DBSCAN, as NOTES and the README had said; both are now fixed. The paper
links no GitHub repo, so the earlier note about "the paper's GitHub repo" can't be
confirmed. Its 7-month window shows that a longer extract was once available on Dubai
Pulse; today's feed only keeps the latest 7,000 rows. The README now cites the paper
and compares against what it actually did.

**Publishing prep.** Moved the OSM extract from `data/raw/osm/` to `data/osm/` and
committed it (13 MB parquet + boundary; ODbL, credited in the README). Without it, the
first CI run would spend about 40 min on Overpass, against a 45 min timeout, and a fresh
download could shift the road results. The osmnx download cache (64 MB) stays ignored.
The CI cache steps are removed.

## 2026-11-27: Local collection live, first new category

The GitHub collector gets a non-JSON page from Data.Dubai (it blocks cloud runners), so
collection runs from a local scheduled task (`collect_local.ps1`, daily 06:30). The first
local run added 237 incidents. One new category came with them,
`اصطدام بين حافلة نقل عمال ومركبة - بليغ` (worker bus vs vehicle, severe), and
`test_every_archive_category_is_mapped` failed CI as intended. It is now mapped
(`verified = no`). The analysis window is still 6–25 Nov: 26 Nov counts as complete
once the latest load is 20 h past the end of the day.

## 2026-11-27: Translation review, deterministic SQL, collector hardening

**Translations.** No native speaker is available, so `verified` was replaced by three
columns. `review` records that each meaning was checked against Modern Standard Arabic and
Gulf police usage. `review_note` covers 9 ambiguous terms: صدم باب (door or gate), مركبات
مخالفة, دراجتين (motorcycle or bicycle), the truncated المشا, and تدهور for two-wheelers.
`native_speaker_check` is kept blank for a human check later. The terms are formal police
Arabic, not dialect; the Gulf words are دبل بارك (double park), تفحيط (drifting) and
استعراضات (stunts).

**Bug: non-deterministic SQL.** A rebuild changed the main road of hexagon #19 with no
new data. `mode()` in DuckDB picks an arbitrary winner on ties. Replaced with
`ROW_NUMBER()` ordered by count, then name (`02_where_hex`, `03_where_roads`), and
`ANY_VALUE` with `MIN`/`MAX`. Three consecutive rebuilds now give byte-identical outputs.

**Collector.**
- `collect_local.ps1` now checks exit codes instead of using `ErrorActionPreference = Stop`.
  In Windows PowerShell 5.1, any stderr output (a Python warning, git progress) would
  otherwise fail the daily task.
- New opt-in `-Push`: it runs the tests, then commits and pushes only the data paths.
- Workflows moved to `actions/checkout@v5` and `setup-python@v6` (Node 20 deprecation).

**Data.** Local pulls on 27 Nov added 237 + 127 incidents (archive 7,364). The window
is now 21 days, 6–26 Nov (7,106 incidents). The README findings stay labelled as the
first-window snapshot.
