-- Q6: BBRI profitability and liquidity trend 2021-2025. All seven columns are
-- bank-only ratios as printed in BRI Annual Report 2025 (pp. 31-32); the basis
-- filter keeps them apart from any consolidated-derived ratio. Units: percent.
SELECT fiscal_year,
       MAX(CASE WHEN ratio_code = 'nim' THEN value_pct END) AS nim,
       MAX(CASE WHEN ratio_code = 'roe_bank_only_bs' THEN value_pct END) AS roe_bs,
       MAX(CASE WHEN ratio_code = 'roa' THEN value_pct END) AS roa,
       MAX(CASE WHEN ratio_code = 'ldr' THEN value_pct END) AS ldr,
       MAX(CASE WHEN ratio_code = 'casa' THEN value_pct END) AS casa,
       MAX(CASE WHEN ratio_code = 'car' THEN value_pct END) AS car,
       MAX(CASE WHEN ratio_code = 'cost_to_income' THEN value_pct END) AS cost_to_income
FROM fact_ratios
WHERE company_id = 2 AND basis = 'bank_only_reported'
GROUP BY fiscal_year
ORDER BY fiscal_year;
