-- Headline KPIs. These five numbers must appear in the Power BI report with
-- exactly these values (tests/test_reconciliation.py and
-- report/kpi_reconciliation.csv). Each one has a matching DAX measure in
-- powerbi/measures.dax.

-- name: headline
WITH hex AS (
    SELECT h3_cell, COUNT(*) AS n FROM inc GROUP BY h3_cell
),
top10 AS (
    SELECT SUM(n) AS n FROM (SELECT n FROM hex ORDER BY n DESC, h3_cell LIMIT 10)
),
roads AS (
    SELECT major_road_name, ANY_VALUE(major_road_name_en) AS road_en,
           COUNT(*) / ANY_VALUE(major_road_km) AS per_km, COUNT(*) AS n,
           ANY_VALUE(major_road_km) AS km
    FROM inc WHERE major_road_name IS NOT NULL GROUP BY major_road_name
    HAVING ANY_VALUE(major_road_km) >= 2 AND COUNT(*) >= 10
)
SELECT
    (SELECT COUNT(*) FROM inc) AS total_incidents,
    ROUND((SELECT COUNT(*) FROM inc) / (SELECT COUNT(*) FROM days), 1) AS incidents_per_day,
    ROUND(100.0 * (SELECT SUM(is_crash::INT) FROM inc) / (SELECT COUNT(*) FROM inc), 1) AS crash_share_pct,
    ROUND(100.0 * (SELECT n FROM top10) / (SELECT COUNT(*) FROM inc), 1) AS top10_hex_share_pct,
    (SELECT major_road_name FROM roads ORDER BY per_km DESC, major_road_name LIMIT 1) AS top_road_per_km,
    (SELECT road_en FROM roads ORDER BY per_km DESC, major_road_name LIMIT 1) AS top_road_per_km_en,
    ROUND((SELECT MAX(per_km) FROM roads), 2) AS top_road_incidents_per_km,
    (SELECT COUNT(*) FROM days) AS analysis_days,
    (SELECT MIN(date) FROM days) AS first_day,
    (SELECT MAX(date) FROM days) AS last_day;
