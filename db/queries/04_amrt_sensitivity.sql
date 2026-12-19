-- Q4: AMRT WACC x g sensitivity grid (FIXED model Sensitivity sheet), shaped as a
-- clean pivot for Power BI: one row per WACC, one column per terminal growth rate.
--
-- The 18 cells are the FIXED model's base-grid fair value per share (Rp), as printed
-- in plan section 2.2. The centre cell (WACC 10.13%, g 4.0%) equals the DCF base of
-- 2,106.59; tests assert that and every other cell.
-- The price reference is read from SQL (the primary anchor in dim_price via
-- v_price_primary), never hard-coded here.
WITH grid (wacc_pct, g_pct, fv_idr) AS (
    VALUES (8.0, 3.5, 2917.32), (8.0, 4.0, 3225.45), (8.0, 4.5, 3621.62),
           (8.5, 3.5, 2625.54), (8.5, 4.0, 2867.53), (8.5, 4.5, 3170.02),
           (8.8, 3.5, 2476.94), (8.8, 4.0, 2688.61), (8.8, 4.5, 2949.51),
           (9.0, 3.5, 2386.89), (9.0, 4.0, 2581.28), (9.0, 4.5, 2818.86),
           (9.5, 3.5, 2188.09), (9.5, 4.0, 2347.13), (9.5, 4.5, 2537.99),
           (10.13, 3.5, 1980.37), (10.13, 4.0, 2106.59), (10.13, 4.5, 2255.22)
), price AS (
    SELECT price_idr, price_date
    FROM v_price_primary
    WHERE company_id = 1
)
SELECT g.wacc_pct,
       MAX(CASE WHEN g.g_pct = 3.5 THEN g.fv_idr END) AS fv_g3_5,
       MAX(CASE WHEN g.g_pct = 4.0 THEN g.fv_idr END) AS fv_g4_0,
       MAX(CASE WHEN g.g_pct = 4.5 THEN g.fv_idr END) AS fv_g4_5,
       p.price_idr                                     AS price_anchor_idr,
       p.price_date,
       -- 1 when the base-case cell (g = 4.0%) sits below the chosen anchor price.
       CASE WHEN MAX(CASE WHEN g.g_pct = 4.0 THEN g.fv_idr END) < p.price_idr
            THEN 1 ELSE 0 END                          AS base_case_below_price
FROM grid AS g
CROSS JOIN price AS p
GROUP BY g.wacc_pct, p.price_idr, p.price_date
ORDER BY g.wacc_pct;
