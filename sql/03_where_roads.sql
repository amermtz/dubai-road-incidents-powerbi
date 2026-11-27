-- Q2b WHERE: named major roads, ranked by incidents PER KM.
-- Raw counts favour long roads, so the ranking divides by the road's total
-- length in OSM. Very short roads give unstable rates, so a road needs at
-- least 2 km of length and 10 incidents to be ranked.

-- name: top20_roads_per_km
WITH r AS (
    SELECT major_road_name AS road, ANY_VALUE(major_road_name_en) AS road_en,
           ANY_VALUE(major_road_km) AS road_km,
           COUNT(*) AS incidents, SUM(is_crash::INT) AS crashes,
           SUM((severity = 'Severe')::INT) AS severe,
           mode(major_road_type) AS road_type
    FROM inc WHERE major_road_name IS NOT NULL GROUP BY major_road_name
)
SELECT ROW_NUMBER() OVER (ORDER BY incidents / road_km DESC, road) AS rank,
       road_en, road, road_type, ROUND(road_km, 2) AS road_km, incidents, crashes, severe,
       ROUND(incidents / road_km, 2) AS incidents_per_km,
       -- 95% CI for a Poisson count (Byar's approximation), divided by length
       ROUND(incidents * pow(1 - 1 / (9.0 * incidents) - 1.96 / (3 * sqrt(incidents)), 3) / road_km, 2)
           AS per_km_ci_low,
       ROUND((incidents + 1) * pow(1 - 1 / (9.0 * (incidents + 1)) + 1.96 / (3 * sqrt(incidents + 1)), 3) / road_km, 2)
           AS per_km_ci_high,
       ROUND(crashes / road_km, 2) AS crashes_per_km,
       ROUND(incidents / road_km / (SELECT COUNT(*) FROM days) * 30, 2) AS incidents_per_km_per_30d
FROM r WHERE road_km >= 2 AND incidents >= 10
ORDER BY rank LIMIT 20;

-- name: top20_roads_by_count
WITH r AS (
    SELECT major_road_name AS road, ANY_VALUE(major_road_name_en) AS road_en,
           ANY_VALUE(major_road_km) AS road_km,
           COUNT(*) AS incidents, SUM(is_crash::INT) AS crashes
    FROM inc WHERE major_road_name IS NOT NULL GROUP BY major_road_name
)
SELECT ROW_NUMBER() OVER (ORDER BY incidents DESC, road) AS rank,
       road_en, road, ROUND(road_km, 2) AS road_km, incidents, crashes,
       ROUND(incidents / road_km, 2) AS incidents_per_km
FROM r ORDER BY rank LIMIT 20;

-- name: road_match_summary
SELECT COUNT(*) AS incidents,
       SUM((major_road_name IS NOT NULL)::INT) AS on_named_major_road,
       ROUND(100 * AVG((major_road_name IS NOT NULL)::INT), 1) AS pct_on_named_major_road,
       ROUND(100 * AVG((major_road_segment_id IS NOT NULL)::INT), 1) AS pct_within_150m_of_major_road,
       ROUND(100 * AVG((road_segment_id IS NOT NULL)::INT), 1) AS pct_within_100m_of_any_road
FROM inc;
