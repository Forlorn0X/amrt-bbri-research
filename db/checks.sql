-- Sanity gates for the research database. Any failing row is a build error.
-- Run with: python db/checks.py   (each row below must return ok=1)

-- 1. Row counts are what the manifest expects.
SELECT 'row_counts' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials) >= 250
            AND (SELECT COUNT(*) FROM fact_ratios) = 60 THEN 1 ELSE 0 END AS ok;

-- 2. AMRT 2025 revenue equals the audited figure the plan verified.
SELECT 'amrt_2025_revenue' AS check_name,
       CASE WHEN (SELECT value_idr_mn FROM fact_financials
                  WHERE company_id=1 AND fiscal_year=2025 AND line_item='revenue_net') = 126737251
            THEN 1 ELSE 0 END AS ok;

-- 3. BBRI 2021 NII equals the audited figure.
SELECT 'bbri_2021_nii' AS check_name,
       CASE WHEN (SELECT value_idr_mn FROM fact_financials
                  WHERE company_id=2 AND fiscal_year=2021 AND line_item='nii') = 114094429
            THEN 1 ELSE 0 END AS ok;

-- 4. BBRI 2025 total assets and attributable net income.
SELECT 'bbri_2025_totals' AS check_name,
       CASE WHEN (SELECT value_idr_mn FROM fact_financials
                  WHERE company_id=2 AND fiscal_year=2025 AND line_item='total_assets') = 2135371105
             AND (SELECT value_idr_mn FROM fact_financials
                  WHERE company_id=2 AND fiscal_year=2025 AND line_item='net_income_owners') = 56652384
            THEN 1 ELSE 0 END AS ok;

-- 5. BBRI balance-sheet identity A - L - E = 0, if liabilities are loaded;
--    otherwise equity attributable + NCI = total equity.
SELECT 'bbri_equity_identity' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id=2 AND line_item='total_equity'
                    AND ABS(value_idr_mn - (
                       SELECT value_idr_mn FROM fact_financials f2
                       WHERE f2.company_id=2 AND f2.fiscal_year=fact_financials.fiscal_year
                         AND f2.line_item='total_equity_owners'
                         AND f2.scenario='actual'
                       ) - (
                       SELECT value_idr_mn FROM fact_financials f3
                       WHERE f3.company_id=2 AND f3.fiscal_year=fact_financials.fiscal_year
                         AND f3.line_item='nci' AND f3.scenario='actual'
                       )) < 1) = 5
            THEN 1 ELSE 0 END AS ok;

-- 6. No stale AMRT valuation vintage leaked in.
SELECT 'no_stale_vintage' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_valuation
                  WHERE value_per_share_idr IN (1933.0, 1911.0)) = 0 THEN 1 ELSE 0 END AS ok;

-- 7. Every actual-year fact has a source.
SELECT 'sources_not_null' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials WHERE source_id IS NULL) = 0 THEN 1 ELSE 0 END AS ok;

-- 8. Exactly one primary price anchor per company.
SELECT 'one_primary_anchor' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM (SELECT company_id FROM fact_valuation
                                        WHERE is_primary=1 GROUP BY company_id HAVING COUNT(*) = 1)) = 1
            THEN 1 ELSE 0 END AS ok;

-- 8b. AMRT cell mapping: 2025 capex, D&A and operating cash flow from the plan.
SELECT 'amrt_cf_mapping' AS check_name,
       CASE WHEN (SELECT value_idr_mn FROM fact_financials WHERE company_id=1 AND fiscal_year=2025 AND line_item='capex') = 2555332
             AND (SELECT value_idr_mn FROM fact_financials WHERE company_id=1 AND fiscal_year=2025 AND line_item='da') = 4501264
             AND (SELECT value_idr_mn FROM fact_financials WHERE company_id=1 AND fiscal_year=2025 AND line_item='operating_cash_flow') = 7674891
            THEN 1 ELSE 0 END AS ok;

-- 8c. AMRT balance-sheet identity A - L - E = 0 for every year.
SELECT 'amrt_bs_identity' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials a
                  JOIN fact_financials l ON l.company_id=a.company_id AND l.fiscal_year=a.fiscal_year AND l.line_item='total_liabilities'
                  JOIN fact_financials e ON e.company_id=a.company_id AND e.fiscal_year=a.fiscal_year AND e.line_item='total_equity'
                  WHERE a.company_id=1 AND a.line_item='total_assets'
                    AND ABS(a.value_idr_mn - l.value_idr_mn - e.value_idr_mn) >= 1) = 0
            THEN 1 ELSE 0 END AS ok;

-- 8d. AMRT ROE 2025 on total equity equals the plan's 17.60%.
SELECT 'amrt_roe_total_equity' AS check_name,
       CASE WHEN (SELECT ROUND(100.0 * ni.value_idr_mn / eq.value_idr_mn, 2)
                  FROM fact_financials ni, fact_financials eq
                  WHERE ni.company_id=1 AND ni.fiscal_year=2025 AND ni.line_item='net_income_owners'
                    AND eq.company_id=1 AND eq.fiscal_year=2025 AND eq.line_item='total_equity') = 17.6
            THEN 1 ELSE 0 END AS ok;

-- 9. Forecast rows exist only for AMRT and only after 2025.
SELECT 'forecast_scope' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials WHERE is_forecast=1 AND (company_id<>1 OR fiscal_year<=2025)) = 0
            THEN 1 ELSE 0 END AS ok;
