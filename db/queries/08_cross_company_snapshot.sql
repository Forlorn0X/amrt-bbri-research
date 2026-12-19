-- Q8: AMRT vs BBRI side by side for FY2025 (different units and bases, labelled).
WITH amrt AS (
    SELECT 'AMRT' AS company,
           ROUND(100.0 * MAX(CASE WHEN line_item = 'revenue_net' THEN value_idr_mn END)
                 / MAX(CASE WHEN line_item = 'revenue_net' AND fiscal_year = 2024 THEN value_idr_mn END) - 100, 1) AS growth_pct
    FROM fact_financials WHERE company_id = 1 AND fiscal_year IN (2024, 2025)
), bbri AS (
    SELECT 'BBRI' AS company,
           ROUND(100.0 * MAX(CASE WHEN line_item = 'gross_loans' THEN value_idr_mn END)
                 / MAX(CASE WHEN line_item = 'gross_loans' AND fiscal_year = 2024 THEN value_idr_mn END) - 100, 1) AS growth_pct
    FROM fact_financials WHERE company_id = 2 AND fiscal_year IN (2024, 2025)
), roe AS (
    -- AMRT's statements only carry total equity (incl. NCI); BBRI's page shows the
    -- bank-only reported ROE. Different bases are named, never blended.
    SELECT 'AMRT' AS company, ROUND(100.0 * (
        SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 AND fiscal_year = 2025 AND line_item = 'net_income_owners')
        / (SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 AND fiscal_year = 2025 AND line_item = 'total_equity'), 2) AS roe_pct,
        'consolidated, total equity (incl. NCI)' AS basis
    UNION ALL
    SELECT 'BBRI', (SELECT value_pct FROM fact_ratios WHERE company_id = 2 AND fiscal_year = 2025 AND ratio_code = 'roe_bank_only_bs'),
        'bank-only, as reported'
)
SELECT a.company, 'revenue (AMRT) / gross loans (BBRI) growth FY2025 %' AS metric, a.growth_pct AS value,
       'consolidated' AS basis
FROM amrt a
UNION ALL
SELECT b.company, 'gross loans growth FY2025 %', b.growth_pct, 'consolidated' FROM bbri b
UNION ALL
SELECT company, 'ROE FY2025 %', roe_pct, basis FROM roe
ORDER BY company, metric;
