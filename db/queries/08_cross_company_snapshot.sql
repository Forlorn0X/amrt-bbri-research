-- Q8: AMRT vs BBRI side by side for FY2025. The two issuers report different
-- things, so every row names its metric, its unit (%) and its basis; bases are
-- labelled and never blended. Actual FY2025 only (is_forecast = 0).
--   AMRT: consolidated statements, revenue growth and ROE on total equity (incl. NCI).
--   BBRI: consolidated gross loans growth; ROE is the bank-only ratio as reported
--         in BRI Annual Report 2025 (2024 comparatives restated).
WITH amrt AS (
    SELECT 'AMRT' AS company,
           ROUND(100.0 * max(CASE WHEN line_item = 'revenue_net' AND period_id = '2025FY' THEN value_idr_mn END)
                 / max(CASE WHEN line_item = 'revenue_net' AND period_id = '2024FY' THEN value_idr_mn END) - 100, 1) AS growth_pct
    FROM fact_financials
    WHERE company_id = 1 AND is_forecast = 0 AND period_id IN ('2024FY', '2025FY')
), bbri AS (
    SELECT 'BBRI' AS company,
           ROUND(100.0 * max(CASE WHEN line_item = 'gross_loans' AND period_id = '2025FY' THEN value_idr_mn END)
                 / max(CASE WHEN line_item = 'gross_loans' AND period_id = '2024FY' THEN value_idr_mn END) - 100, 1) AS growth_pct
    FROM fact_financials
    WHERE company_id = 2 AND period_id IN ('2024FY', '2025FY')
), roe AS (
    -- AMRT's loaded statements carry total equity (incl. NCI), so its ROE here is
    -- 3,410,889 / 19,382,897 = 17.60%. The plan's 18.93% uses attributable equity
    -- from a different source and is not attributed to the model.
    SELECT 'AMRT' AS company,
           ROUND(100.0 * (SELECT value_idr_mn FROM fact_financials
                          WHERE company_id = 1 AND period_id = '2025FY'
                            AND line_item = 'net_income_owners' AND scenario = 'actual')
                      / (SELECT value_idr_mn FROM fact_financials
                          WHERE company_id = 1 AND period_id = '2025FY'
                            AND line_item = 'total_equity' AND scenario = 'actual'), 2) AS roe_pct,
           'consolidated, total equity (incl. NCI)' AS basis
    UNION ALL
    SELECT 'BBRI',
           (SELECT value_pct FROM fact_ratios
             WHERE company_id = 2 AND period_id = '2025FY'
               AND ratio_code = 'roe_bank_only_bs' AND basis = 'bank_only_reported'),
           'bank-only, as reported'
)
SELECT a.company, 'revenue growth FY2025 %' AS metric, a.growth_pct AS value, 'consolidated' AS basis
FROM amrt AS a
UNION ALL
SELECT b.company, 'gross loans growth FY2025 %', b.growth_pct, 'consolidated' FROM bbri AS b
UNION ALL
SELECT company, 'ROE FY2025 %', roe_pct, basis FROM roe
ORDER BY company, metric;
