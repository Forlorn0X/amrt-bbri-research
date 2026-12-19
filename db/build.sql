-- AMRT & BBRI research database: schema v2.
-- Owner: Forge. Rebuild is idempotent: this file drops and recreates everything.
--
-- Units: statement values are IDR million; ratios are percent (18.93 = 18.93%).
-- Every fact row carries source_id and a locator, so a number is traceable to a document and page.
--
-- v2 changes (review):
--   1. price is its own dimension (dim_price); fact_valuation holds no price and no upside
--   2. fact_valuation gets a surrogate valuation_id
--   3. period_id is unambiguous: '2026FY', '2026H1' (never a bare year)
--   4. is_audited lives on fact_financials, per row
--   5. fact_analyst_targets has an autoincrement key and a natural unique key
--   6. fiscal_year is a derived column in the facts, so a query can never read a year
--      that disagrees with period_id

PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_valuation_priced;
DROP VIEW IF EXISTS v_price_primary;
DROP VIEW IF EXISTS v_market_snapshot;
DROP VIEW IF EXISTS v_valuation_grid;
DROP VIEW IF EXISTS v_ratio_derived;
DROP TABLE IF EXISTS fact_analyst_targets;
DROP TABLE IF EXISTS fact_valuation;
DROP TABLE IF EXISTS fact_ratios;
DROP TABLE IF EXISTS fact_financials;
DROP TABLE IF EXISTS dim_price;
DROP TABLE IF EXISTS dim_source;
DROP TABLE IF EXISTS dim_period;
DROP TABLE IF EXISTS dim_company;

-- ---------------------------------------------------------------- dimensions
CREATE TABLE dim_company (
    company_id INTEGER PRIMARY KEY,
    ticker     TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    sector     TEXT NOT NULL,
    currency   TEXT NOT NULL DEFAULT 'IDR' CHECK (currency = 'IDR')
);

CREATE TABLE dim_period (
    period_id   TEXT PRIMARY KEY,             -- '2025FY', '2026H1'
    fiscal_year INTEGER NOT NULL,
    period_type TEXT NOT NULL CHECK (period_type IN ('FY', 'H1', 'Q1', 'Q3')),
    is_actual   INTEGER NOT NULL CHECK (is_actual IN (0, 1)),
    UNIQUE (fiscal_year, period_type),         -- one row per year and period type
    -- A bare year is not a period. The format check holds even when a reader
    -- opens the file without PRAGMA foreign_keys.
    CHECK (period_id GLOB '[0-9][0-9][0-9][0-9]FY'
        OR period_id GLOB '[0-9][0-9][0-9][0-9]H1'
        OR period_id GLOB '[0-9][0-9][0-9][0-9]Q1'
        OR period_id GLOB '[0-9][0-9][0-9][0-9]Q3')
);

CREATE TABLE dim_source (
    source_id  INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES dim_company (company_id),
    doc_type   TEXT NOT NULL CHECK (doc_type IN
        ('model', 'audited_fs', 'annual_report', 'interim_fs', 'csv', 'market_data', 'secondary_note')),
    file_name  TEXT NOT NULL,
    page_ref   TEXT,
    as_of_date TEXT,
    vintage_note TEXT,
    sha256     TEXT
);

-- Price is a fact about a date, not a property of a valuation method.
-- Two anchors are stored; exactly one is primary per company (enforced by the index below).
CREATE TABLE dim_price (
    company_id INTEGER NOT NULL REFERENCES dim_company (company_id),
    as_of_date TEXT    NOT NULL,
    price_idr  REAL    NOT NULL CHECK (price_idr > 0),
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    source_id  INTEGER NOT NULL REFERENCES dim_source (source_id),
    PRIMARY KEY (company_id, as_of_date)
);

CREATE UNIQUE INDEX ux_price_one_primary
    ON dim_price (company_id)
    WHERE is_primary = 1;

-- ---------------------------------------------------------------- facts
CREATE TABLE fact_financials (
    company_id  INTEGER NOT NULL REFERENCES dim_company (company_id),
    period_id   TEXT    NOT NULL REFERENCES dim_period (period_id),
    line_item   TEXT    NOT NULL,
    value_idr_mn REAL   NOT NULL,
    is_forecast INTEGER NOT NULL DEFAULT 0 CHECK (is_forecast IN (0, 1)),
    scenario    TEXT    NOT NULL DEFAULT 'actual' CHECK (scenario IN ('actual', 'base', 'bull', 'bear')),
    is_audited  INTEGER NOT NULL DEFAULT 0 CHECK (is_audited IN (0, 1)),
    page_ref    TEXT,
    source_id   INTEGER NOT NULL REFERENCES dim_source (source_id),
    -- Derived, never inserted: one source of truth is period_id.
    fiscal_year INTEGER GENERATED ALWAYS AS (CAST(substr(period_id, 1, 4) AS INTEGER)) VIRTUAL,
    PRIMARY KEY (company_id, period_id, line_item, scenario)
);

CREATE TABLE fact_ratios (
    company_id  INTEGER NOT NULL REFERENCES dim_company (company_id),
    period_id   TEXT    NOT NULL REFERENCES dim_period (period_id),
    ratio_code  TEXT    NOT NULL,
    value_pct   REAL    NOT NULL,
    basis       TEXT    NOT NULL CHECK (basis IN
        ('consolidated_derived', 'bank_only_reported', 'amrt_historical_sp')),
    source_id   INTEGER NOT NULL REFERENCES dim_source (source_id),
    fiscal_year INTEGER GENERATED ALWAYS AS (CAST(substr(period_id, 1, 4) AS INTEGER)) VIRTUAL,
    PRIMARY KEY (company_id, period_id, ratio_code, basis)
);

CREATE TABLE fact_valuation (
    valuation_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id          INTEGER NOT NULL REFERENCES dim_company (company_id),
    as_of_date          TEXT    NOT NULL,      -- the valuation vintage, not a price date
    method              TEXT    NOT NULL
        CHECK (method IN ('dcf_base', 'dcf_bull', 'dcf_bear', 'relative', 'target_5050')),
    value_per_share_idr REAL    NOT NULL CHECK (value_per_share_idr > 0),
    source_id           INTEGER NOT NULL REFERENCES dim_source (source_id),
    UNIQUE (company_id, method, as_of_date)
);

CREATE TABLE fact_analyst_targets (
    target_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id     INTEGER NOT NULL REFERENCES dim_company (company_id),
    broker         TEXT NOT NULL,
    analyst        TEXT,
    rating         TEXT,
    target_idr     REAL NOT NULL CHECK (target_idr > 0),
    method_stated  TEXT,
    call_date      TEXT NOT NULL,
    horizon        TEXT,
    is_fundamental INTEGER NOT NULL CHECK (is_fundamental IN (0, 1)),
    source_url     TEXT,
    verified       INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
    source_id      INTEGER NOT NULL REFERENCES dim_source (source_id),
    UNIQUE (company_id, broker, analyst, call_date)
);

-- ---------------------------------------------------------------- views
-- The one price the report shows. Upside is computed here, never stored.
CREATE VIEW v_price_primary AS
SELECT p.company_id, p.as_of_date AS price_date, p.price_idr, p.source_id
FROM dim_price p
WHERE p.is_primary = 1;

CREATE VIEW v_valuation_priced AS
SELECT v.valuation_id,
       v.company_id,
       v.method,
       v.as_of_date,
       v.value_per_share_idr,
       pr.price_idr,
       pr.price_date,
       ROUND(100.0 * (v.value_per_share_idr / pr.price_idr - 1), 2) AS upside_pct
FROM fact_valuation v
JOIN v_price_primary pr USING (company_id);

CREATE VIEW v_market_snapshot AS
SELECT company_id, price_date, price_idr
FROM v_price_primary;
