# Memo: where and when to act on Dubai road incidents

**To:** road-safety and traffic-operations teams · **Data:** Dubai Police open
incident feed, 7,106 incidents on 21 complete days
(6 Nov 2026 to 26 Nov 2026) · **Method:** SQL on H3 hexagons and
OpenStreetMap roads ([repo README](../README.md))

**Context.** Dubai Police log about **338 incidents a day**. Only
55% are collisions. The rest are breakdowns
(22%), violations such as double parking
(16%) and road hazards. Incidents are spread widely:
the 10 busiest hexagons hold only 4.3%, and half of all incidents
fall in 17% of the hexagons that have any. So the gains
come from **corridors, times and road users**, not from a handful of single spots.

## 1. Make motorcyclists the first priority

Motorcycles are involved in **16% of collisions but 46% of
severe incidents**. 59% of motorcycle collisions
are classed severe, against 9% for
vehicle-only collisions. Together with pedestrians and cyclists, vulnerable road users
account for **65% of all severe incidents**.

*Action:* work with delivery platforms on rider speed, lane discipline and shift-length
rules, and focus motorcycle enforcement on the corridor in recommendation 2, where
riders and traffic density meet.

## 2. Manage the Downtown–DIFC–Trade Centre stretch of Sheikh Zayed Road as one hotspot

A box of about 6.5 × 6 km around Sheikh Zayed Road (Business Bay to Trade Centre) covers
3.5% of the hexagons with incidents but holds
**10.0% of incidents**. That is 14
per hexagon against 4.6 elsewhere, and
**10 of the 20 busiest hexagons** are inside it.
Per km of road, **Financial Center Road (Upper Level)** is the highest in Dubai at **13.5
incidents per km** in 21 days (95% CI 9.0 to
19.6). That is 2.0× the rate of Sheikh Mohammed Bin Zayed Road
(6.9 per km), which has the most incidents in total only
because it is 64 km long.

*Action:* a corridor incident-response unit for Financial Center Road (Upper Level), Sheikh Mohammed bin Rashid
Boulevard and the Sheikh Zayed Road interchanges, staffed for **14:00–20:00**. Those six
hours carry 37% of the day's incidents at
**1.73×** the rate of other hours.

## 3. Pre-position recovery for breakdowns on the outer motorways

Breakdowns are 22% of all incidents, and a stopped vehicle
on a motorway is a collision risk until it is cleared. **Sheikh Mohammed Bin Zayed Road and Emirates Road alone
account for 23% of breakdowns** (361 in 21 days),
and 192 of those are heavy vehicles.

*Action:* station recovery trucks along these two roads at peak hours, and run a
heavy-vehicle roadworthiness campaign (tyres, overheating) at the industrial and logistics
entries that feed them.

---

**When, in brief.** The busiest hour is 14:00. On
school days the morning 06:00–09:00 window runs at 12.8 incidents an hour,
against 5.7 at weekends. That is an upper bound on the school-run effect,
because weekends also lack commuters. The cleaner school-holiday comparison becomes
possible after winter break starts on 14 Dec 2026.

**Iftar test: not estimable yet.** The archive starts in November 2026 and has no Ramadan days. The code and the comparison design are in place and tested (`sql/04_iftar.sql`). The collector will have Ramadan 2027 (about 8 Feb to 9 Mar) and the comparison weeks by mid-April 2027. For context, on ordinary days the hour before Maghrib already runs at **1.36×** the average hour, so any iftar effect must be measured against the same clock time, not the daily average.

**Limits.** These are incidents reported to the police, not all crashes. Severity is
coarse (minor/severe from the category text). The window is 21 days of
school term 1, so seasonal effects are not yet visible. Of 7,364 raw rows,
7,106 were analysed: duplicates and points outside Dubai were removed,
along with one placeholder coordinate shared by 50 incidents, and partial days were left out.
