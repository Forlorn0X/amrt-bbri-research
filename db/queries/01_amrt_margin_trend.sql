-- Q1: AMRT EBIT margin 2021A-2030E, actual vs forecast, with YoY revenue growth.
-- Rows: one per fiscal_year (5 actual + 5 forecast, is_forecast flags which).
-- Revenue is shown in IDR trillion; margin and growth are percent.
SELECT fiscal_year,
       ROUND(SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END) / 1e6, 1) AS revenue_idr_tn,
       ROUND(100.0 * SUM(CASE WHEN line_item = 'ebit' THEN value_idr_mn END)
             / SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END), 2) AS ebit_margin_pct,
       MAX(CASE WHEN line_item = 'revenue_net' THEN is_forecast END) AS is_forecast,
       ROUND(100.0 * (SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END)
             / LAG(SUM(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END))
               OVER (ORDER BY fiscal_year) - 1), 2) AS revenue_growth_pct
FROM fact_financials
WHERE company_id = 1
GROUP BY fiscal_year
ORDER BY fiscal_year;
