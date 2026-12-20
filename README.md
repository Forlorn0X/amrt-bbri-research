# AMRT & BBRI research database

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An auditable SQLite research data layer for AMRT and BBRI, built from public filings and research documents.

A small, auditable SQLite data layer for two Indonesian listed companies: AMRT (retail) and BBRI (bank). It is built from public filings and research documents (BBRI's annual report, analyst targets, a market snapshot) plus one canonical AMRT Excel model, all listed in `docs/sources.md`. The source files are not in this repo; `data/raw/MANIFEST.json` records each file's name, size and sha256.

This is the SQL layer of a three-part plan (SQL layer, Power BI pages, short interview story). It is research and educational material only, not investment advice.

**Demo:** [forlorn0x.github.io/amrt-bbri-research](https://forlorn0x.github.io/amrt-bbri-research/) is the live dashboard (published by the Pages workflow from `index.html` and `dashboard/` only), or open [dashboard/AMRT_BBRI_dashboard.html](dashboard/AMRT_BBRI_dashboard.html) in a browser, or read the [PDF version](dashboard/AMRT_BBRI_dashboard.pdf). The HTML and PDF hold the same three-page institutional dashboard, and every number on it comes from the saved SQL queries.

![AMRT dashboard page 1: revenue 2021A-2030E with EBIT margin, and valuation methods against the Rp1,315 price anchor](dashboard/preview/exhibit-page1.png)

The full set: [page 1 AMRT](dashboard/preview/exhibit-page1.png), [page 2 BBRI](dashboard/preview/exhibit-page2.png), [page 3 side by side](dashboard/preview/exhibit-page3.png). Every number on them comes from the saved SQL queries.

## What the data shows

Three findings, each one copied from a saved query (the full output is in [`docs/sample-output.json`](docs/sample-output.json)):

1. **AMRT FY2025: revenue Rp126.7T, EBIT margin 3.6%.** Revenue grew 7.2% on the year, the slowest of the five actual years (2021-2025), while the margin held near its 2024 level. The model forecasts the margin rising only to 4.0% by 2030. (`01_amrt_margin_trend.sql`)
2. **AMRT valuation leans on the terminal value.** The DCF base case is Rp2,106.59 against the Rp1,315 anchor price (+60.2%), and 76.8% of that DCF enterprise value sits in the terminal value, so the result depends heavily on the long-run assumption. The bear case is Rp1,403.61 (+6.7%). (`03_amrt_valuation_upside.sql`)
3. **BBRI FY2025: credit quality is paying for growth.** Gross loans grew 12.3%, but gross NPL rose from 2.94% to 3.29% and NPL coverage fell from 199.4% to 165.1%, the lowest in five years. (`05_bbri_credit_risk.sql`, `08_cross_company_snapshot.sql`)

The BBRI target-price spread is wide too: 8 fundamental 12-month calls span Rp3,659 to Rp4,900 (median Rp4,055) around the Rp3,180 snapshot, +15.1% to +54.1% (`07_bbri_targets.sql`).

## Quickstart

Python 3.12, no database server needed (SQLite is in the standard library):

```bash
pip install -r requirements.txt
python db/checks.py      # 16 hard gates
python db/run_queries.py  # all 8 queries must return rows
```

You can also regenerate the committed sample output:

```bash
python db/run_queries.py --json --out docs/sample-output.json
```

## What is here

```
index.html         GitHub Pages entry page, redirects to the dashboard
db/
  build.sql        schema v2: 8 tables + 3 views (see docs/DATA_CONTRACT.md)
  etl.py           rebuilds the database atomically (AMRT from the canonical workbook, BBRI from CSVs)
  checks.sql       16 hard gates (row counts, known audited values, identities, no stale vintage, forecast scope)
  checks.py        runs checks.sql, exits 1 on any failure
  run_queries.py   runs every saved query, exits 1 if one returns nothing (--json for machine output)
  queries/         eight numbered analysis queries
  data/            the CSVs that feed the loader, each row traced to a document and page
  amrt_bbri.sqlite the built database (committed so the checks and queries run without the source files)
docs/
  DATA_CONTRACT.md schema v2 contract: what changed and why (owner: architecture)
  sources.md       the four sources, what each is used for and what was excluded
  metric-bases.md  consolidated vs bank-only bases, unit by unit
  sample-output.json  the output of all 8 queries, regenerated with run_queries.py --json --out
tests/
  test_db.py       the test suite: anchors, row counts, identities, absence of stale vintage, CSV-only and workbook rebuilds
dashboard/
  AMRT_BBRI_dashboard.html  three-page dashboard, print-ready (own SVG charts, no external assets)
  AMRT_BBRI_dashboard.pdf   PDF export of the three pages
  AMRT_BBRI_institutional.html  the same three pages in the institutional editorial style (source of the previews)
  preview/                  page PNGs used in this README and as GitHub examples
CONTRIBUTING.md    how to run the gates and tests, and how to change a number
CHANGELOG.md       release notes
```

## Sources

| Source | Used for | Notes |
|---|---|---|
| `AMRT_Financial_Model 1 (DCF FIXED).xlsx` | AMRT actuals 2021-2025 and forecast 2026-2030, valuation | MD5 prefix `881fb8f9`, checked at load time |
| `BBRI_AR_2025_EN.pdf` pp. 26-32 | BBRI consolidated statements and bank-only ratios 2021-2025 | 2024 comparatives are restated |
| `BBRI_analyst_targets.csv` | 10 broker targets | media-reported, secondary |
| BBRI README and methodology dossier | Rp3,180 price snapshot | secondary, dated 22 Sep 2026 |

Every fact row carries a `source_id`, and `dim_source` records the file and page. Details in `docs/sources.md`.

## Honesty rules baked in

- AMRT forecast years are flagged `is_forecast = 1`; nothing else is forecast.
- BBRI bank-only ratios are labelled `bank_only_reported`, never mixed with consolidated figures.
- Price lives in its own table (`dim_price`) with one primary anchor per company, enforced by a partial unique index; valuation upside is computed in SQL (`v_valuation_priced`), never stored as a fetched percentage.
- The loader refuses the stale Rp1,933 model vintage and asserts the Rp2,106.59 DCF base and Rp1,997.73 50/50 target.
- The loader builds a temp database, asserts everything, and only then replaces the old file: a failed load leaves the previous database untouched.
- A number changes only with a source page: see `CONTRIBUTING.md`.

## Rebuild and verify

```bash
python db/etl.py --model path/to/AMRT_Financial_Model.xlsx   # the AMRT workbook, not in this repo
python db/checks.py      # 16 gates, must all pass
python db/run_queries.py # all 8 queries must return rows
python -m pytest tests -q
```

`etl.py` is idempotent: it drops and recreates the database in one transaction.

CI (`.github/workflows/ci.yml`) runs the gates, all eight queries, a drift check on `docs/sample-output.json` and pytest on Ubuntu and Windows for every push and pull request. Repo: https://github.com/Forlorn0X/amrt-bbri-research

## Dashboard

`dashboard/AMRT_BBRI_dashboard.html` (with its PDF export) is a three-page dashboard built from the verified query output:

1. **AMRT: can margins and DCF assumptions hold?** Revenue vs EBIT margin 2021A-2030E (forecast years dashed and lighter) and the valuation methods against the Rp1,315 price.
2. **BBRI: is credit quality paying for growth?** NPL gross, NPL coverage and derived cost of credit, plus NII, attributable net income and ROE (bank-only).
3. **Snapshot:** AMRT vs BBRI side by side, with each value's basis labelled, and where the price sits among the estimates.

It is plain HTML with inline SVG, so it opens in any browser and prints to three 16:9 pages with no external assets. Re-export the PDF from Edge or Chrome: `--headless --print-to-pdf` on the HTML file.

The page is a fixed 1280 px wide layout, so on a phone it scrolls horizontally instead of reflowing; a mobile layout is a `good first issue`.

## Limits

- BBRI has no spreadsheet model, so it is actuals plus third-party targets only.
- The AMRT model's forecast is an assumption set, not a filing fact.
- Terminal value is about 77% of AMRT's DCF enterprise value, so the valuation leans on the terminal assumption.
- BBRI has no price in the database, so query 07 uses a documented, dated secondary snapshot (Rp3,180) until one is loaded.
- The BBRI target prices are media-reported secondary data, not broker primary documents.
