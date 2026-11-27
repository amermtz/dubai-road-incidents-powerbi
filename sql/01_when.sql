-- Q1 WHEN do incidents cluster?
-- Every rate is per day of exposure: counts are divided by how many days of
-- that kind are in the analysis window (the `days` view also lists days with
-- zero incidents).

-- name: hour_by_weekday
-- Average incidents per hour slot, by weekday x hour (the heat-map).
WITH n_days AS (
    SELECT weekday_num, weekday, COUNT(*) AS n_days FROM days GROUP BY ALL
),
grid AS (
    SELECT d.weekday_num, d.weekday, d.n_days, h.hour
    FROM n_days d CROSS JOIN (SELECT range AS hour FROM range(24)) h
),
counts AS (
    SELECT weekday_num, hour, COUNT(*) AS incidents, SUM(is_crash::INT) AS crashes
    FROM inc GROUP BY ALL
)
SELECT g.weekday_num, g.weekday, g.hour, g.n_days,
       COALESCE(c.incidents, 0) AS incidents,
       COALESCE(c.crashes, 0) AS crashes,
       ROUND(COALESCE(c.incidents, 0) / g.n_days, 2) AS incidents_per_day,
       ROUND(COALESCE(c.crashes, 0) / g.n_days, 2) AS crashes_per_day
FROM grid g LEFT JOIN counts c ON c.weekday_num = g.weekday_num AND c.hour = g.hour
ORDER BY g.weekday_num, g.hour;

-- name: hourly_profile
SELECT hour,
       COUNT(*) AS incidents,
       SUM(is_crash::INT) AS crashes,
       ROUND(COUNT(*) / (SELECT COUNT(*) FROM days), 2) AS incidents_per_day,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_incidents
FROM inc GROUP BY hour ORDER BY hour;

-- name: weekday_profile
WITH n_days AS (SELECT weekday_num, weekday, COUNT(*) AS n_days FROM days GROUP BY ALL)
SELECT d.weekday_num, d.weekday, d.n_days,
       COUNT(i.incident_id) AS incidents,
       ROUND(COUNT(i.incident_id) / d.n_days, 1) AS incidents_per_day,
       ROUND(COALESCE(SUM(i.is_crash::INT), 0) / d.n_days, 1) AS crashes_per_day
FROM n_days d LEFT JOIN inc i ON i.weekday_num = d.weekday_num
GROUP BY d.weekday_num, d.weekday, d.n_days ORDER BY d.weekday_num;

-- name: daily_trend
SELECT d.date, d.weekday, d.day_type,
       COUNT(i.incident_id) AS incidents,
       COALESCE(SUM(i.is_crash::INT), 0) AS crashes
FROM days d LEFT JOIN inc i ON i.date = d.date
GROUP BY ALL ORDER BY d.date;

-- name: monthly_trend
-- Months with few complete days are listed with their day count: compare the
-- per-day rate, not the total.
SELECT strftime(d.date, '%Y-%m') AS month,
       COUNT(DISTINCT d.date) AS days_observed,
       COUNT(i.incident_id) AS incidents,
       ROUND(COUNT(i.incident_id) / COUNT(DISTINCT d.date), 1) AS incidents_per_day,
       ROUND(COALESCE(SUM(i.is_crash::INT), 0) / COUNT(DISTINCT d.date), 1) AS crashes_per_day
FROM days d LEFT JOIN inc i ON i.date = d.date
GROUP BY ALL ORDER BY month;

-- name: by_type_group
SELECT type_group,
       COUNT(*) AS incidents,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct,
       SUM((severity = 'Severe')::INT) AS severe
FROM inc GROUP BY ALL ORDER BY incidents DESC;

-- name: top_categories
SELECT category_en, type_group, severity, COUNT(*) AS incidents,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM inc GROUP BY ALL ORDER BY incidents DESC LIMIT 20;

-- name: peak_hours
-- Busiest and quietest hour of the average day.
WITH h AS (
    SELECT hour, COUNT(*) / (SELECT COUNT(*) FROM days) AS per_day FROM inc GROUP BY hour
)
SELECT
    (SELECT hour FROM h ORDER BY per_day DESC LIMIT 1) AS peak_hour,
    ROUND(MAX(per_day), 2) AS peak_per_day,
    (SELECT hour FROM h ORDER BY per_day ASC LIMIT 1) AS trough_hour,
    ROUND(MIN(per_day), 2) AS trough_per_day,
    ROUND(MAX(per_day) / MIN(per_day), 2) AS peak_to_trough_ratio,
    ROUND(100 * SUM(CASE WHEN hour BETWEEN 12 AND 20 THEN per_day END) / SUM(per_day), 1)
        AS pct_between_12_and_21h
FROM h;
