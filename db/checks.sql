-- Sanity gates for the research database (schema v2). Any failing row is a build error.
-- Run with: python db/checks.py   (each row below must return ok=1)
-- Numbers are compared with a small tolerance where a value is a float read from
-- the workbook. Every gate is one SELECT that returns (check_name, ok).

-- 1. Row counts match the committed source set exactly (schema v2 shape).
SELECT 'row_counts' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM dim_company) = 2
             AND (SELECT COUNT(*) FROM dim_period) = 10
             AND (SELECT COUNT(*) FROM dim_source) = 4
             AND (SELECT COUNT(*) FROM dim_price) = 2
             AND (SELECT COUNT(*) FROM fact_financials) = 250
             AND (SELECT COUNT(*) FROM fact_ratios) = 60
             AND (SELECT COUNT(*) FROM fact_valuation) = 5
             AND (SELECT COUNT(*) FROM fact_analyst_targets) = 10
            THEN 1 ELSE 0 END AS ok;

-- 2. AMRT FY2025 net revenue equals the audited figure (plan section 2.1).
SELECT 'amrt_2025_revenue' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 1 AND period_id = '2025FY' AND line_item = 'revenue_net'
                    AND ABS(value_idr_mn - 126737251) < 0.5) = 1
            THEN 1 ELSE 0 END AS ok;

-- 3. BBRI FY2021 NII equals the audited figure.
SELECT 'bbri_2021_nii' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 2 AND period_id = '2021FY' AND line_item = 'nii'
                    AND ABS(value_idr_mn - 114094429) < 0.5) = 1
            THEN 1 ELSE 0 END AS ok;

-- 4. BBRI FY2025 total assets and attributable net income (annual report series).
SELECT 'bbri_2025_totals' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 2 AND period_id = '2025FY' AND line_item = 'total_assets'
                    AND ABS(value_idr_mn - 2135371105) < 0.5) = 1
             AND (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 2 AND period_id = '2025FY' AND line_item = 'net_income_owners'
                    AND ABS(value_idr_mn - 56652384) < 0.5) = 1
            THEN 1 ELSE 0 END AS ok;

-- 5. BBRI balance-sheet identity: attributable equity + NCI = total equity, all 5 years.
--    (Consolidated total liabilities are not loaded for BBRI, so this is the checkable form.)
SELECT 'bbri_equity_identity' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials eq
                  WHERE eq.company_id = 2 AND eq.line_item = 'total_equity'
                    AND ABS(eq.value_idr_mn - (
                           SELECT o.value_idr_mn FROM fact_financials o
                           WHERE o.company_id = 2 AND o.period_id = eq.period_id
                             AND o.line_item = 'total_equity_owners' AND o.scenario = 'actual')
                         - (
                           SELECT n.value_idr_mn FROM fact_financials n
                           WHERE n.company_id = 2 AND n.period_id = eq.period_id
                             AND n.line_item = 'nci' AND n.scenario = 'actual')) < 1) = 5
            THEN 1 ELSE 0 END AS ok;

-- 6. No stale AMRT vintage leaked in: Rp1,933 and Rp1,911 per share, or EV Rp77.45T
--    (77,450,000 IDR mn). None may appear in valuations or in any financial fact.
SELECT 'no_stale_vintage' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_valuation
                  WHERE ABS(value_per_share_idr - 1933.0) < 0.01
                     OR ABS(value_per_share_idr - 1911.0) < 0.01) = 0
             AND (SELECT COUNT(*) FROM fact_financials
                  WHERE ABS(value_idr_mn - 77450000.0) < 1) = 0
            THEN 1 ELSE 0 END AS ok;

-- 7. Every fact and price row carries a source.
SELECT 'sources_not_null' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials WHERE source_id IS NULL)
               + (SELECT COUNT(*) FROM fact_ratios WHERE source_id IS NULL)
               + (SELECT COUNT(*) FROM fact_valuation WHERE source_id IS NULL)
               + (SELECT COUNT(*) FROM fact_analyst_targets WHERE source_id IS NULL)
               + (SELECT COUNT(*) FROM dim_price WHERE source_id IS NULL) = 0
            THEN 1 ELSE 0 END AS ok;

-- 8. Exactly one primary price anchor per company that has any price stored, and at
--    least one price exists. v2: price lives in dim_price, not fact_valuation.
SELECT 'one_primary_anchor' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM dim_price) > 0
             AND (SELECT COUNT(*) FROM dim_price
                  WHERE is_primary NOT IN (0, 1)) = 0
             AND (SELECT COUNT(*) FROM (
                    SELECT company_id FROM dim_price
                    GROUP BY company_id HAVING SUM(is_primary) <> 1)) = 0
            THEN 1 ELSE 0 END AS ok;

-- 8b. AMRT cell mapping: FY2025 capex, D&A and operating cash flow from the FIXED model.
SELECT 'amrt_cf_mapping' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials WHERE company_id = 1 AND period_id = '2025FY' AND line_item = 'capex'
                    AND ABS(value_idr_mn - 2555332) < 0.5) = 1
             AND (SELECT COUNT(*) FROM fact_financials WHERE company_id = 1 AND period_id = '2025FY' AND line_item = 'da'
                    AND ABS(value_idr_mn - 4501264) < 0.5) = 1
             AND (SELECT COUNT(*) FROM fact_financials WHERE company_id = 1 AND period_id = '2025FY' AND line_item = 'operating_cash_flow'
                    AND ABS(value_idr_mn - 7674891) < 0.5) = 1
            THEN 1 ELSE 0 END AS ok;

-- 8c. AMRT balance-sheet identity A - L - E = 0 for every loaded year (10 periods),
--     with no period missing any of the three lines.
SELECT 'amrt_bs_identity' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials a
                  JOIN fact_financials l ON l.company_id = a.company_id AND l.period_id = a.period_id
                        AND l.line_item = 'total_liabilities'
                  JOIN fact_financials e ON e.company_id = a.company_id AND e.period_id = a.period_id
                        AND e.line_item = 'total_equity'
                  WHERE a.company_id = 1 AND a.line_item = 'total_assets') = 10
             AND (SELECT COUNT(*) FROM fact_financials a
                  JOIN fact_financials l ON l.company_id = a.company_id AND l.period_id = a.period_id
                        AND l.line_item = 'total_liabilities'
                  JOIN fact_financials e ON e.company_id = a.company_id AND e.period_id = a.period_id
                        AND e.line_item = 'total_equity'
                  WHERE a.company_id = 1 AND a.line_item = 'total_assets'
                    AND ABS(a.value_idr_mn - l.value_idr_mn - e.value_idr_mn) >= 1) = 0
            THEN 1 ELSE 0 END AS ok;

-- 8d. AMRT ROE FY2025 on total equity equals the workbook's 17.60%.
SELECT 'amrt_roe_total_equity' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials ni, fact_financials eq
                  WHERE ni.company_id = 1 AND ni.period_id = '2025FY' AND ni.line_item = 'net_income_owners'
                    AND eq.company_id = 1 AND eq.period_id = '2025FY' AND eq.line_item = 'total_equity'
                    AND ABS(100.0 * ni.value_idr_mn / eq.value_idr_mn - 17.6) < 0.005) = 1
            THEN 1 ELSE 0 END AS ok;

-- 8e. AMRT valuation anchors (plan section 2.2): five methods, each within Rp0.01 of
--     the workbook value, and the 50/50 target equals half DCF base plus half relative.
SELECT 'amrt_valuation_anchors' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_valuation
                  WHERE company_id = 1 AND (
                       (method = 'dcf_base'  AND ABS(value_per_share_idr - 2106.59) < 0.01)
                    OR (method = 'dcf_bull'  AND ABS(value_per_share_idr - 2249.18) < 0.01)
                    OR (method = 'dcf_bear'  AND ABS(value_per_share_idr - 1403.61) < 0.01)
                    OR (method = 'relative'  AND ABS(value_per_share_idr - 1888.87) < 0.01)
                    OR (method = 'target_5050' AND ABS(value_per_share_idr - 1997.73) < 0.01))) = 5
             AND (SELECT COUNT(*) FROM fact_valuation WHERE company_id = 1) = 5
             AND (SELECT COUNT(*) FROM fact_valuation b, fact_valuation r, fact_valuation t
                  WHERE b.company_id = 1 AND r.company_id = 1 AND t.company_id = 1
                    AND b.method = 'dcf_base' AND r.method = 'relative' AND t.method = 'target_5050'
                    AND ABS(t.value_per_share_idr - 0.5 * (b.value_per_share_idr + r.value_per_share_idr)) < 0.01) = 1
            THEN 1 ELSE 0 END AS ok;

-- 8f. Price anchors (user decision): AMRT primary is Rp1,315 on 2026-09-07; the Rp1,300
--     snapshot on 2026-09-15 stays stored as a non-primary second row.
SELECT 'amrt_primary_anchor' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM dim_price
                  WHERE company_id = 1 AND is_primary = 1
                    AND as_of_date = '2026-09-07' AND ABS(price_idr - 1315.0) < 0.005) = 1
             AND (SELECT COUNT(*) FROM dim_price
                  WHERE company_id = 1 AND is_primary = 0
                    AND as_of_date = '2026-09-15' AND ABS(price_idr - 1300.0) < 0.005) = 1
             AND (SELECT COUNT(*) FROM dim_price WHERE company_id = 1) = 2
            THEN 1 ELSE 0 END AS ok;

-- 8g. Upside is computed in SQL against the chosen anchor, never stored:
--     every priced row equals ROUND(100 * (value / price - 1), 2), and DCF base is +60.20%.
SELECT 'amrt_upside_on_primary' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM v_valuation_priced v
                  WHERE v.company_id = 1 AND ABS(v.upside_pct - ROUND(100.0 * (v.value_per_share_idr / v.price_idr - 1), 2)) < 1e-9) = 5
             AND (SELECT COUNT(*) FROM v_valuation_priced v
                  WHERE v.company_id = 1 AND v.method = 'dcf_base'
                    AND ABS(v.price_idr - 1315.0) < 0.005 AND v.price_date = '2026-09-07'
                    AND ABS(v.upside_pct - 60.20) < 0.005) = 1
            THEN 1 ELSE 0 END AS ok;

-- 8h. BBRI FY2025 reported ratios (bank-only, BRI Annual Report 2025 pp. 31-32).
SELECT 'bbri_2025_credit_ratios' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_ratios
                  WHERE company_id = 2 AND period_id = '2025FY' AND basis = 'bank_only_reported' AND (
                       (ratio_code = 'npl_gross'     AND ABS(value_pct - 3.29) < 0.005)
                    OR (ratio_code = 'npl_net'       AND ABS(value_pct - 0.96) < 0.005)
                    OR (ratio_code = 'npl_coverage'  AND ABS(value_pct - 165.14) < 0.005)
                    OR (ratio_code = 'nim'           AND ABS(value_pct - 6.54) < 0.005)
                    OR (ratio_code = 'roe_bank_only_bs' AND ABS(value_pct - 16.84) < 0.005)
                    OR (ratio_code = 'car'           AND ABS(value_pct - 21.06) < 0.005)
                    OR (ratio_code = 'casa'          AND ABS(value_pct - 70.89) < 0.005))) = 7
            THEN 1 ELSE 0 END AS ok;

-- 9. Forecast scope and audit flag: forecasts exist only for AMRT after FY2025
--    (5 years x 17 lines = 85 rows), are marked scenario 'base', and never claim
--    to be audited. Every BBRI fact is actual and audited.
SELECT 'forecast_scope' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM fact_financials WHERE is_forecast = 1) = 85
             AND (SELECT COUNT(*) FROM fact_financials
                  WHERE is_forecast = 1 AND (company_id <> 1 OR fiscal_year <= 2025
                        OR scenario <> 'base' OR is_audited <> 0)) = 0
             AND (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 2 AND (is_forecast <> 0 OR is_audited <> 1)) = 0
             AND (SELECT COUNT(*) FROM fact_financials
                  WHERE company_id = 1 AND is_forecast = 0 AND (is_audited <> 1 OR fiscal_year > 2025)) = 0
            THEN 1 ELSE 0 END AS ok;
