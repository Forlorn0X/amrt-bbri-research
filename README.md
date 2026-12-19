# AMRT & BBRI research database

A small, auditable SQLite data layer for two Indonesian listed companies: AMRT (retail) and BBRI (bank). It is built from the files already in `C:\HermesOBD`, plus one canonical AMRT Excel model.

This is the SQL layer of a three-part plan (SQL layer, Power BI pages, short interview story). It is research and educational material only, not investment advice.

## What is here

```
db/
  build.sql        schema: 7 tables + 3 views
  etl.py           rebuilds the database (AMRT read from the canonical workbook, BBRI from CSVs)
  checks.sql       12 hard gates (row counts, known audited values, identities, no stale vintage)
  checks.py        runs checks.sql, exits 1 on any failure
  run_queries.py   runs every saved query, exits 1 if one returns nothing
  queries/         eight numbered analysis queries
  data/            the CSVs that feed the loader, each row traced to a document and page
  amrt_bbri.sqlite the built database (committed so the checks and queries run without the source files)
```

## Sources

| Source | Used for | Notes |
|---|---|---|
| `AMRT_Financial_Model 1 (DCF FIXED).xlsx` | AMRT actuals 2021-2025 and forecast 2026-2030, valuation | MD5 prefix `881fb8f9`, checked at load time |
| `BBRI_AR_2025_EN.pdf` pp. 26-32 | BBRI consolidated statements and bank-only ratios 2021-2025 | 2024 comparatives are restated |
| `BBRI_analyst_targets.csv` | 10 broker targets | media-reported, secondary |
| BBRI README and methodology dossier | Rp3,180 price snapshot | secondary, dated 22 Sep 2026 |

Every fact row carries a `source_id`, and `dim_source` records the file and page.

## Honesty rules baked in

- AMRT forecast years are flagged `is_forecast = 1`; nothing else is forecast.
- BBRI bank-only ratios are labelled `bank_only_reported`, never mixed with consolidated figures.
- Valuation upside is computed in SQL from the price anchor, never stored as a fetched percentage.
- The loader refuses the stale Rp1,933 model vintage and asserts the Rp2,106.59 DCF base and Rp1,997.73 50/50 target.

## Rebuild and verify

```bash
python db/etl.py         # needs the AMRT workbook at its C:\HermesOBD path
python db/checks.py      # 12 gates, must all pass
python db/run_queries.py # all 8 queries must return rows
```

`etl.py` is idempotent: it drops and recreates the database in one transaction.

## Limits

- BBRI has no spreadsheet model, so it is actuals plus third-party targets only.
- The AMRT model's forecast is an assumption set, not a filing fact.
- Terminal value is about 77% of AMRT's DCF enterprise value, so the valuation leans on the terminal assumption.
- Power BI pages are not built here: Power BI Desktop and a SQLite ODBC driver are not installed on this machine.
