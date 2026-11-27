-- Q3 Is there a spike in the hour before iftar during Ramadan?
--
-- Test window: the 60 minutes before Maghrib (iftar) on each Ramadan day.
-- Comparison: the SAME clock-time window on non-Ramadan days within 28 days
-- before or after Ramadan (public holidays and the 3 days after Ramadan, i.e.
-- Eid, excluded). Each comparison day borrows the window of its nearest
-- Ramadan day, so clock times match exactly.
-- Rate = incidents per window-hour. Rate ratio with 95% CI (Poisson, log scale).
-- A second estimate (ratio of ratios) divides by the same comparison for the
-- rest of the day, which removes any Ramadan-wide shift in incident levels.
-- Until the archive covers a Ramadan the counts are zero and the status says so.

-- name: iftar_rate_ratio
WITH rp AS (
    SELECT CAST("start" AS DATE) AS r_start, CAST("end" AS DATE) AS r_end FROM ramadan
),
ram_days AS (
    SELECT d.date, d.date AS matched_date FROM days d WHERE d.is_ramadan
),
cmp_days AS (
    SELECT d.date,
           CASE WHEN d.date < rp.r_start THEN rp.r_start ELSE rp.r_end END AS matched_date
    FROM days d JOIN rp
      ON (d.date BETWEEN rp.r_start - INTERVAL 28 DAY AND rp.r_start - INTERVAL 1 DAY)
      OR (d.date BETWEEN rp.r_end + INTERVAL 4 DAY AND rp.r_end + INTERVAL 31 DAY)
    WHERE NOT d.is_ramadan AND NOT d.is_public_holiday
),
all_days AS (
    SELECT 'ramadan' AS grp, * FROM ram_days
    UNION ALL
    SELECT 'comparison' AS grp, * FROM cmp_days
),
windows AS (
    SELECT a.grp, a.date,
           CAST(split_part(m.maghrib, ':', 1) AS INT) * 60
             + CAST(split_part(m.maghrib, ':', 2) AS INT) AS w_end
    FROM all_days a JOIN maghrib m ON m.date = a.matched_date
),
counts AS (
    SELECT w.grp, w.date,
           COUNT(i.incident_id) FILTER (WHERE i.time_minute >= w.w_end - 60 AND i.time_minute < w.w_end) AS n_win,
           COUNT(i.incident_id) FILTER (WHERE NOT (i.time_minute >= w.w_end - 60 AND i.time_minute < w.w_end)) AS n_rest
    FROM windows w LEFT JOIN inc i ON i.date = w.date
    GROUP BY ALL
),
g AS (
    SELECT
        COUNT(*) FILTER (WHERE grp = 'ramadan') AS ramadan_days,
        COUNT(*) FILTER (WHERE grp = 'comparison') AS comparison_days,
        COALESCE(SUM(n_win) FILTER (WHERE grp = 'ramadan'), 0) AS a,
        COALESCE(SUM(n_win) FILTER (WHERE grp = 'comparison'), 0) AS b,
        COALESCE(SUM(n_rest) FILTER (WHERE grp = 'ramadan'), 0) AS c,
        COALESCE(SUM(n_rest) FILTER (WHERE grp = 'comparison'), 0) AS d
    FROM counts
)
SELECT ramadan_days, comparison_days,
       a AS ramadan_pre_iftar_incidents,
       b AS comparison_same_window_incidents,
       ROUND(a / NULLIF(ramadan_days, 0), 3) AS ramadan_rate_per_hour,
       ROUND(b / NULLIF(comparison_days, 0), 3) AS comparison_rate_per_hour,
       CASE WHEN a > 0 AND b > 0 THEN ROUND((a / ramadan_days) / (b / comparison_days), 3) END AS rate_ratio,
       CASE WHEN a > 0 AND b > 0 THEN ROUND(exp(ln((a / ramadan_days) / (b / comparison_days)) - 1.96 * sqrt(1.0 / a + 1.0 / b)), 3) END AS rr_ci_low,
       CASE WHEN a > 0 AND b > 0 THEN ROUND(exp(ln((a / ramadan_days) / (b / comparison_days)) + 1.96 * sqrt(1.0 / a + 1.0 / b)), 3) END AS rr_ci_high,
       CASE WHEN LEAST(a, b, c, d) > 0 THEN ROUND((a / b) / (c / d), 3) END AS ratio_of_ratios,
       CASE WHEN LEAST(a, b, c, d) > 0 THEN ROUND(exp(ln((a / b) / (c / d)) - 1.96 * sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)), 3) END AS ror_ci_low,
       CASE WHEN LEAST(a, b, c, d) > 0 THEN ROUND(exp(ln((a / b) / (c / d)) + 1.96 * sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)), 3) END AS ror_ci_high,
       CASE
           WHEN ramadan_days = 0 THEN 'not estimable: no Ramadan days in the archive yet (next Ramadan starts about 2027-02-08)'
           WHEN comparison_days = 0 THEN 'not estimable: no comparison days in the archive'
           WHEN ramadan_days < 20 OR comparison_days < 20 THEN 'preliminary: fewer than 20 days in a group'
           ELSE 'estimated'
       END AS status
FROM g;

-- name: sunset_hour_baseline
-- Available now: on ordinary (non-Ramadan) days, how busy is the hour before
-- Maghrib compared with the average hour of the same days?
WITH w AS (
    SELECT d.date,
           CAST(split_part(m.maghrib, ':', 1) AS INT) * 60
             + CAST(split_part(m.maghrib, ':', 2) AS INT) AS w_end
    FROM days d JOIN maghrib m ON m.date = d.date
    WHERE NOT d.is_ramadan
),
c AS (
    SELECT w.date,
           COUNT(i.incident_id) FILTER (WHERE i.time_minute >= w.w_end - 60 AND i.time_minute < w.w_end) AS n_win,
           COUNT(i.incident_id) AS n_day
    FROM w LEFT JOIN inc i ON i.date = w.date GROUP BY ALL
)
SELECT COUNT(*) AS days,
       SUM(n_win) AS pre_maghrib_incidents,
       ROUND(SUM(n_win) / COUNT(*), 2) AS pre_maghrib_per_hour,
       ROUND(SUM(n_day) / COUNT(*) / 24.0, 2) AS average_per_hour,
       ROUND((SUM(n_win) / COUNT(*)) / (SUM(n_day) / COUNT(*) / 24.0), 3) AS pre_maghrib_vs_average
FROM c;
