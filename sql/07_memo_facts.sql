-- Supporting numbers for report/memo.md. Every number quoted in the memo
-- comes from a file in results/.

-- name: severe_by_road_user
-- Who is involved in incidents the police classed as severe (بليغ)?
SELECT CASE
           WHEN incident_type ILIKE '%motorcycle%' THEN 'Motorcycle'
           WHEN incident_type ILIKE '%bicycle%' OR incident_type ILIKE '%two bikes%' THEN 'Bicycle / two bikes'
           WHEN incident_type ILIKE '%pedestrian%' THEN 'Pedestrian'
           ELSE 'Vehicle only'
       END AS road_user,
       COUNT(*) AS severe_incidents,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_severe
FROM inc WHERE severity = 'Severe'
GROUP BY 1 ORDER BY severe_incidents DESC;

-- name: severity_rate_by_road_user
-- Of all collisions involving each road user, what share are severe?
SELECT CASE
           WHEN incident_type ILIKE '%motorcycle%' THEN 'Motorcycle'
           WHEN incident_type ILIKE '%bicycle%' OR incident_type ILIKE '%two bikes%' THEN 'Bicycle / two bikes'
           WHEN incident_type ILIKE '%pedestrian%' THEN 'Pedestrian'
           ELSE 'Vehicle only'
       END AS road_user,
       COUNT(*) AS collisions,
       SUM((severity = 'Severe')::INT) AS severe,
       ROUND(100 * AVG((severity = 'Severe')::INT), 1) AS pct_severe
FROM inc WHERE is_crash
GROUP BY 1 ORDER BY collisions DESC;

-- name: downtown_corridor
-- Business Bay / Downtown / DIFC / Trade Centre box: 25.170-25.235 N,
-- 55.240-55.300 E (about 6.5 km x 6 km around Sheikh Zayed Road).
WITH h AS (
    SELECT h3_cell, COUNT(*) AS n,
           BOOL_AND(lat BETWEEN 25.170 AND 25.235 AND lon BETWEEN 55.240 AND 55.300) AS in_box
    FROM inc GROUP BY h3_cell
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (ORDER BY n DESC, h3_cell) AS rk FROM h
)
SELECT SUM(n) FILTER (WHERE in_box) AS corridor_incidents,
       ROUND(100.0 * SUM(n) FILTER (WHERE in_box) / SUM(n), 1) AS corridor_pct_of_all,
       COUNT(*) FILTER (WHERE in_box) AS corridor_hexes,
       ROUND(100.0 * COUNT(*) FILTER (WHERE in_box) / COUNT(*), 1) AS corridor_pct_of_hexes,
       COUNT(*) FILTER (WHERE in_box AND rk <= 20) AS corridor_hexes_in_top20,
       ROUND(SUM(n) FILTER (WHERE in_box) / COUNT(*) FILTER (WHERE in_box), 1) AS corridor_incidents_per_hex,
       ROUND(SUM(n) FILTER (WHERE NOT in_box) / COUNT(*) FILTER (WHERE NOT in_box), 1) AS elsewhere_incidents_per_hex
FROM ranked;

-- name: breakdowns_by_road
-- Where breakdowns happen: they block lanes and cause follow-on collisions.
SELECT COALESCE(major_road_name_en, '(no named major road)') AS road,
       COUNT(*) AS breakdowns,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_breakdowns,
       SUM((incident_type ILIKE 'Heavy%')::INT) AS heavy_vehicle
FROM inc WHERE type_group = 'Breakdown'
GROUP BY 1 ORDER BY breakdowns DESC LIMIT 10;

-- name: afternoon_peak
-- Share of incidents and per-hour rate in 14:00-19:59 vs the rest of the day.
SELECT ROUND(100.0 * AVG((hour BETWEEN 14 AND 19)::INT), 1) AS pct_in_14_to_20h,
       ROUND(COUNT(*) FILTER (WHERE hour BETWEEN 14 AND 19) / (SELECT COUNT(*) FROM days) / 6.0, 2) AS per_hour_14_to_20h,
       ROUND(COUNT(*) FILTER (WHERE hour NOT BETWEEN 14 AND 19) / (SELECT COUNT(*) FROM days) / 18.0, 2) AS per_hour_other,
       ROUND((COUNT(*) FILTER (WHERE hour BETWEEN 14 AND 19) / 6.0)
             / (COUNT(*) FILTER (WHERE hour NOT BETWEEN 14 AND 19) / 18.0), 2) AS ratio
FROM inc;
