-- Q7: BBRI target-price dispersion: what do fundamental 12-month analysts think,
-- and how far are the lowest and highest calls from the latest close?
--
-- Scope is explicit: company 2 (BBRI), is_fundamental = 1, horizon = '12m'.
-- That is 8 rows: Yuanta 4,900; Indo Premier 4,600; BNI Sekuritas 4,500;
-- CGS-CIMB 4,100; KB Valbury 4,010; Ivan Ng 4,000; S&P Global consensus 3,786;
-- Bloomberg consensus 3,659. Excluded on purpose:
--   JPMorgan 3,400  -> horizon 'Jun-2027', not 12 months
--   Bareksa  3,550  -> technical quick-trade call, is_fundamental = 0
-- The ordered median of those 8 calls is (4,010 + 4,100) / 2 = Rp4,055, not
-- Rp4,100 (which only appears if the lowest call, Bloomberg 3,659, is dropped).
--
-- Price source, in order:
--   1. v_price_primary (dim_price.is_primary = 1) for company 2, when one is loaded.
--   2. Otherwise the dated Rp3,180 close of 22 Sep 2026 from the secondary market
--      snapshot (dim_source id 4, BBRI README.md), labelled as such. No BBRI row
--      exists in dim_price yet; the fallback keeps this query usable and makes
--      the gap visible until Forge/ETL loads a primary BBRI price.
-- Upside is computed in SQL as target / price - 1, never stored.
--
-- Median via a window function: for n rows, take the average of rows at positions
-- (n+1)/2 and (n+2)/2; for odd n both positions are the same row.
WITH snapshot (company_id, price_idr, price_date, price_basis) AS (
    VALUES (2, 3180.0, '2026-09-22',
            'secondary market snapshot (BBRI README.md); not an audited price')
), anchor AS (
    SELECT p.company_id,
           p.price_idr,
           p.price_date,
           'primary anchor in dim_price (source ' || p.source_id || ')' AS price_basis
    FROM v_price_primary AS p
    WHERE p.company_id = 2
    UNION ALL
    SELECT s.company_id, s.price_idr, s.price_date, s.price_basis
    FROM snapshot AS s
    WHERE s.company_id = 2
      AND NOT EXISTS (SELECT 1 FROM v_price_primary AS p WHERE p.company_id = 2)
), calls AS (
    SELECT target_idr,
           ROW_NUMBER() OVER (ORDER BY target_idr, target_id) AS rn,
           COUNT(*) OVER () AS n
    FROM fact_analyst_targets
    WHERE company_id = 2
      AND is_fundamental = 1
      AND horizon = '12m'
)
SELECT a.price_idr,
       a.price_date,
       a.price_basis,
       MIN(c.target_idr) AS min_target_idr,
       ROUND(AVG(CASE WHEN c.rn IN ((c.n + 1) / 2, (c.n + 2) / 2)
                      THEN c.target_idr END), 1) AS median_target_idr,
       MAX(c.target_idr) AS max_target_idr,
       COUNT(*) AS n_calls,
       ROUND(100.0 * (MIN(c.target_idr) / a.price_idr - 1), 1) AS min_upside_pct,
       ROUND(100.0 * (MAX(c.target_idr) / a.price_idr - 1), 1) AS max_upside_pct
FROM calls AS c
CROSS JOIN anchor AS a
GROUP BY a.price_idr, a.price_date, a.price_basis;
