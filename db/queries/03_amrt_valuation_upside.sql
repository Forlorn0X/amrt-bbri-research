-- Q3: AMRT valuation upside against the primary price anchor, with terminal-value
-- share of EV from the DCF build (PV TV 64.94 of EV 84.59 for base).
WITH ev AS (SELECT 84.59 AS ev_tn, 64.94 AS pv_tv_tn, 10.13 AS wacc_pct)
SELECT v.valuation_date,
       v.method,
       v.value_per_share_idr,
       v.price_anchor_idr,
       v.price_date,
       ROUND(100.0 * (v.value_per_share_idr / v.price_anchor_idr - 1), 1) AS upside_pct,
       v.is_primary,
       ROUND(100.0 * ev.pv_tv_tn / ev.ev_tn, 1) AS terminal_value_share_of_ev_pct,
       ev.wacc_pct
FROM fact_valuation v CROSS JOIN ev
WHERE v.company_id = 1
ORDER BY v.valuation_date, v.value_per_share_idr DESC;
