# Metric bases

Two issuers report different things on different bases. This page says, for each metric
family, exactly what the number is and what it is not, so no figure is read on the wrong basis.
The same rule runs through the SQL: bases are labelled in the output and never blended.

Units: money is IDR million (`fact_financials.value_idr_mn`); ratios are percent
(`fact_ratios.value_pct`). Prices are IDR per share (`dim_price.price_idr`).

## AMRT (retail)

| Metric | Basis | Where |
|---|---|---|
| Revenue, EBIT, net income, balance-sheet lines | Consolidated statements from the model, FY2021-FY2025 actual | `fact_financials`, `company_id = 1`, `is_forecast = 0` |
| The same lines FY2026E-FY2030E | Model assumptions | `is_forecast = 1`, `scenario = 'base'` |
| ROE FY2025 = 17.60% | Attributable net income / total equity including NCI (3,410,889 / 19,382,897) | `db/queries/08_cross_company_snapshot.sql` |
| ROE FY2025 = 18.93% (not loaded) | Attributable net income / attributable equity, from a different source | Referenced only, not in the database |
| Price Rp1,315 / 7 Sep 2026 | Primary anchor, the model's own README price | `dim_price`, `is_primary = 1` |
| Price Rp1,300 / 15 Sep 2026 | Secondary snapshot, kept for traceability | `dim_price`, `is_primary = 0` |
| Upside % | `value_per_share_idr / price - 1`, computed in SQL | `v_valuation_priced` |

The two ROE figures differ only because total equity = attributable equity + NCI. Neither is
wrong; they must not be mixed in one table without the label. The dashboard uses 17.60% and
says so.

Terminal value share of AMRT's DCF enterprise value is 76.8% for the base case
(64.94 / (19.65 + 64.94)), 77.3% bull and 71.0% bear. The valuation leans on the terminal
assumption, which is why it is shown next to every upside number.

## BBRI (bank)

| Metric | Basis | Where |
|---|---|---|
| Interest income, NII, net income, loans, deposits, assets, equity | Consolidated statutory figures, FY2021-FY2025 | `fact_financials`, `company_id = 2` |
| NPL gross/net, coverage, NIM, ROA, ROE, LDR, CASA, BOPO, cost-to-income, CAR, CAR Tier 1 | BRI bank-only regulatory ratios as printed, all `basis = 'bank_only_reported'` | `fact_ratios` |
| Cost of credit | Derived: provision expense / average gross loans (own formula, not a printed ratio) | `db/queries/05_bbri_credit_risk.sql` |
| Allowance to loans | Derived: loan allowance / gross loans | Same query |
| Analyst targets | Media-reported, secondary; `is_fundamental` splits fundamental calls from the Bareksa technical call | `fact_analyst_targets` |
| Price Rp3,180 | Secondary snapshot, not in `dim_price` | `db/queries/07_bbri_targets.sql` (documented fallback) |

Bank-only ratios describe the bank, not the consolidated group. ROE (B/S) 16.84% is the
reported bank-only ratio; a consolidated ROE computed from attributable net income over
average total equity would be a different number (about 17.3%) and is deliberately not shown
on the same axis.

## Known limits

- AMRT forecast years are assumptions; BBRI has no forecast at all.
- BBRI's 12-month target median (Rp4,055 from 8 fundamental calls) is a small secondary sample.
  JPMorgan's Rp3,400 has a Jun-2027 horizon and is excluded from it; the Bareksa technical call
  is not a fundamental target.
- The 2024 BBRI comparatives are restated. The Annual Report 2025 series is canonical; do not
  mix it with the 2024 filing vintage.
