-- Q4: AMRT WACC x g sensitivity grid (from the FIXED model Sensitivity sheet),
-- pivoted to one row per WACC with a flag when a cell is below the price.
WITH grid (wacc_pct, g_pct, fv_idr) AS (
    VALUES (8.0, 3.5, 2917.32), (8.0, 4.0, 3225.45), (8.0, 4.5, 3621.62),
           (8.5, 3.5, 2625.54), (8.5, 4.0, 2867.53), (8.5, 4.5, 3170.02),
           (8.8, 3.5, 2476.94), (8.8, 4.0, 2688.61), (8.8, 4.5, 2949.51),
           (9.0, 3.5, 2386.89), (9.0, 4.0, 2581.28), (9.0, 4.5, 2818.86),
           (9.5, 3.5, 2188.09), (9.5, 4.0, 2347.13), (9.5, 4.5, 2537.99),
           (10.13, 3.5, 1980.37), (10.13, 4.0, 2106.59), (10.13, 4.5, 2255.22)
), price AS (SELECT price_anchor_idr AS p FROM fact_valuation WHERE is_primary = 1)
SELECT wacc_pct,
       MAX(CASE WHEN g_pct = 3.5 THEN fv_idr END) AS g_35,
       MAX(CASE WHEN g_pct = 4.0 THEN fv_idr END) AS g_40,
       MAX(CASE WHEN g_pct = 4.5 THEN fv_idr END) AS g_45,
       MAX(CASE WHEN g_pct = 4.0 THEN CASE WHEN fv_idr < (SELECT p FROM price) THEN 'below price' ELSE 'above price' END END) AS base_cell_flag
FROM grid
GROUP BY wacc_pct
ORDER BY wacc_pct;
