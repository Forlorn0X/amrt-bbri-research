# AMRT & BBRI research database

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://forlorn0x.github.io/amrt-bbri-research/)
[![CI](https://github.com/Forlorn0X/amrt-bbri-research/actions/workflows/ci.yml/badge.svg)](https://github.com/Forlorn0X/amrt-bbri-research/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)

An auditable SQLite research data layer for AMRT and BBRI, built from public filings and research documents.

## What is it?

A small, auditable SQLite data layer for two Indonesian listed companies: AMRT (retail) and BBRI (bank). It is built from public filings and research documents (BBRI's annual report, analyst targets, a market snapshot) plus one canonical AMRT Excel model, all listed in `docs/sources.md`. The source files are not in this repo; `data/raw/MANIFEST.json` records each file's name, size and sha256.

This is the SQL layer of a three-part plan (SQL layer, Power BI pages, short interview story). It is research and educational material only, not investment advice.

## What does it mean?

Every figure in the database can be traced back to a document and a page. Nothing is typed in by hand and trusted: the loader refuses stale or mismatched inputs, and 16 automated gates re-check the numbers on every run. If a number changes, you can see which source page changed it, and if a source is wrong, the database fails loudly instead of quietly drifting.

In plain terms: it turns a pile of PDFs, a spreadsheet and a CSV into one locked-down file that answers eight fixed questions, and it proves each answer.

## What is it useful for?

- **Answering research questions quickly:** eight saved questions (margin trend, cash flow vs. profit, valuation upside and sensitivity, credit risk, bank health, target-price spread, a two-company snapshot) each return a ready table from the committed database, no setup and no network.
- **Keeping numbers honest:** a change to any figure must carry a source page, and the gates catch broken rows, stale model versions and cost drift.
- **Showing your work:** each fact row carries a `source_id`, so a reader can jump from a percentage to the exact document page.
- **Learning a clean analytics stack:** a star schema, a tested loader, a small SQL query library and a zero-dependency dashboard in one small repo.

## Who is it useful for?

- **Analysts and researchers** who need repeatable figures on AMRT or BBRI with a visible audit trail.
- **Reviewers and interviewers** who want to see data engineering done carefully: schema, gates, tests, provenance.
- **Students** learning SQL, SQLite and financial-statement structure on a small, real dataset.
- **Not for:** live trading or price data (the prices are dated snapshots), or anyone who needs investment advice (this is not that).

## Demo

[forlorn0x.github.io/amrt-bbri-research](https://forlorn0x.github.io/amrt-bbri-research/) is the live dashboard (published by the Pages workflow from `index.html` and `dashboard/` only). You can also open [dashboard/AMRT_BBRI_dashboard.html](dashboard/AMRT_BBRI_dashboard.html) in a browser, or read the [PDF version](dashboard/AMRT_BBRI_dashboard.pdf). Every number on the dashboard comes from the saved SQL queries.

![Demo slide 01: the research overview, AMRT and BBRI feeding one SQLite core with four KPI cards](dashboard/preview/demo-slide-01-overview.png)

Screenshots taken from the live demo site (cobalt blueprint deck). Every number on them comes from the saved SQL queries.

| Slide 02: AMRT revenue and margin | Slide 04: valuation and terminal value |
|---|---|
| ![AMRT revenue columns with EBIT margin line, 2021A-2030E](dashboard/preview/demo-slide-02-amrt-margin.png) | ![Valuation bars against the price anchor with a terminal value donut](dashboard/preview/demo-slide-04-valuation.png) |
| **Slide 06: BBRI credit quality** | **Slide 07: BBRI earnings and health radar** |
| ![Gross NPL, cost of credit and NPL coverage cushion 2021-2025](dashboard/preview/demo-slide-06-bbri-credit.png) | ![NII and net income columns with ROE line against the bank health radar](dashboard/preview/demo-slide-07-bbri-radar.png) |
| **Slide 08: side-by-side snapshot** | **Slide 01: Information tab ("What does it mean?")** |
| ![Comparison cards and the price strip plot for both companies](dashboard/preview/demo-slide-08-snapshot.png) | ![Plain-English explanation of slide 01 with takeaways and stat tiles](dashboard/preview/demo-slide-01-information.png) |

## How it works

Source documents become a database, the database answers fixed questions, and the gates refuse anything that does not reconcile.

```mermaid
flowchart LR
  subgraph SRC["Source documents (not in the repo)"]
    A["AMRT Excel model<br/>actuals + forecast"]
    B["BBRI annual report<br/>pp. 26-32"]
    C["Analyst targets CSV<br/>price snapshot"]
  end
  subgraph LOAD["db/etl.py (atomic load)"]
    D["Rebuild into a temp database<br/>assert vintages and anchors"]
  end
  subgraph DB["db/amrt_bbri.sqlite (committed)"]
    E["8 tables + 3 views<br/>every fact row has a source_id"]
  end
  subgraph PROVE["Proof layer"]
    F["db/checks.sql<br/>16 hard gates"]
    G["8 saved queries<br/>db/queries/*.sql"]
    H["tests/test_db.py<br/>anchors, rebuilds"]
  end
  subgraph OUT["Outputs"]
    I["docs/sample-output.json"]
    J["dashboard HTML + PDF"]
    K["GitHub Pages demo"]
  end
  A --> D
  B --> D
  C --> D
  D -->|"only if every assertion passes"| E
  E --> F
  E --> G
  E --> H
  G --> I
  G --> J
  J --> K
```

**Why the loader is safe:** it builds a temporary database, asserts everything, and only replaces the old file at the end. A failed load leaves the previous database untouched.

```mermaid
flowchart TD
  S["Start load"] --> T["Write temp database"]
  T --> V{"Every gate passes?<br/>row counts, audited anchors,<br/>identities, vintage, forecast scope"}
  V -->|"No"| X["Exit 1<br/>old database is untouched"]
  V -->|"Yes"| R["Replace db/amrt_bbri.sqlite"]
  R --> Q["Run 8 queries + 16 gates"]
  Q --> W["Write sample output<br/>and dashboard"]
```

**How a figure stays honest:** one number, one source page.

```mermaid
flowchart LR
  P["Document page<br/>e.g. AR 2025 p. 28"] --> R["dim_source row<br/>file + page"]
  R --> F["fact row<br/>value + source_id"]
  F --> G{"Gate: matches the<br/>known audited value?"}
  G -->|"Yes"| Q["Query output<br/>dashboard / sample JSON"]
  G -->|"No"| X["Build fails loudly"]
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
  AMRT_BBRI_dashboard.html  interactive dashboard, print-ready (own SVG charts, no external assets)
  AMRT_BBRI_dashboard.pdf   PDF export
  AMRT_BBRI_institutional.html  the same pages in the institutional editorial style (source of the previews)
  preview/                  screenshots captured from the live demo site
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

`dashboard/AMRT_BBRI_dashboard.html` (with its PDF export) is built from the verified query output. The current version is an 8-slide interactive deck with left/right arrows, a bottom slide bar, hover animations, and Information ("What does it mean?") and Sources tabs:

1. **AMRT: can margins and DCF assumptions hold?** Revenue vs EBIT margin 2021A-2030E (forecast years dashed and lighter) and the valuation methods against the Rp1,315 price.
2. **BBRI: is credit quality paying for growth?** NPL gross, NPL coverage and derived cost of credit, plus NII, attributable net income and ROE (bank-only).
3. **And more:** AMRT cash flow vs. net income, AMRT WACC x growth sensitivity, the BBRI bank-health radar, and a two-company snapshot, with each value's basis labelled.

It is plain HTML with inline SVG, so it opens in any browser and prints with no external assets.

The page is a fixed-width layout, so on a phone it scrolls horizontally instead of reflowing; a mobile layout is a `good first issue`.

## Limits

- BBRI has no spreadsheet model, so it is actuals plus third-party targets only.
- The AMRT model's forecast is an assumption set, not a filing fact.
- Terminal value is about 77% of AMRT's DCF enterprise value, so the valuation leans on the terminal assumption.
- BBRI has no price in the database, so query 07 uses a documented, dated secondary snapshot (Rp3,180) until one is loaded.
- The BBRI target prices are media-reported secondary data, not broker primary documents.
