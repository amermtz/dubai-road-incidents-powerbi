-- Q1b School-run hours: 06:00-08:59 and 13:00-15:59.
-- Rates are incidents per hour slot, per day of each day type, so day types
-- with different numbers of days compare fairly.
-- The cleanest contrast is school days vs working weekdays in a school
-- holiday (same work traffic, no school traffic). That needs a school
-- holiday in the archive (winter break starts 2026-12-14); until then the
-- available contrast is school days vs weekends, which also differs in
-- work traffic, so read it as an upper bound on the school effect.

-- name: school_run_by_day_type
WITH n AS (SELECT day_type, COUNT(*) AS n_days FROM days GROUP BY day_type),
c AS (
    SELECT day_type,
           COUNT(*) FILTER (WHERE is_school_run_hour) AS school_run_incidents,
           COUNT(*) FILTER (WHERE NOT is_school_run_hour) AS other_incidents
    FROM inc GROUP BY day_type
)
SELECT n.day_type, n.n_days,
       COALESCE(c.school_run_incidents, 0) AS school_run_incidents,
       COALESCE(c.other_incidents, 0) AS other_incidents,
       ROUND(COALESCE(c.school_run_incidents, 0) / (n.n_days * 6.0), 2) AS school_run_per_hour,
       ROUND(COALESCE(c.other_incidents, 0) / (n.n_days * 18.0), 2) AS other_per_hour,
       ROUND((COALESCE(c.school_run_incidents, 0) / 6.0) / NULLIF(COALESCE(c.other_incidents, 0) / 18.0, 0), 3)
           AS school_run_vs_other_hours
FROM n LEFT JOIN c USING (day_type)
ORDER BY n.day_type;

-- name: school_run_contrast
-- Rate ratio of school-run-hour incidents: school days vs each other day type.
WITH n AS (SELECT day_type, COUNT(*) AS n_days FROM days GROUP BY day_type),
c AS (
    SELECT day_type, COUNT(*) AS k FROM inc WHERE is_school_run_hour GROUP BY day_type
),
r AS (SELECT n.day_type, n.n_days, COALESCE(c.k, 0) AS k FROM n LEFT JOIN c USING (day_type)),
s AS (SELECT * FROM r WHERE day_type = 'School day')
SELECT o.day_type AS compared_with,
       s.n_days AS school_days, o.n_days AS other_days,
       s.k AS school_day_incidents, o.k AS other_incidents,
       CASE WHEN s.k > 0 AND o.k > 0 THEN ROUND((s.k / s.n_days) / (o.k / o.n_days), 3) END AS rate_ratio,
       CASE WHEN s.k > 0 AND o.k > 0 THEN ROUND(exp(ln((s.k / s.n_days) / (o.k / o.n_days)) - 1.96 * sqrt(1.0 / s.k + 1.0 / o.k)), 3) END AS ci_low,
       CASE WHEN s.k > 0 AND o.k > 0 THEN ROUND(exp(ln((s.k / s.n_days) / (o.k / o.n_days)) + 1.96 * sqrt(1.0 / s.k + 1.0 / o.k)), 3) END AS ci_high
FROM s CROSS JOIN r o WHERE o.day_type <> 'School day'
ORDER BY compared_with;

-- name: school_run_morning_vs_afternoon
-- Morning (06-08) and afternoon (13-15) school-run windows, school days vs weekends.
WITH n AS (SELECT day_type, COUNT(*) AS n_days FROM days GROUP BY day_type)
SELECT CASE WHEN i.hour < 12 THEN 'Morning 06:00-08:59' ELSE 'Afternoon 13:00-15:59' END AS time_window,
       i.day_type, n.n_days,
       COUNT(*) AS incidents,
       ROUND(COUNT(*) / (n.n_days * 3.0), 2) AS per_hour
FROM inc i JOIN n USING (day_type)
WHERE i.is_school_run_hour
GROUP BY 1, i.day_type, n.n_days ORDER BY time_window DESC, i.day_type;
