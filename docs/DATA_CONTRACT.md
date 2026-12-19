# Data contract v2: AMRT / BBRI research layer

Status: frozen. Owner: Forge (architecture). Schema: `db/build.sql`. Loader: `db/etl.py`.
Source plan: `AMRT_BBRI_dashboard_plan.md`, section 3. Original v1 draft: kept in
`C:/Users/picol/Documents/amrt-bbri-research/docs/DATA_CONTRACT.md`.

## What the schema is for

Two Indonesian listed companies, one honest research database: AMRT (retail, actuals FY2021-FY2025
plus a model forecast FY2026E-FY2030E) and BBRI (bank, audited consolidated FY2021-FY2025 only).
Money is IDR million; ratios are percent. Every fact row carries `source_id` and a locator.

## Schema v2 (this commit)

| # | Review point | What v2 does |
|---|---|---|
| 1 | Price is not a valuation attribute | Price moved to `dim_price (company_id, as_of_date, price_idr, is_primary, source_id)`. `fact_valuation` has no price column and no upside column |
| 2 | Valuation rows were multiplied by price anchors (5 methods x 2 anchors = 10 rows) | `fact_valuation` is 5 rows, one per method, with a surrogate `valuation_id`. Upside lives in `v_valuation_priced` |
| 3 | `fact_analyst_targets` had no primary key or company column | `target_id INTEGER PRIMARY KEY AUTOINCREMENT`, `company_id` FK, `UNIQUE (company_id, broker, analyst, call_date)` |
| 4 | A bare year is not a period | `period_id` is `'2025FY'`, `'2026H1'`, with a CHECK on the shape and `UNIQUE (fiscal_year, period_type)` |
| 5 | `is_audited` was referenced but did not exist | `fact_financials.is_audited` per row (1 reported, 0 forecast) |
| 6 | A failed load left a half-loaded database | `db/etl.py` builds `db/amrt_bbri.sqlite.tmp`, asserts everything, then `os.replace` on success. A failure deletes the temp file and leaves the old database untouched |

Two supporting choices:

- **Exactly one primary price is structural.** `CREATE UNIQUE INDEX ux_price_one_primary ON
  dim_price (company_id) WHERE is_primary = 1` makes a second primary impossible, not just
  discouraged.
- **`fiscal_year` in the facts is a generated column** derived from `period_id`. It exists so a
  query can say `fiscal_year` without joining, and it cannot disagree with `period_id` because it
  cannot be written.

## Prices and valuation

- Primary: **Rp1,315, 7 Sep 2026** (the canonical model's own README anchor). User decision.
- Secondary: Rp1,300, 15 Sep 2026, stored with `is_primary = 0`.
- Upside is computed in `v_valuation_priced` as `value / price - 1`; nothing stores a fetched
  percentage.
- `fact_valuation.as_of_date` is the valuation vintage (2026-09-07), not a price date.

## Verified against the sources

| Check | Result |
|---|---|
| `AMRT_Financial_Model 1 (DCF FIXED).xlsx` | MD5 prefix `881fb8f9`, 40,193 bytes, sha256 `17bf5384...` |
| DCF base / bull / bear / relative / 50-50 target | 2,106.59 / 2,249.18 / 1,403.61 / 1,888.87 / 1,997.73 |
| Upside on Rp1,315 | +60.2% / +71.0% / +6.7% / +43.6% / +51.9% |
| AMRT FY2025 revenue, ROE on total equity | 126,737,251; 17.60% |
| AMRT balance sheet A - L - E | 0 in every year FY2021-FY2030 |
| BBRI AR 2025 sha256 | `1eed5700...`, 19,603,922 bytes |
| Row counts | 250 financials, 60 ratios, 5 valuations, 2 prices, 10 targets |

## Gates: what runs and the one migration left

`python db/checks.py` reads `db/checks.sql` (owned by Quill). Eleven of twelve gates pass on v2:

```
[PASS] row_counts, amrt_2025_revenue, bbri_2021_nii, bbri_2025_totals,
       bbri_equity_identity, no_stale_vintage, sources_not_null,
       amrt_cf_mapping, amrt_bs_identity, amrt_roe_total_equity, forecast_scope
[ERROR] gate 8 (one_primary_anchor): no such column: is_primary
```

Gate 8 still reads `fact_valuation.is_primary`, which v2 moved to `dim_price`. Its v2 form passes:
one company has exactly one primary price, and the partial unique index makes a second impossible.

Queries 01, 02, 05, 06, 07, 08 run unchanged on v2 (the generated `fiscal_year` keeps their joins
working). Queries 03 and 04 need one edit each, in Quill's files:

| File | v1 reference | v2 replacement |
|---|---|---|
| `db/queries/03_amrt_valuation_upside.sql` | `fact_valuation` columns `price_anchor_idr`, `price_date`, `is_primary`, `valuation_date` | `SELECT method, value_per_share_idr, price_idr, price_date, upside_pct FROM v_valuation_priced` |
| `db/queries/04_amrt_sensitivity.sql` | `SELECT price_anchor_idr FROM fact_valuation WHERE is_primary = 1` | `SELECT price_idr FROM v_price_primary` |
| `db/checks.sql` gate 8 | `fact_valuation.is_primary` | `dim_price.is_primary` |

No compatibility shim was added on purpose: a view named `fact_valuation` that quietly re-joined
price would undo the split the review asked for.

## Ownership

| Owner | Files |
|---|---|
| Forge | `db/build.sql`, `db/etl.py`, `docs/DATA_CONTRACT.md`, `data/raw/MANIFEST.json` |
| Quill | `db/queries/*.sql`, `db/checks.sql`, `db/checks.py`, `db/run_queries.py`, `tests/test_db.py` |
| Vigil | `.github/workflows/` |
| Loom | `README.md`, `dashboard/*` |

`README.md` still describes v1 (7 tables, 3 views, "12 gates"); Loom updates it after this commit.

## Manifest, not copies

`data/raw/MANIFEST.json` lists the four source files with absolute path, size and sha256. No PDF or
workbook is committed. `C:/HermesOBD` is read-only and nothing in it is modified. `.gitignore`
ignores `data/raw/*` except the manifest.

## Rollback

- Rebuild is `python db/etl.py`: drop, recreate, load, assert, rename. Seconds, no migration.
- A failing build leaves the previous database byte-identical (verified by pointing `--model` at a
  wrong file: exit 1, same sha256, no temp left).
- Generated artifacts: `db/amrt_bbri.sqlite` is rebuilt; the `.tmp` file never survives a run.
- If a consumer needs the v1 price columns, the replacement is the two views above, not a schema
  rollback.

## Deliberately not built

- No BBRI forecast model, no segment or ESG tables, no H1 2026 rows in the facts.
- No `dim_line_item` dictionary table; line items stay a convention checked by the gates.
- No sensitivity table: query 04 carries the 18 grid cells in a CTE, as before.
