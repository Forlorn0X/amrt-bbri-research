-- AMRT & BBRI research database: schema for a small star model.
-- Rebuild is idempotent: this file drops and recreates everything.
-- Units: statement values are IDR million; ratios are percent (e.g. 18.93 = 18.93%).
-- Every fact row carries source_id, so a number can always be traced to a document and page.

PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_ratio_derived;
DROP VIEW IF EXISTS v_valuation_grid;
DROP VIEW IF EXISTS v_market_snapshot;
DROP TABLE IF EXISTS fact_analyst_targets;
DROP TABLE IF EXISTS fact_valuation;
DROP TABLE IF EXISTS fact_ratios;
DROP TABLE IF EXISTS fact_financials;
DROP TABLE IF EXISTS dim_source;
DROP TABLE IF EXISTS dim_period;
DROP TABLE IF EXISTS dim_company;

CREATE TABLE dim_company (
    company_id INTEGER PRIMARY KEY,
    ticker     TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    sector     TEXT NOT NULL,
    currency   TEXT NOT NULL DEFAULT 'IDR'
);

CREATE TABLE dim_period (
    period_id   INTEGER PRIMARY KEY,          -- the fiscal year, YYYY
    fiscal_year INTEGER NOT NULL UNIQUE,
    period_type TEXT NOT NULL DEFAULT 'FY' CHECK (period_type IN ('FY', 'H1')),
    is_actual   INTEGER NOT NULL CHECK (is_actual IN (0, 1))
);

CREATE TABLE dim_source (
    source_id  INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES dim_company (company_id),
    doc_type   TEXT NOT NULL CHECK (doc_type IN
        ('model', 'audited_fs', 'annual_report', 'interim_fs', 'csv', 'secondary_note')),
    file_name  TEXT NOT NULL,
    page_ref   TEXT,
    as_of_date TEXT,
    vintage_note TEXT,
    sha256     TEXT
);

CREATE TABLE fact_financials (
    company_id  INTEGER NOT NULL REFERENCES dim_company (company_id),
    fiscal_year INTEGER NOT NULL REFERENCES dim_period (fiscal_year),
    line_item   TEXT NOT NULL,
    value_idr_mn REAL NOT NULL,
    is_forecast INTEGER NOT NULL DEFAULT 0 CHECK (is_forecast IN (0, 1)),
    scenario    TEXT NOT NULL DEFAULT 'actual' CHECK (scenario IN ('actual', 'base')),
    source_id   INTEGER NOT NULL REFERENCES dim_source (source_id),
    PRIMARY KEY (company_id, fiscal_year, line_item, scenario)
);

CREATE TABLE fact_ratios (
    company_id  INTEGER NOT NULL REFERENCES dim_company (company_id),
    fiscal_year INTEGER NOT NULL REFERENCES dim_period (fiscal_year),
    ratio_code  TEXT NOT NULL,
    value_pct   REAL NOT NULL,
    basis       TEXT NOT NULL CHECK (basis IN
        ('consolidated_derived', 'bank_only_reported', 'amrt_historical_sp')),
    source_id   INTEGER NOT NULL REFERENCES dim_source (source_id),
    PRIMARY KEY (company_id, fiscal_year, ratio_code, basis)
);

CREATE TABLE fact_valuation (
    company_id          INTEGER NOT NULL REFERENCES dim_company (company_id),
    valuation_date      TEXT NOT NULL,       -- the price snapshot date
    method              TEXT NOT NULL
        CHECK (method IN ('dcf_base', 'dcf_bull', 'dcf_bear', 'relative', 'target_5050')),
    value_per_share_idr REAL NOT NULL,
    price_anchor_idr    REAL NOT NULL,
    price_date          TEXT NOT NULL,
    is_primary          INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    source_id           INTEGER NOT NULL REFERENCES dim_source (source_id),
    PRIMARY KEY (company_id, valuation_date, method)
);

CREATE TABLE fact_analyst_targets (
    target_id      INTEGER PRIMARY KEY,
    company_id     INTEGER NOT NULL REFERENCES dim_company (company_id),
    broker         TEXT NOT NULL,
    analyst        TEXT,
    rating         TEXT,
    target_idr     REAL NOT NULL,
    method_stated  TEXT,
    call_date      TEXT NOT NULL,
    horizon        TEXT,
    is_fundamental INTEGER NOT NULL CHECK (is_fundamental IN (0, 1)),
    source_url     TEXT,
    verified       INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
    source_id      INTEGER NOT NULL REFERENCES dim_source (source_id)
);

-- Derived ratios stay in a view so the formula is visible in SQL.
CREATE VIEW v_ratio_derived AS
SELECT f.company_id,
       f.fiscal_year,
       'roe_attributable_pct' AS ratio_code,
       ROUND(100.0 * ni.value_idr_mn / eq.value_idr_mn, 2) AS value_pct
FROM fact_financials f
JOIN fact_financials ni
  ON ni.company_id = f.company_id AND ni.fiscal_year = f.fiscal_year
 AND ni.line_item = 'net_income_owners' AND ni.scenario = 'actual'
JOIN fact_financials eq
  ON eq.company_id = f.company_id AND eq.fiscal_year = f.fiscal_year
 AND eq.line_item = 'total_equity_owners' AND eq.scenario = 'actual'
WHERE f.line_item = 'total_assets' AND f.scenario = 'actual';

CREATE VIEW v_valuation_grid AS
SELECT company_id, method, value_per_share_idr, price_anchor_idr, price_date, is_primary
FROM fact_valuation;

CREATE VIEW v_market_snapshot AS
SELECT company_id, method, value_per_share_idr, price_anchor_idr,
       ROUND(100.0 * (value_per_share_idr / price_anchor_idr - 1), 1) AS upside_pct,
       price_date
FROM fact_valuation WHERE is_primary = 1;
