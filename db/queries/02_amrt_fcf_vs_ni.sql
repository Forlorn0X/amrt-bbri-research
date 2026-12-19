-- Q2: AMRT does forecast profit turn into cash? Operating cash flow vs total net
-- income, plus capex and D&A intensity, 2021A-2030E (is_forecast flags 2026E+).
-- All amounts IDR trillion; ratios in x or percent.
SELECT fiscal_year,
       ROUND(SUM(CASE WHEN line_item = 'operating_cash_flow' THEN value_idr_mn END) / 1e6, 1) AS ocf_idr_tn,
       ROUND(SUM(CASE WHEN line_item = 'net_income_total' THEN value_idr_mn END) / 1e6, 1) AS net_income_idr_tn,
       ROUND(SUM(CASE WHEN line_item = 'operating_cash_flow' THEN value_idr_mn END)
             / SUM(CASE WHEN line_item = 'net_income_total' THEN value_idr_mn END), 2) AS ocf_to_ni_x,
       ROUND(100.0 * SUM(CASE WHEN line_item = 'capex' THEN value_idr_mn END)
             / SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END), 2) AS capex_pct_rev,
       ROUND(100.0 * SUM(CASE WHEN line_item = 'da' THEN value_idr_mn END)
             / SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END), 2) AS da_pct_rev
FROM fact_financials
WHERE company_id = 1
GROUP BY fiscal_year
ORDER BY fiscal_year;
