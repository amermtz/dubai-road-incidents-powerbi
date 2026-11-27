# Notes

Short explanations of the ideas this project relies on.

## Star schema, and why Power BI likes it

A star schema keeps **one fact table** of events in the middle (here
`fact_incidents`, one row per incident). It holds only keys and measurable
values. **Dimension tables** around it describe those events: `dim_date`,
`dim_time`, `dim_category` and `dim_location`. Each relationship is
many-to-one, from the fact table to a dimension.

Power BI's engine (VertiPaq) is built for this shape:

- Filters flow one way, from a dimension to the fact. A slicer on
  `dim_date[day_type]` filters incidents cleanly, with no ambiguous paths.
- Columns compress well. Text such as category names is stored once in a
  small dimension, not 7,000 times in the fact table.
- DAX time intelligence (`DATESBETWEEN`, `SAMEPERIODLASTYEAR`, ...) needs a
  proper date table: contiguous dates, marked as the date table. `dim_date`
  includes days with **zero** incidents, which is what makes "incidents per
  day" correct.

A single flat table would work for 7,000 rows. It would still make every
measure harder to write, and it would break as soon as two tables need the
same filter.

## Measure vs calculated column

A **calculated column** is computed once per row when the model refreshes, and
it is stored. It is the right choice for a fixed attribute of a row that you
want to slice by. In this project the equivalents are precomputed in Python
and exported, for example `dim_time[is_school_run_hour]` and
`dim_location[road_rankable]`.

A **measure** is computed at query time, in the current filter context, and
nothing is stored. `[Incidents per Day]` must be a measure:

```DAX
Incidents per Day = DIVIDE ( [Total Incidents], [Days in Period] )
```

On a card it divides all incidents by all days. In the weekday x hour matrix,
the same formula divides one cell's incidents by the number of, say, Tuesdays.
A calculated column cannot do this, because it has no idea which visual or
slicer it is in.

Rule of thumb: if the answer changes when the user clicks a slicer, it is a
measure.

## Why H3 hexagons

H3 is Uber's global grid of hexagons. At resolution 8 each cell is about
0.74 km², roughly a few city blocks.

- **Equal size and shape.** Every cell has the same area, so counts are
  comparable. Districts and postcodes vary hugely in size.
- **Hexagons have one kind of neighbour.** All six neighbours share an edge
  and sit at the same distance. Squares have edge and corner neighbours at
  different distances, which distorts smoothing and hotspot shapes.
- **Stable ids.** A cell id such as `88435xxxxxxxxxx` means the same place in
  any dataset, so results can be joined to other data later.
- **No tuning parameters.** Clustering methods such as DBSCAN need an epsilon
  and a minimum count. Hotspot statistics such as Getis-Ord Gi* (used in the
  2026 paper) need a neighbourhood definition. In both cases the hotspots move
  when those settings change. A fixed grid gives the same answer every time
  and is easy to map in Power BI.

## Why incidents are counted per km for roads

A long road collects more incidents just by being long. Sheikh Mohammed bin
Zayed Road is many times longer than a short arterial road, so ranking by raw
count mostly ranks roads by length. Dividing by the road's length in
OpenStreetMap gives **incidents per km**. That measures how dangerous each
kilometre is, which is what matters when choosing where to act.

Two guards keep the rate stable:

- roads shorter than **2 km** are not ranked (one incident on 300 m would be
  3.3 per km);
- roads need at least **10 incidents**.

The raw-count ranking is still saved (`results/03_where_roads__top20_roads_by_count.csv`)
so the difference is visible.

Incidents are matched to the nearest **major** road (motorway to tertiary,
plus their link roads) within 150 m. Matching to *any* road sent many points
on the main carriageway to the service roads and residential streets that run
beside it. `results/03_road_match.json` logs both match rates.

## How the iftar comparison is built

**Question:** is there more traffic trouble in the hour before iftar, when
people rush home to break the fast?

- **Test window:** the 60 minutes before Maghrib (sunset prayer, when the
  fast ends) on each Ramadan day.
- **Comparison:** the **same clock-time window** on ordinary days in the four
  weeks before and after Ramadan. Each comparison day uses the window of its
  nearest Ramadan day. Public holidays and the three days after Ramadan (Eid)
  are left out.
- **Rate:** incidents per window-hour.
- **Rate ratio:** Ramadan rate / comparison rate. The 95% CI treats counts as
  Poisson, on the log scale: `exp(ln RR ± 1.96·sqrt(1/a + 1/b))`.

**Why the comparison times matter.**

- A naive comparison, such as the pre-iftar hour vs the average hour, mixes
  the iftar effect with the normal evening peak. 17:00–18:00 is busy every
  day. Using the same clock times on nearby non-Ramadan days keeps the time
  of day fixed, so only "is it Ramadan?" changes.
- Nearby weeks keep the season, the school term and the daylight almost the
  same. Maghrib moves about a minute a day in February and March.
- Ramadan also changes the whole day: shorter working hours, and late-night
  traffic after taraweeh. The second estimate, the **ratio of ratios**,
  divides by the same Ramadan vs comparison ratio for the rest of the day. It
  answers whether the pre-iftar hour rises *more* than the day as a whole.

**Maghrib times.** These are computed from the NOAA solar equations
(sunset at -0.833°) plus 3 precautionary minutes. That rule was fixed before
any checking. It matches all 30 published Dubai Ramadan 2026 times within
1 minute (20 of them exactly). Those published tables are press reproductions
(Gulf News, What's On Dubai, The First Group) that do not credit IACAD, so the
verification is logged as *press-level*. Five official values from IACAD or
the Dulook DXB app go in `data/calendar/maghrib_official_check.csv` to raise
it to *official*.

**Status today:** the archive starts in November 2026, so there are no
Ramadan days yet. The test returns "not estimable" and does not guess. The
next Ramadan is expected around 8 February to 9 March 2027. The daily
collector will have the four comparison weeks before it, Ramadan itself and
the weeks after it by mid-April 2027. The same code then produces the
estimate.

## Limits

- **Not every incident is a crash.** The feed is the Dubai Police operations
  log. It includes breakdowns, double parking, stray animals, congestion
  reports and other violations. Only about 56% are collisions (`is_crash`).
  Every analysis can be filtered to collisions, and the memo says which
  population each number uses.
- **Reporting is not perfect.** Incidents enter the log when someone calls or
  a patrol sees them. Minor crashes settled through apps (such as Dubai
  Police's self-reporting for minor accidents) or never reported are missing.
  Busy, visible places may be over-represented compared with quiet ones.
- **Severity is coarse.** It comes from the category text: minor (بسيط) or
  severe (بليغ). There are no injury counts or fatality outcomes.
- **Short window.** The open feed only keeps about three weeks, so the first
  results cover 20 complete days in November 2026, during school term 1. Month
  and season effects, school holidays and Ramadan need the archive to grow.
  The daily collector does this, and every number in this repo is regenerated
  from it.
- **Locations are points from a call log.** They are good enough for 0.74 km²
  hexagons and nearest-road matching. They are not precise enough for
  junction-level design.
- **Exposure is unknown.** There are no traffic volumes, so "more incidents"
  can simply mean "more cars". The per-km and per-hour rates normalise for
  road length and time, not for traffic.
