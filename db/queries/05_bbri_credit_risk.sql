-- Q5: BBRI credit risk 2021-2025. NPL gross/net and coverage are the bank-only
-- ratios as printed in BRI Annual Report 2025 (basis = 'bank_only_reported');
-- cost of credit, provision growth and allowance/loans are derived here from
-- consolidated statement lines (provision / average gross loans). 2021 has no
-- prior year, so its cost-of-credit and growth cells are NULL by construction.
WITH f AS (
    SELECT fiscal_year,
           MAX(CASE WHEN line_item = 'provision_expense' THEN value_idr_mn END) AS prov,
           MAX(CASE WHEN line_item = 'gross_loans' THEN value_idr_mn END) AS loans,
           MAX(CASE WHEN line_item = 'loan_allowance' THEN value_idr_mn END) AS allow
    FROM fact_financials WHERE company_id = 2 GROUP BY fiscal_year
), r AS (
    SELECT fiscal_year,
           MAX(CASE WHEN ratio_code = 'npl_gross' THEN value_pct END) AS npl_gross,
           MAX(CASE WHEN ratio_code = 'npl_net' THEN value_pct END) AS npl_net,
           MAX(CASE WHEN ratio_code = 'npl_coverage' THEN value_pct END) AS npl_coverage
    FROM fact_ratios WHERE company_id = 2 AND basis = 'bank_only_reported' GROUP BY fiscal_year
)
SELECT f.fiscal_year,
       r.npl_gross, r.npl_net, r.npl_coverage,
       ROUND(100.0 * f.prov / ((f.loans + LAG(f.loans) OVER (ORDER BY f.fiscal_year)) / 2.0), 2) AS cost_of_credit_pct,
       ROUND(100.0 * f.prov / LAG(f.prov) OVER (ORDER BY f.fiscal_year) - 100, 2) AS provision_growth_pct,
       ROUND(100.0 * f.allow / f.loans, 2) AS allowance_to_loans_pct
FROM f LEFT JOIN r USING (fiscal_year)
ORDER BY f.fiscal_year;
