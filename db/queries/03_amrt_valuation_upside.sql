-- Q3: What is each AMRT valuation method worth against the chosen price anchor,
-- and how much of the DCF value rests on the terminal assumption?
--
-- Price anchor: v_valuation_priced joins fact_valuation to v_price_primary
-- (dim_price.is_primary = 1: Rp1,315 on 2026-09-07, the user's chosen anchor).
-- The second snapshot, Rp1,300 on 2026-09-15, stays in dim_price but is not used here.
-- Upside is computed in SQL as value / price - 1 inside v_valuation_priced; it is
-- never stored as a fetched percentage.
--
-- Terminal-value share of EV comes from the FIXED model's DCF build (plan section 2.2):
--   base: PV FCFF 19.65 + PV TV 64.94 = EV 84.59 tn, so 64.94 / 84.59 = 76.8%
--   bull: 77.3%   bear: 71.0%   (printed in the plan)
-- relative and target_5050 are not DCF outputs, so their terminal-value share is NULL.
-- WACC 10.13% is the DCF discount rate from the plan; it is shown for DCF rows only.
WITH tv_share (method, terminal_value_share_of_ev_pct) AS (
    VALUES ('dcf_base', ROUND(100.0 * 64.94 / (19.65 + 64.94), 1)),
           ('dcf_bull', 77.3),
           ('dcf_bear', 71.0)
)
SELECT p.method,
       p.as_of_date                AS valuation_date,
       p.value_per_share_idr,
       p.price_idr                 AS price_anchor_idr,
       p.price_date,                              -- explicit date of the anchor price
       p.upside_pct,                              -- 100 * (value / price - 1), computed in SQL
       tv.terminal_value_share_of_ev_pct,
       CASE WHEN p.method LIKE 'dcf_%' THEN 10.13 END AS wacc_pct
FROM v_valuation_priced AS p
LEFT JOIN tv_share AS tv USING (method)
WHERE p.company_id = 1
ORDER BY p.value_per_share_idr DESC;
