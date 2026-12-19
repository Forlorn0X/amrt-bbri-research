-- Q7: BBRI target dispersion, fundamental 12-month calls only, with an ordered
-- median via a window function and upside against the Rp3,180 close.
WITH price AS (SELECT 3180.0 AS p),
     t AS (
    SELECT broker, analyst, rating, target_idr, call_date, horizon,
           ROW_NUMBER() OVER (ORDER BY target_idr) AS rn,
           COUNT(*) OVER () AS n
    FROM fact_analyst_targets
    WHERE company_id = 2 AND is_fundamental = 1 AND horizon = '12m'
)
SELECT MIN(target_idr) AS min_target,
       ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN target_idr END), 1) AS median_target,
       MAX(target_idr) AS max_target,
       COUNT(*) AS n_calls,
       ROUND(100.0 * MIN(target_idr) / (SELECT p FROM price) - 100, 1) AS min_upside_pct,
       ROUND(100.0 * MAX(target_idr) / (SELECT p FROM price) - 100, 1) AS max_upside_pct
FROM t;
