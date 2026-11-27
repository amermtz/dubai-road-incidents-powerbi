-- Q2a WHERE: H3 hexagons (resolution 8, about 0.74 km2 each).
-- Concentration is measured over hexagons with at least one incident.

-- name: top20_hexagons
-- Most common road and type per hexagon. Ties are broken alphabetically, so
-- the output is the same on every run (mode() picks an arbitrary winner).
WITH road_rank AS (
    SELECT h3_cell, major_road_name_en AS main_road,
           ROW_NUMBER() OVER (PARTITION BY h3_cell ORDER BY COUNT(*) DESC, major_road_name_en) AS rk
    FROM inc WHERE major_road_name_en IS NOT NULL GROUP BY h3_cell, major_road_name_en
), type_rank AS (
    SELECT h3_cell, type_group AS main_type_group,
           ROW_NUMBER() OVER (PARTITION BY h3_cell ORDER BY COUNT(*) DESC, type_group) AS rk
    FROM inc WHERE type_group IS NOT NULL GROUP BY h3_cell, type_group
), h0 AS (
    SELECT h3_cell,
           COUNT(*) AS incidents,
           SUM(is_crash::INT) AS crashes,
           SUM((severity = 'Severe')::INT) AS severe,
           ROUND(AVG(lat), 5) AS mean_lat,
           ROUND(AVG(lon), 5) AS mean_lon
    FROM inc GROUP BY h3_cell
), h AS (
    SELECT h0.*, rr.main_road, tr.main_type_group
    FROM h0
    LEFT JOIN road_rank rr ON rr.h3_cell = h0.h3_cell AND rr.rk = 1
    LEFT JOIN type_rank tr ON tr.h3_cell = h0.h3_cell AND tr.rk = 1
)
SELECT ROW_NUMBER() OVER (ORDER BY incidents DESC, h3_cell) AS rank, *,
       ROUND(incidents / (SELECT COUNT(*) FROM days), 2) AS incidents_per_day,
       ROUND(100 * incidents / (SELECT COUNT(*) FROM inc), 2) AS pct_of_all,
       ROUND(100 * SUM(incidents) OVER (ORDER BY incidents DESC, h3_cell)
             / (SELECT COUNT(*) FROM inc), 2) AS cumulative_pct
FROM h ORDER BY rank LIMIT 20;

-- name: hex_concentration
WITH h AS (
    SELECT h3_cell, COUNT(*) AS n FROM inc GROUP BY h3_cell
),
r AS (
    SELECT n,
           ROW_NUMBER() OVER (ORDER BY n DESC, h3_cell) AS rk,
           SUM(n) OVER (ORDER BY n DESC, h3_cell) AS cum,
           COUNT(*) OVER () AS n_hex,
           SUM(n) OVER () AS total
    FROM h
)
SELECT MAX(n_hex) AS hexagons_with_incidents,
       MAX(total) AS incidents,
       ROUND(100 * MAX(CASE WHEN rk = 10 THEN cum END) / MAX(total), 2) AS top10_hex_share_pct,
       MIN(CASE WHEN cum >= 0.5 * total THEN rk END) AS hexes_holding_50pct,
       ROUND(100 * MIN(CASE WHEN cum >= 0.5 * total THEN rk END) / MAX(n_hex), 1) AS pct_of_hexes_holding_50pct,
       ROUND(100 * MAX(CASE WHEN rk <= CEIL(0.1 * n_hex) THEN cum END) / MAX(total), 1) AS top10pct_hexes_share_pct,
       SUM((n = 1)::INT) AS hexes_with_one_incident
FROM r;

-- name: hex_all
-- Every hexagon, for maps.
SELECT h3_cell, COUNT(*) AS incidents, SUM(is_crash::INT) AS crashes,
       SUM((severity = 'Severe')::INT) AS severe
FROM inc GROUP BY h3_cell ORDER BY incidents DESC, h3_cell;
