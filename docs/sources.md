# Sources

Every number in the database traces to one of these four sources. `dim_source` in
`db/amrt_bbri.sqlite` holds the same rows (`source_id`, file, page reference, as-of date,
vintage note), and every fact row carries its `source_id`. The full manifest with absolute
paths, sizes and sha256 is `data/raw/MANIFEST.json`; no source file is committed.

| source_id | Company | Document | Used for | As of | Notes |
|---|---|---|---|---|---|
| 1 | AMRT | `AMRT_Financial_Model 1 (DCF FIXED).xlsx` (sheets IS/BS/CF/DCF/Sensitivity/Comps) | Actuals FY2021-FY2025, forecast FY2026E-FY2030E, valuation | 2026-09-07 | Canonical model, MD5 prefix `881fb8f9`. The loader refuses the stale Rp1,933 vintage |
| 2 | BBRI | `BBRI_AR_2025_EN.pdf`, PDF pp. 26-29 (statements) and 31-32 (bank-only ratios) | Consolidated financials and reported ratios FY2021-FY2025 | 2026-12-19 | 2024 comparatives are restated after reclassification |
| 3 | BBRI | `BBRI_analyst_targets.csv` | 10 broker target prices | 2026-09-22 | Hand-collected from media reports; no broker PDFs public; all source URLs returned 200 when collected |
| 4 | BBRI | `BBRI README.md` + methodology dossier | Market price snapshot Rp3,180 | 2026-09-22 | Secondary, not an audited price |

## What each source is not

- The AMRT Excel model is a spreadsheet built from the company's filings. FY2026E-FY2030E are the
  model's assumptions, not company guidance, and are flagged `is_forecast = 1`.
- The BBRI analyst targets are a small, hand-collected sample of media-reported calls, not an
  official consensus. The two consensus rows (S&P Global, Bloomberg) are pooled averages and are
  labelled as such in `fact_analyst_targets`.
- The Rp3,180 BBRI price is a dated snapshot from a secondary note; it is not a database price.
  Only AMRT prices live in `dim_price`.

## Deliberately excluded

- The stale AMRT model vintage (DCF Rp1,933, target Rp1,911, EV Rp77.45T). The loader and the
  tests assert none of it is in the database.
- BBRI H1-2026 media numbers, the AI hedge-fund note and the ESG/macro comparison note. None is
  a filing fact, and none was loaded.
- AMRT's S&P historical ratio workbook forecast rows (anchored to a stale price). Only its
  2021-2025 historical ratios were considered, and they are not in the database.
