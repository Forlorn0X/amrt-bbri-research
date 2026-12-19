#!/usr/bin/env python3
"""Build the AMRT/BBRI SQLite research database.

Pipeline (idempotent, one transaction):
  1. run db/build.sql to drop and recreate the schema
  2. load dim tables from db/data/*.csv
  3. load AMRT facts by reading the canonical FIXED workbook directly
  4. load BBRI facts and ratios from CSVs keyed from the 2025 Annual Report
  5. load valuation rows with an assertion against the stale Rp1,933 vintage

Usage:
    python db/etl.py [--db PATH] [--model PATH] [--check-only]
Exit codes: 0 built and loaded, 1 assertion or load failure.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sqlite3
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "db" / "data"
DEFAULT_DB = ROOT / "db" / "amrt_bbri.sqlite"
DEFAULT_MODEL = Path(r"C:\HermesOBD\Equity Research Inspire\AMRT_Financial_Model 1 (DCF FIXED).xlsx")
MODEL_MD5_PREFIX = "881fb8f9"

# Workbook cells of the canonical FIXED model, verified by reading them.
IS_YEARS = list(range(2021, 2031))  # IS row 3, columns B..K
IS_ROWS = {
    "revenue_net": 4,
    "gross_profit": 6,
    "ebit": 11,
    "net_income_total": 15,
    "net_income_owners": 16,
    "nci": 17,
}
# The BS sheet has no attributable-equity row (only total equity), so
# total_equity_owners is not loaded for AMRT and ROE is computed on total equity.
BS_ROWS = {
    "cash": 4,
    "trade_receivables": 5,
    "inventories": 6,
    "total_assets": 10,
    "trade_payables": 11,
    "total_liabilities": 13,
    "total_equity": 14,
}
CF_ROWS = {"net_income_total": 4, "da": 5, "operating_cash_flow": 7, "capex": 8, "dividends": 12}

# Valuation outputs from the DCF sheet (row 22 base, 23 bull, 26 bear) and the
# 50/50 target / relative value from Comps. Price anchors: 1,315 (7 Sep 2026,
# model README) and 1,300 (15 Sep 2026, valuation summary).
VALUATION = [
    ("2026-09-07", "dcf_base", 2106.59, 1315.0, 0),
    ("2026-09-07", "dcf_bull", 2249.18, 1315.0, 0),
    ("2026-09-07", "dcf_bear", 1403.61, 1315.0, 0),
    ("2026-09-07", "relative", 1888.87, 1315.0, 0),
    ("2026-09-07", "target_5050", 1997.73, 1315.0, 0),
    ("2026-09-15", "dcf_base", 2106.59, 1300.0, 0),
    ("2026-09-15", "dcf_bull", 2249.18, 1300.0, 0),
    ("2026-09-15", "dcf_bear", 1403.61, 1300.0, 0),
    ("2026-09-15", "relative", 1888.87, 1300.0, 0),
    ("2026-09-15", "target_5050", 1997.73, 1300.0, 1),
]
STALE_VALUES = (1933.0, 1911.0)


def _md5_prefix(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()[:8]


def _read_csv(name: str) -> list[dict]:
    with open(DATA / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _load_dims(con: sqlite3.Connection) -> None:
    con.executemany(
        "INSERT INTO dim_company (company_id, ticker, name, sector) VALUES (?,?,?,?)",
        [(1, "AMRT", "Sumber Alfaria Trijaya", "Retail"),
         (2, "BBRI", "Bank Rakyat Indonesia", "Bank")],
    )
    con.executemany(
        "INSERT INTO dim_period (period_id, fiscal_year, period_type, is_actual) VALUES (?,?,?,?)",
        [(int(r["fiscal_year"]), int(r["fiscal_year"]), "FY", int(r["is_actual"]))
         for r in _read_csv("dim_period.csv")],
    )
    con.executemany(
        """INSERT INTO dim_source
           (source_id, company_id, doc_type, file_name, page_ref, as_of_date, vintage_note, sha256)
           VALUES (?,?,?,?,?,?,?,?)""",
        [(int(r["source_id"]), int(r["company_id"]), r["doc_type"], r["file_name"],
          r["page_ref"] or None, r["as_of_date"] or None, r["vintage_note"] or None,
          r["sha256"] or None) for r in _read_csv("dim_source.csv")],
    )


def _load_amrt(con: sqlite3.Connection, model: Path) -> None:
    if not model.exists():
        raise SystemExit(f"AMRT model not found: {model}")
    prefix = _md5_prefix(model)
    if prefix != MODEL_MD5_PREFIX:
        raise SystemExit(f"AMRT model MD5 prefix {prefix} != canonical {MODEL_MD5_PREFIX}; refusing to load")
    wb = openpyxl.load_workbook(model, data_only=True)
    rows = []
    seen: set[str] = set()
    for sheet, spec in (("IS", IS_ROWS), ("BS", BS_ROWS), ("CF", CF_ROWS)):
        ws = wb[sheet]
        for item, row in spec.items():
            if item in seen:
                continue
            seen.add(item)
            for i, year in enumerate(IS_YEARS):
                value = ws.cell(row=row, column=2 + i).value
                if value is None:
                    raise SystemExit(f"AMRT {sheet}!{item} {year} is empty; model layout changed")
                rows.append((1, year, item, float(value), 0 if year <= 2025 else 1,
                             "actual" if year <= 2025 else "base", 1))
    con.executemany(
        """INSERT INTO fact_financials
           (company_id, fiscal_year, line_item, value_idr_mn, is_forecast, scenario, source_id)
           VALUES (?,?,?,?,?,?,?)""",
        rows,
    )
    for valuation_date, method, value, price, primary in VALUATION:
        if any(abs(value - stale) < 0.01 for stale in STALE_VALUES):
            raise SystemExit(f"stale AMRT valuation {value} for {method}; refusing to load")
        con.execute(
            """INSERT INTO fact_valuation
               (company_id, valuation_date, method, value_per_share_idr, price_anchor_idr,
                price_date, is_primary, source_id)
               VALUES (1,?,?,?,?,?,?,1)""",
            (valuation_date, method, value, price, valuation_date, primary),
        )
    base = con.execute(
        "SELECT value_per_share_idr FROM fact_valuation WHERE company_id=1 AND method='dcf_base' LIMIT 1"
    ).fetchone()[0]
    target = con.execute(
        "SELECT value_per_share_idr FROM fact_valuation WHERE company_id=1 AND method='target_5050' LIMIT 1"
    ).fetchone()[0]
    assert abs(base - 2106.59) < 0.01, base
    assert abs(target - 1997.73) < 0.01, target


def _load_bbri(con: sqlite3.Connection) -> None:
    con.executemany(
        """INSERT INTO fact_financials
           (company_id, fiscal_year, line_item, value_idr_mn, is_forecast, scenario, source_id)
           VALUES (2,?,?,?,0,'actual',2)""",
        [(int(r["fiscal_year"]), r["line_item"], float(r["value_idr_mn"]))
         for r in _read_csv("bbri_financials.csv")],
    )
    con.executemany(
        """INSERT INTO fact_ratios
           (company_id, fiscal_year, ratio_code, value_pct, basis, source_id)
           VALUES (2,?,?,?,'bank_only_reported',2)""",
        [(int(r["fiscal_year"]), r["ratio_code"], float(r["value_pct"]))
         for r in _read_csv("bbri_ratios.csv")],
    )
    con.executemany(
        """INSERT INTO fact_analyst_targets
           (company_id, broker, analyst, rating, target_idr, method_stated, call_date,
            horizon, is_fundamental, source_url, verified, source_id)
           VALUES (2,?,?,?,?,?,?,?,?,?,1,3)""",
        [(r["broker"], r["analyst"] or None, r["rating"] or None, float(r["target_idr"]),
          r["method_stated"] or None, r["call_date"], r["horizon"], int(r["is_fundamental"]),
          r["source_url"] or None) for r in _read_csv("bbri_analyst_targets.csv")],
    )


def build(db: Path, model: Path) -> None:
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript((ROOT / "db" / "build.sql").read_text(encoding="utf-8"))
        with con:
            _load_dims(con)
            _load_amrt(con, model)
            _load_bbri(con)
        counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("dim_company", "dim_period", "dim_source", "fact_financials",
                            "fact_ratios", "fact_valuation", "fact_analyst_targets")}
        print(f"built {db}")
        print("rows " + " ".join(f"{k}={v}" for k, v in counts.items()))
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = ap.parse_args(argv)
    build(args.db, args.model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
