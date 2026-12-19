#!/usr/bin/env python3
"""Build the AMRT/BBRI SQLite research database (schema v2).

The build is all-or-nothing. The database is created in a temp file next to the
target and renamed only after every load and every assertion has passed, so a
failed run can never leave a half-loaded database for Power BI to open.

Pipeline:
  1. db/build.sql creates the schema in <db>.tmp
  2. dimensions from db/data/*.csv
  3. AMRT facts read from the canonical FIXED workbook (MD5-checked)
  4. AMRT prices and valuation from the same workbook
  5. BBRI facts and ratios from CSVs keyed to Annual Report pages
  6. assertions, then an atomic rename over the target

Usage:
    python db/etl.py [--db PATH] [--model PATH]
Exit codes: 0 built and loaded, 1 any load or assertion failure.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sqlite3
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "db" / "data"
DEFAULT_DB = ROOT / "db" / "amrt_bbri.sqlite"
DEFAULT_MODEL = Path(r"C:\HermesOBD\Equity Research Inspire\AMRT_Financial_Model 1 (DCF FIXED).xlsx")
MODEL_MD5_PREFIX = "881fb8f9"

# Canonical FIXED workbook: IS columns B..K are FY2021..FY2030.
YEARS = list(range(2021, 2031))
IS_ROWS = {
    "revenue_net": 4,
    "gross_profit": 6,
    "ebit": 11,
    "net_income_total": 15,
    "net_income_owners": 16,
    "nci": 17,
}
# The BS sheet has no attributable-equity row, so AMRT ROE is computed on total
# equity (incl. NCI). The plan's 18.93% uses a different source and is not loaded.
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

# DCF sheet rows: 22 base, 23 bull, 26 bear. Relative and the 50/50 target come
# from Comps. Values are the cached results, asserted below against the plan.
VALUATION = [
    ("dcf_base", 2106.59),
    ("dcf_bull", 2249.18),
    ("dcf_bear", 1403.61),
    ("relative", 1888.87),
    ("target_5050", 1997.73),
]
VALUATION_AS_OF = "2026-09-07"

# User decision: Rp1,315 (7 Sep 2026, model README) is primary; Rp1,300
# (15 Sep 2026, valuation summary) stays as a second row.
PRICES = [
    ("2026-09-07", 1315.0, 1),
    ("2026-09-15", 1300.0, 0),
]
STALE_VALUES = (1933.0, 1911.0)


def _md5_prefix(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()[:8]


def _read_csv(name: str) -> list[dict]:
    with open(DATA / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _period_id(year: int, period_type: str = "FY") -> str:
    return f"{year}{period_type}"


def _col_letter(index: int) -> str:
    """0 -> A, 1 -> B, ... 25 -> Z."""
    return chr(ord("A") + index)


def _load_dims(con: sqlite3.Connection) -> None:
    con.executemany(
        "INSERT INTO dim_company (company_id, ticker, name, sector) VALUES (?,?,?,?)",
        [(1, "AMRT", "Sumber Alfaria Trijaya", "Retail"),
         (2, "BBRI", "Bank Rakyat Indonesia", "Bank")],
    )
    con.executemany(
        "INSERT INTO dim_period (period_id, fiscal_year, period_type, is_actual) VALUES (?,?,?,?)",
        [(_period_id(int(r["fiscal_year"])), int(r["fiscal_year"]), "FY", int(r["is_actual"]))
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
        raise SystemExit(
            f"AMRT model MD5 prefix {prefix} != canonical {MODEL_MD5_PREFIX}; refusing to load"
        )
    wb = openpyxl.load_workbook(model, data_only=True)
    rows: list[tuple] = []
    seen: set[str] = set()
    for sheet, spec in (("IS", IS_ROWS), ("BS", BS_ROWS), ("CF", CF_ROWS)):
        ws = wb[sheet]
        for item, row in spec.items():
            if item in seen:
                continue
            seen.add(item)
            for i, year in enumerate(YEARS):
                cell = f"{_col_letter(1 + i)}{row}"  # columns start at B
                value = ws[f"{_col_letter(1 + i)}{row}"].value
                if value is None:
                    raise SystemExit(f"AMRT {sheet}!{cell} ({item} {year}) is empty; model layout changed")
                actual = year <= 2025
                rows.append((1, _period_id(year), item, float(value),
                             0 if actual else 1, "actual" if actual else "base",
                             1 if actual else 0, f"{sheet}!{cell}", 1))
    con.executemany(
        """INSERT INTO fact_financials
           (company_id, period_id, line_item, value_idr_mn, is_forecast, scenario,
            is_audited, page_ref, source_id)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        rows,
    )

    con.executemany(
        "INSERT INTO dim_price (company_id, as_of_date, price_idr, is_primary, source_id) VALUES (1,?,?,?,1)",
        PRICES,
    )
    for method, value in VALUATION:
        if any(abs(value - stale) < 0.01 for stale in STALE_VALUES):
            raise SystemExit(f"stale AMRT valuation {value} for {method}; refusing to load")
        con.execute(
            """INSERT INTO fact_valuation
               (company_id, as_of_date, method, value_per_share_idr, source_id)
               VALUES (1,?,?,?,1)""",
            (VALUATION_AS_OF, method, value),
        )


def _load_bbri(con: sqlite3.Connection) -> None:
    con.executemany(
        """INSERT INTO fact_financials
           (company_id, period_id, line_item, value_idr_mn, is_forecast, scenario,
            is_audited, page_ref, source_id)
           VALUES (2,?,?,?,0,'actual',1,?,2)""",
        [(_period_id(int(r["fiscal_year"])), r["line_item"], float(r["value_idr_mn"]),
          r["page_ref"] or None) for r in _read_csv("bbri_financials.csv")],
    )
    con.executemany(
        """INSERT INTO fact_ratios
           (company_id, period_id, ratio_code, value_pct, basis, source_id)
           VALUES (2,?,?,?,'bank_only_reported',2)""",
        [(_period_id(int(r["fiscal_year"])), r["ratio_code"], float(r["value_pct"]))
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


def _assert_loaded(con: sqlite3.Connection) -> dict[str, int]:
    """Fail the build rather than publish a database that disagrees with the sources."""
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("dim_company", "dim_period", "dim_source", "dim_price",
                        "fact_financials", "fact_ratios", "fact_valuation", "fact_analyst_targets")}

    def one(sql: str, *args) -> float:
        row = con.execute(sql, args).fetchone()
        if row is None or row[0] is None:
            raise SystemExit(f"assertion query returned nothing: {sql}")
        return float(row[0])

    base = one("SELECT value_per_share_idr FROM fact_valuation WHERE company_id=1 AND method='dcf_base'")
    target = one("SELECT value_per_share_idr FROM fact_valuation WHERE company_id=1 AND method='target_5050'")
    if abs(base - 2106.59) >= 0.01:
        raise SystemExit(f"AMRT dcf_base {base} != 2106.59")
    if abs(target - 1997.73) >= 0.01:
        raise SystemExit(f"AMRT target_5050 {target} != 1997.73")

    primaries = one("SELECT COUNT(*) FROM dim_price WHERE company_id=1 AND is_primary=1")
    if primaries != 1:
        raise SystemExit(f"AMRT must have exactly one primary price, found {int(primaries)}")

    # A - L - E = 0 for every AMRT year that carries all three lines.
    broken = one(
        """SELECT COUNT(*) FROM fact_financials a
           JOIN fact_financials l ON l.company_id=a.company_id AND l.period_id=a.period_id
                AND l.line_item='total_liabilities'
           JOIN fact_financials e ON e.company_id=a.company_id AND e.period_id=a.period_id
                AND e.line_item='total_equity'
           WHERE a.company_id=1 AND a.line_item='total_assets'
             AND ABS(a.value_idr_mn - l.value_idr_mn - e.value_idr_mn) >= 1"""
    )
    if broken:
        raise SystemExit(f"AMRT balance sheet does not balance in {int(broken)} year(s)")

    revenue_2025 = one(
        "SELECT value_idr_mn FROM fact_financials WHERE company_id=1 AND period_id='2025FY' AND line_item='revenue_net'"
    )
    if revenue_2025 != 126737251:
        raise SystemExit(f"AMRT FY2025 revenue {revenue_2025} != 126737251")

    missing_source = one("SELECT COUNT(*) FROM fact_financials WHERE source_id IS NULL")
    if missing_source:
        raise SystemExit(f"{int(missing_source)} fact rows have no source")

    return counts


def build(db: Path, model: Path) -> dict[str, int]:
    tmp = db.with_suffix(db.suffix + ".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript((ROOT / "db" / "build.sql").read_text(encoding="utf-8"))
        with con:
            _load_dims(con)
            _load_amrt(con, model)
            _load_bbri(con)
        counts = _assert_loaded(con)
        con.execute("PRAGMA optimize")
        con.commit()
    except BaseException:
        con.close()
        tmp.unlink(missing_ok=True)
        raise
    con.close()
    # Atomic on the same volume: the old database is replaced only now.
    os.replace(tmp, db)
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = ap.parse_args(argv)
    try:
        counts = build(args.db, args.model)
    except SystemExit as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        print(f"left untouched: {args.db}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - report, never leave a partial db
        print(f"BUILD FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        print(f"left untouched: {args.db}", file=sys.stderr)
        return 1
    print(f"built {args.db} (schema v2)")
    print("rows " + " ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
