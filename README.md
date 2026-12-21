# AMRT & BBRI research database

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://forlorn0x.github.io/amrt-bbri-research/)
[![CI](https://github.com/Forlorn0X/amrt-bbri-research/actions/workflows/ci.yml/badge.svg)](https://github.com/Forlorn0X/amrt-bbri-research/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)

An auditable SQLite research data layer for AMRT and BBRI, built from public filings and research documents.

## What is it?

A small SQLite database for two Indonesian listed companies: AMRT (retail) and BBRI (bank). It is built from public documents: BBRI's annual report, analyst targets, a market snapshot, and one AMRT Excel model. All sources are in `docs/sources.md`. The source files are not in this repo. `data/raw/MANIFEST.json` records each file's name, size and sha256.

The database answers eight fixed research questions. It also has a dashboard, and 16 automatic checks that prove the numbers.

**Demo:** [forlorn0x.github.io/amrt-bbri-research](https://forlorn0x.github.io/amrt-bbri-research/) is the live dashboard (published by the Pages workflow from `index.html` and `dashboard/` only), or open [dashboard/AMRT_BBRI_dashboard.html](dashboard/AMRT_BBRI_dashboard.html) in a browser, or read the [PDF version](dashboard/AMRT_BBRI_dashboard.pdf). The HTML and PDF hold the same dashboard, and every number on it comes from the saved SQL queries.

This is the SQL layer of a three-part plan: SQL layer, Power BI pages, short interview story. It is research and educational material only. It is not investment advice.

## What does it mean?

Every number can be traced back to a document and a page. Nothing is typed in by hand and trusted. The loader refuses stale or mismatched input, and the 16 gates re-check the numbers on every run. If a number changes, you can see which source page changed it. If a source is wrong, the database fails loudly instead of drifting quietly.

In plain terms: it turns a pile of PDFs, a spreadsheet and a CSV into one locked file. That file answers eight fixed questions, and it proves each answer.

## How does it work?

Short version: source documents become a database, the database answers fixed questions, and the gates refuse anything that does not reconcile.

```mermaid
flowchart LR
  A["Sources<br/>AR 2025, targets, price, AMRT model"] --> B["Loader<br/>atomic rebuild + assertions"]
  B --> C["SQLite<br/>8 tables, 3 views"]
  C --> D["16 gates<br/>known values, identities"]
  C --> E["8 saved queries"]
  E --> F["Sample JSON, dashboard, PDF"]
  D -.->|"any failure: old database stays"| B
```

### The four steps

1. **Sources.** Four documents: the AMRT model, BBRI AR 2025 (pages 26-32), analyst targets and a dated price snapshot.
2. **Load.** The loader builds a temporary database. It asserts vintages and anchors. It replaces the old file only if every assertion passes.
3. **Check.** 16 gates test row counts, known audited values, accounting identities, stale vintage and forecast scope.
4. **Answer.** Eight saved SQL queries produce the sample output, the dashboard and the PDF.

### How the loader stays safe

```mermaid
flowchart TD
  S["Start load"] --> T["Write a temporary database"]
  T --> V{"Every assertion passes?"}
  V -->|"No"| X["Exit 1<br/>the old database is unchanged"]
  V -->|"Yes"| R["Replace db/amrt_bbri.sqlite"]
  R --> Q["Run 8 queries and 16 gates"]
```

### How one number stays honest

```mermaid
flowchart LR
  P["Document page<br/>e.g. AR 2025 p. 28"] --> R["dim_source row<br/>file + page"]
  R --> F["fact row<br/>value + source_id"]
  F --> G{"Gate: matches the<br/>audited value?"}
  G -->|"Yes"| Q["Query output"]
  G -->|"No"| X["Build fails"]
```

## What is it useful for?

- **Answering research questions quickly.** Eight saved questions each return a ready table from the committed database. It needs no setup and no network.
- **Keeping numbers honest.** A change to a figure must carry a source page. The gates catch broken rows, stale model versions and cost drift.
- **Showing your work.** Every fact row has a `source_id`. A reader can jump from a percentage to the exact document page.
- **Learning a clean analytics stack.** It has a star schema, a tested loader, a small SQL library and a zero-dependency dashboard.

## Who is it useful for?

- **Analysts and researchers** who need repeatable AMRT or BBRI figures with an audit trail.
- **Reviewers and interviewers** who want to see careful data engineering: schema, gates, tests, provenance.
- **Students** who learn SQL, SQLite and financial statements on a small, real dataset.
- **Not for:** live trading or price data (prices are dated snapshots), or investment advice.

## Demo

Open [forlorn0x.github.io/amrt-bbri-research](https://forlorn0x.github.io/amrt-bbri-research/) for the live dashboard. It is an 8-slide interactive deck. Each slide has three tabs: **Chart**, **Information** ("What does it mean?") and **Sources**. You can also open [dashboard/AMRT_BBRI_dashboard.html](dashboard/AMRT_BBRI_dashboard.html) in a browser, or read the [PDF version](dashboard/AMRT_BBRI_dashboard.pdf) (5 pages). Every number on the dashboard comes from the saved SQL queries.

![Demo slide 01: the research overview, AMRT and BBRI feeding one SQLite core with four KPI cards](dashboard/preview/demo-slide-01-overview.png)

Screenshots are from the live demo (cobalt blueprint deck).

| Slide 02: AMRT revenue and margin | Slide 04: valuation and terminal value |
|---|---|
| ![AMRT revenue columns with EBIT margin line, 2021A-2030E](dashboard/preview/demo-slide-02-amrt-margin.png) | ![Valuation bars against the price anchor with a terminal value donut](dashboard/preview/demo-slide-04-valuation.png) |
| **Slide 06: BBRI credit quality** | **Slide 07: BBRI earnings and health radar** |
| ![Gross NPL, cost of credit and NPL coverage 2021-2025](dashboard/preview/demo-slide-06-bbri-credit.png) | ![NII and net income columns with ROE line against the bank health radar](dashboard/preview/demo-slide-07-bbri-radar.png) |
| **Slide 08: side-by-side snapshot** | **Slide 01: Information tab ("What does it mean?")** |
| ![Comparison cards and the price strip plot for both companies](dashboard/preview/demo-slide-08-snapshot.png) | ![Plain-English explanation of slide 01 with takeaways and stat tiles](dashboard/preview/demo-slide-01-information.png) |

## What the data shows

Three findings, each copied from a saved query. The full output is in [`docs/sample-output.json`](docs/sample-output.json).

1. **AMRT FY2025: revenue Rp126.7T, EBIT margin 3.6%.** Revenue grew 7.2%, the slowest of the five actual years. The margin held near its 2024 level, and the model forecasts only 4.0% by 2030. (`01_amrt_margin_trend.sql`)
2. **AMRT valuation leans on the terminal value.** The DCF base case is Rp2,106.59 against the Rp1,315 anchor price (+60.2%). 76.8% of that value sits in the terminal value. The bear case is Rp1,403.61 (+6.7%). (`03_amrt_valuation_upside.sql`)
3. **BBRI FY2025: credit quality is paying for growth.** Gross loans grew 12.3%. But gross NPL rose from 2.94% to 3.29%, and NPL coverage fell from 199.4% to 165.1%, the lowest in five years. (`05_bbri_credit_risk.sql`, `08_cross_company_snapshot.sql`)

The BBRI target-price spread is wide too. Eight fundamental 12-month calls span Rp3,659 to Rp4,900 (median Rp4,055), around the Rp3,180 snapshot. That is +15.1% to +54.1% (`07_bbri_targets.sql`).

## Quickstart

Python 3.12. No database server is needed, because SQLite is in the standard library.

```bash
pip install -r requirements.txt
python db/checks.py      # 16 hard gates
python db/run_queries.py  # all 8 queries must return rows
```

To regenerate the committed sample output:

```bash
python db/run_queries.py --json --out docs/sample-output.json
```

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

```text
index.html         GitHub Pages entry page, redirects to the dashboard
db/
  build.sql        schema v2: 8 tables + 3 views (see docs/DATA_CONTRACT.md)
  etl.py           rebuilds the database atomically
  checks.sql       16 hard gates
  checks.py        runs checks.sql, exits 1 on any failure
  run_queries.py   runs every saved query, exits 1 if one returns nothing
  queries/         eight numbered analysis queries
  data/            the CSVs that feed the loader
  amrt_bbri.sqlite the built database (committed so checks run offline)
docs/
  DATA_CONTRACT.md schema v2 contract: what changed and why (owner: architecture)
  sources.md       the four sources, what each is used for and what was excluded
  metric-bases.md  consolidated vs bank-only bases, unit by unit
  sample-output.json  the output of all 8 queries, regenerated with run_queries.py --json --out
tests/
  test_db.py       the test suite: anchors, row counts, identities, absence of stale vintage, CSV-only and workbook rebuilds
dashboard/
  AMRT_BBRI_dashboard.html  interactive 8-slide dashboard plus print-ready 5-page PDF layout (own SVG charts, no external assets)
  AMRT_BBRI_dashboard.pdf   5-page PDF export
  AMRT_BBRI_institutional.html  the same pages in the institutional editorial style
  preview/                  screenshots from the live demo site
CONTRIBUTING.md    how to run the gates and tests, and how to change a number
CHANGELOG.md       release notes
```

## Sources

| Source | Used for | Notes |
|---|---|---|
| `AMRT_Financial_Model 1 (DCF FIXED).xlsx` | AMRT actuals 2021-2025, forecast 2026-2030, valuation | MD5 prefix `881fb8f9`, checked at load |
| `BBRI_AR_2025_EN.pdf` pp. 26-32 | BBRI statements and bank-only ratios 2021-2025 | 2024 comparatives are restated |
| `BBRI_analyst_targets.csv` | 10 broker targets | media-reported, secondary |
| BBRI README and methodology dossier | Rp3,180 price snapshot | secondary, dated 22 Sep 2026 |

Every fact row carries a `source_id`. `dim_source` records the file and page. Details are in `docs/sources.md`.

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

`etl.py` is idempotent. It drops and recreates the database in one transaction.

CI (`.github/workflows/ci.yml`) runs the gates, all eight queries, a drift check on `docs/sample-output.json` and pytest on Ubuntu and Windows for every push and pull request. Repo: https://github.com/Forlorn0X/amrt-bbri-research

## Dashboard

The dashboard (and its PDF export) is built from the verified query output. It is an 8-slide deck with left/right arrows, a bottom slide bar, hover animations, and Information and Sources tabs:

1. **AMRT: can margins and DCF assumptions hold?** Revenue vs EBIT margin 2021A-2030E (forecast years dashed) and the valuation methods against the Rp1,315 price.
2. **BBRI: is credit quality paying for growth?** NPL gross, NPL coverage and cost of credit, plus NII, net income and ROE (bank-only).
3. **And more:** AMRT cash flow vs. net income, WACC x growth sensitivity, the BBRI health radar, and a two-company snapshot. Each value has a basis label.

It is plain HTML with inline SVG. It opens in any browser and prints with no external assets. The page has a fixed width, so on a phone it scrolls sideways. A mobile layout is a `good first issue`.

The PDF link in the Sources tab opens the 5-page print deck, which is hidden on screen.

## Limits

- BBRI has no spreadsheet model. It is actuals plus third-party targets only.
- The AMRT model's forecast is an assumption set, not a filing fact.
- Terminal value is about 77% of AMRT's DCF enterprise value, so the valuation leans on the terminal assumption.
- BBRI has no price in the database, so query 07 uses a documented, dated secondary snapshot (Rp3,180) until one is loaded.
- The BBRI target prices are media-reported secondary data, not broker primary documents.
