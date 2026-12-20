"""Tests for the AMRT/BBRI SQLite research database (schema v2).

Layers, in order of what they prove:
1. Committed artifact (db/amrt_bbri.sqlite): the schema is exactly what
   db/build.sql produces, the file passes integrity checks, row counts match the
   source set, and every plan section 3.2 / acceptance anchor holds (with
   tolerances where the value comes from a float workbook cell).
2. Gates and saved queries: db/checks.sql passes in full through db/checks.py,
   all 8 queries in db/queries/ run and return rows, and each query's numbers are
   checked against the plan (including the Rp4,055 median and anchor upsides).
3. Clean build from committed CSVs: schema + dimensions + BBRI facts/ratios/
   targets built only from db/data/*.csv and db/build.sql (no workbook needed;
   this is the layer CI can always rebuild).
4. Full rebuild from the canonical workbook: runs when the read-only source is
   mounted (AMRT_MODEL env var, or the workbook beside the repo) and compares
   every table and every query result against the committed database. Skipped
   where the workbook is absent.

Tests never write to the repository database: tamper tests copy it to tmp_path.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import sqlite3
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "amrt_bbri.sqlite"
BUILD_SQL = ROOT / "db" / "build.sql"
QUERY_DIR = ROOT / "db" / "queries"
DATA = ROOT / "db" / "data"
MODEL = Path(os.environ.get(
    "AMRT_MODEL",
    "AMRT_Financial_Model 1 (DCF FIXED).xlsx",
))

if str(ROOT / "db") not in sys.path:
    sys.path.insert(0, str(ROOT / "db"))
import checks  # noqa: E402
import run_queries  # noqa: E402

TABLES = [
    "dim_company", "dim_period", "dim_source", "dim_price",
    "fact_financials", "fact_ratios", "fact_valuation", "fact_analyst_targets",
]
EXPECTED_COUNTS = {
    "dim_company": 2, "dim_period": 10, "dim_source": 4, "dim_price": 2,
    "fact_financials": 250, "fact_ratios": 60, "fact_valuation": 5,
    "fact_analyst_targets": 10,
}
CSV_ONLY_COUNTS = {
    "dim_company": 2, "dim_period": 10, "dim_source": 4, "dim_price": 0,
    "fact_financials": 80, "fact_ratios": 60, "fact_valuation": 0,
    "fact_analyst_targets": 10,
}

# Plan section 2.1: AMRT FY2025 (audited) from the FIXED model IS/BS/CF sheets.
AMRT_FY2025 = {
    "revenue_net": 126737251, "gross_profit": 27756247, "ebit": 4562395,
    "net_income_total": 3558789, "net_income_owners": 3410889, "nci": 147900,
    "cash": 4679823, "trade_receivables": 3201447, "inventories": 13347489,
    "total_assets": 42579101, "trade_payables": 14156452,
    "total_liabilities": 23196204, "total_equity": 19382897,
    "da": 4501264, "operating_cash_flow": 7674891, "capex": 2555332,
    "dividends": 1489560,
}

# Plan section 2.3: BBRI FY2025 consolidated, BRI Annual Report 2025 pp. 26-29.
BBRI_FY2025 = {
    "total_interest_sharia_income": 207783368, "nii": 150498429,
    "net_income_total": 57132365, "net_income_owners": 56652384,
    "gross_loans": 1521485857, "loan_allowance": 83058656,
    "deposits": 1466843839, "total_assets": 2135371105,
    "total_equity": 330941434, "total_equity_owners": 324033858,
    "nci": 6907576, "provision_expense": 46723647, "opex": 88446886,
    "operating_income": 73247881, "pretax_income": 72792819, "eps": 376,
}

# Plan section 2.2: AMRT valuation outputs and the chosen primary anchor (Rp1,315).
AMRT_VALUATION = {
    "dcf_base": 2106.59, "dcf_bull": 2249.18, "dcf_bear": 1403.61,
    "relative": 1888.87, "target_5050": 1997.73,
}
PRIMARY_PRICE = 1315.0
PRIMARY_DATE = "2026-09-07"


def _val(con: sqlite3.Connection, sql: str, params: tuple = ()):
    row = con.execute(sql, params).fetchone()
    assert row is not None, f"no row for: {sql}"
    return row[0]


def _count(con: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    return int(_val(con, sql, params))


def _schema(path: Path) -> dict[tuple[str, str], str]:
    con = sqlite3.connect(path)
    try:
        out = {}
        for kind, name, sql in con.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' AND sql IS NOT NULL"
        ):
            out[(kind, name)] = " ".join(sql.replace("IF NOT EXISTS ", "").split())
        return out
    finally:
        con.close()


# --------------------------------------------------------------------------- fixtures

@pytest.fixture(scope="module")
def db():
    assert DB.exists(), f"committed database missing: {DB}"
    con = sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro", uri=True)
    yield con
    con.close()


@pytest.fixture(scope="module")
def csv_build(tmp_path_factory):
    """Schema + dimensions + BBRI built only from committed CSVs (no workbook)."""
    import etl  # needs openpyxl; imported here so DB-only tests do not depend on it

    path = tmp_path_factory.mktemp("csv_build") / "bbri_only.sqlite"
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(BUILD_SQL.read_text(encoding="utf-8"))
    with con:
        etl._load_dims(con)
        etl._load_bbri(con)
    yield con, path
    con.close()


@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    """Full clean-room rebuild from the canonical workbook, when it is mounted."""
    if not MODEL.exists():
        pytest.skip(f"canonical AMRT workbook not mounted at {MODEL}; "
                    "full rebuild runs only where the read-only source exists")
    import etl

    path = tmp_path_factory.mktemp("full_build") / "amrt_bbri.sqlite"
    counts = etl.build(path, MODEL)
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    yield con, path, counts
    con.close()


@pytest.fixture(scope="module")
def query_results(db):
    return run_queries.run_queries(DB)


# --------------------------------------------------------------------------- 1. schema / integrity

def test_committed_schema_is_exactly_build_sql(db, tmp_path):
    fresh = tmp_path / "fresh.sqlite"
    con = sqlite3.connect(fresh)
    con.executescript(BUILD_SQL.read_text(encoding="utf-8"))
    con.close()
    assert _schema(DB) == _schema(fresh)


def test_committed_database_integrity(db):
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("table", TABLES)
def test_committed_row_counts(db, table):
    assert _count(db, f"SELECT COUNT(*) FROM {table}") == EXPECTED_COUNTS[table]


def test_no_null_values_or_line_items(db):
    assert _count(db, "SELECT COUNT(*) FROM fact_financials "
                      "WHERE value_idr_mn IS NULL OR line_item IS NULL OR TRIM(line_item) = ''") == 0
    assert _count(db, "SELECT COUNT(*) FROM fact_ratios "
                      "WHERE value_pct IS NULL OR TRIM(ratio_code) = ''") == 0
    assert _count(db, "SELECT COUNT(*) FROM fact_financials WHERE is_forecast = 0") == 165
    assert _count(db, "SELECT COUNT(*) FROM fact_financials WHERE is_forecast = 1") == 85
    assert _count(db, "SELECT COUNT(*) FROM fact_financials "
                      "WHERE is_forecast = 1 AND (company_id <> 1 OR fiscal_year <= 2025)") == 0


def test_upside_percentage_is_never_stored(db):
    for table in TABLES:
        columns = [r[1].lower() for r in db.execute(f"PRAGMA table_info({table})")]
        assert columns, table
        assert not any("upside" in c for c in columns), f"{table} stores an upside column"


# --------------------------------------------------------------------------- 2. plan section 3.2 anchors

@pytest.mark.parametrize("line_item,expected", sorted(AMRT_FY2025.items()))
def test_amrt_fy2025_facts(db, line_item, expected):
    got = _val(db, "SELECT value_idr_mn FROM fact_financials "
                   "WHERE company_id = 1 AND period_id = '2025FY' AND line_item = ? "
                   "AND scenario = 'actual'", (line_item,))
    assert got == pytest.approx(expected, abs=0.5)


@pytest.mark.parametrize("line_item,expected", sorted(BBRI_FY2025.items()))
def test_bbri_fy2025_facts(db, line_item, expected):
    got = _val(db, "SELECT value_idr_mn FROM fact_financials "
                   "WHERE company_id = 2 AND period_id = '2025FY' AND line_item = ?", (line_item,))
    assert got == pytest.approx(expected, abs=0.5)


def test_amrt_forecast_first_year_matches_plan(db):
    # Plan section 2.1: 2026E net revenue 136,242,545 and EBIT 4,904,732.
    rev = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 "
                   "AND period_id = '2026FY' AND line_item = 'revenue_net'")
    ebit = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 "
                    "AND period_id = '2026FY' AND line_item = 'ebit'")
    assert rev == pytest.approx(136242545, abs=0.5)
    assert ebit == pytest.approx(4904732, abs=0.5)
    assert _count(db, "SELECT COUNT(*) FROM fact_financials WHERE company_id = 1 "
                      "AND is_forecast = 1 AND scenario = 'base' AND is_audited = 0") == 85


def test_actual_vs_attributable_net_income_are_separate_rows(db):
    # Forge's correction: AMRT 2025 net income total 3,558,789 must not replace
    # attributable net income 3,410,889 (the two plan lines differ by NCI 147,900).
    total = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 "
                     "AND period_id = '2025FY' AND line_item = 'net_income_total'")
    attributable = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 "
                            "AND period_id = '2025FY' AND line_item = 'net_income_owners'")
    nci = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 1 "
                   "AND period_id = '2025FY' AND line_item = 'nci'")
    assert total == pytest.approx(attributable + nci, abs=0.5)
    assert total != attributable


def test_bbri_2021_nii_anchor(db):
    nii = _val(db, "SELECT value_idr_mn FROM fact_financials "
                   "WHERE company_id = 2 AND period_id = '2021FY' AND line_item = 'nii'")
    assert nii == pytest.approx(114094429, abs=0.5)


def test_amrt_balance_sheet_identity_all_years(db):
    rows = db.execute(
        "SELECT a.period_id, a.value_idr_mn, l.value_idr_mn, e.value_idr_mn "
        "FROM fact_financials a "
        "JOIN fact_financials l ON l.company_id = a.company_id AND l.period_id = a.period_id "
        "     AND l.line_item = 'total_liabilities' "
        "JOIN fact_financials e ON e.company_id = a.company_id AND e.period_id = a.period_id "
        "     AND e.line_item = 'total_equity' "
        "WHERE a.company_id = 1 AND a.line_item = 'total_assets' "
        "ORDER BY a.period_id"
    ).fetchall()
    assert [r[0] for r in rows] == [f"{year}FY" for year in range(2021, 2031)]
    for period, assets, liabilities, equity in rows:
        assert assets - liabilities - equity == pytest.approx(0.0, abs=1.0), period


def test_bbri_equity_identity_all_years(db):
    # BBRI consolidated total liabilities are not a loaded line, so the checkable
    # identity is attributable equity + NCI = total equity, all 5 years.
    rows = db.execute(
        "SELECT eq.period_id, eq.value_idr_mn, o.value_idr_mn, n.value_idr_mn "
        "FROM fact_financials eq "
        "JOIN fact_financials o ON o.company_id = eq.company_id AND o.period_id = eq.period_id "
        "     AND o.line_item = 'total_equity_owners' AND o.scenario = 'actual' "
        "JOIN fact_financials n ON n.company_id = eq.company_id AND n.period_id = eq.period_id "
        "     AND n.line_item = 'nci' AND n.scenario = 'actual' "
        "WHERE eq.company_id = 2 AND eq.line_item = 'total_equity' AND eq.scenario = 'actual' "
        "ORDER BY eq.period_id"
    ).fetchall()
    assert [r[0] for r in rows] == [f"{year}FY" for year in range(2021, 2026)]
    for period, total, owners, nci in rows:
        assert owners + nci == pytest.approx(total, abs=1.0), period


def test_amrt_roe_on_total_equity(db):
    got = _val(db, "SELECT 100.0 * ni.value_idr_mn / eq.value_idr_mn "
                   "FROM fact_financials ni, fact_financials eq "
                   "WHERE ni.company_id = 1 AND ni.period_id = '2025FY' "
                   "AND ni.line_item = 'net_income_owners' "
                   "AND eq.company_id = 1 AND eq.period_id = '2025FY' "
                   "AND eq.line_item = 'total_equity'")
    assert got == pytest.approx(17.60, abs=0.005)


def test_no_stale_valuation_vintage(db):
    for stale in (1933.0, 1911.0):
        assert _count(db, "SELECT COUNT(*) FROM fact_valuation "
                          "WHERE ABS(value_per_share_idr - ?) < 0.01", (stale,)) == 0
    # Rp77.45T EV expressed in IDR million is 77,450,000; it must appear nowhere.
    assert _count(db, "SELECT COUNT(*) FROM fact_financials "
                      "WHERE ABS(value_idr_mn - 77450000.0) < 1") == 0


def test_amrt_valuation_anchors(db):
    rows = dict(db.execute(
        "SELECT method, value_per_share_idr FROM fact_valuation WHERE company_id = 1"
    ).fetchall())
    assert set(rows) == set(AMRT_VALUATION)
    assert len(rows) == 5  # one row per method, not per price snapshot
    for method, expected in AMRT_VALUATION.items():
        assert rows[method] == pytest.approx(expected, abs=0.01), method
    # The 50/50 target is half DCF base plus half relative value.
    assert rows["target_5050"] == pytest.approx(
        0.5 * (rows["dcf_base"] + rows["relative"]), abs=0.01
    )


def test_price_anchors_and_primary(db):
    rows = db.execute(
        "SELECT company_id, as_of_date, price_idr, is_primary FROM dim_price "
        "ORDER BY company_id, as_of_date"
    ).fetchall()
    assert rows == [
        (1, "2026-09-07", pytest.approx(1315.0, abs=0.005), 1),
        (1, "2026-09-15", pytest.approx(1300.0, abs=0.005), 0),
    ]
    assert db.execute(
        "SELECT company_id, price_idr, price_date FROM v_price_primary"
    ).fetchall() == [(1, pytest.approx(PRIMARY_PRICE, abs=0.005), PRIMARY_DATE)]


def test_upside_is_computed_against_the_chosen_anchor(db):
    rows = db.execute(
        "SELECT method, price_idr, price_date, upside_pct FROM v_valuation_priced "
        "WHERE company_id = 1"
    ).fetchall()
    assert len(rows) == 5
    priced = {method: (price, date, upside) for method, price, date, upside in rows}
    assert set(priced) == set(AMRT_VALUATION)
    for method, value in AMRT_VALUATION.items():
        price, date, upside = priced[method]
        assert price == pytest.approx(PRIMARY_PRICE, abs=0.005), method
        assert date == PRIMARY_DATE, method
        assert upside == pytest.approx(round(100.0 * (value / PRIMARY_PRICE - 1), 2),
                                       abs=0.005), method
    assert priced["dcf_base"][2] == pytest.approx(60.20, abs=0.005)
    assert priced["dcf_bear"][2] == pytest.approx(6.74, abs=0.005)
    # No row stores a value computed against the non-primary Rp1,300 snapshot:
    # recomputing every row in SQL from value/price matches to 1e-9.
    mismatches = _count(db, "SELECT COUNT(*) FROM v_valuation_priced v "
                            "WHERE ABS(v.upside_pct - ROUND(100.0 * (v.value_per_share_idr / v.price_idr - 1), 2)) > 1e-9")
    assert mismatches == 0


# --------------------------------------------------------------------------- 2b. gates and queries

def test_all_database_gates_pass_and_cover_the_new_anchors(db):
    results = checks.run_checks(DB)
    errors = [r for r in results if r["error"] is not None]
    failed = [r["name"] for r in results if not r["ok"]]
    assert not errors, errors
    assert not failed, failed
    assert len(results) >= 16
    names = {r["name"] for r in results}
    for required in ("row_counts", "amrt_2025_revenue", "bbri_2025_totals",
                     "one_primary_anchor", "amrt_valuation_anchors",
                     "amrt_primary_anchor", "amrt_upside_on_primary",
                     "bbri_2025_credit_ratios", "forecast_scope"):
        assert required in names, required


def test_gates_fail_on_a_tampered_database(tmp_path, capsys):
    copy = tmp_path / "tampered.sqlite"
    shutil.copyfile(DB, copy)
    con = sqlite3.connect(copy)
    con.execute("UPDATE fact_valuation SET value_per_share_idr = 1933.0 "
                "WHERE company_id = 1 AND method = 'dcf_base'")
    con.execute("UPDATE fact_valuation SET value_per_share_idr = 1911.0 "
                "WHERE company_id = 1 AND method = 'target_5050'")
    con.commit()
    con.close()
    results = checks.run_checks(copy)
    failed = {r["name"] for r in results if r["error"] is not None or not r["ok"]}
    assert {"no_stale_vintage", "amrt_valuation_anchors", "amrt_upside_on_primary"} <= failed
    assert checks.main(["--db", str(copy)]) == 1
    assert "FAILED" in capsys.readouterr().out


def test_cli_exit_code_2_for_missing_database(tmp_path, capsys):
    missing = tmp_path / "nope.sqlite"
    assert checks.main(["--db", str(missing)]) == 2
    assert run_queries.main(["--db", str(missing)]) == 2
    assert not missing.exists()


def test_json_mode_prints_only_the_json_document(capsys):
    assert run_queries.main(["--json"]) == 0
    out, err = capsys.readouterr()
    document = json.loads(out)  # the whole stdout parses: no trailing summary line
    assert sorted(document) == sorted(p.name for p in QUERY_DIR.glob("*.sql"))
    assert "all 8 queries returned rows" in err


def test_out_writes_utf8_json_that_matches_the_committed_sample(tmp_path):
    target = tmp_path / "sample.json"
    assert run_queries.main(["--json", "--out", str(target)]) == 0
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert len(loaded) == 8
    # Read as text: a Windows checkout may hold CRLF, while the fresh run writes LF
    # (.gitattributes keeps the committed file LF on every platform).
    committed = (ROOT / "docs" / "sample-output.json").read_text(encoding="utf-8")
    assert target.read_text(encoding="utf-8") == committed, \
        "docs/sample-output.json is stale; regenerate with run_queries.py --json --out"


def test_out_needs_json(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        run_queries.main(["--out", str(tmp_path / "x.json")])
    assert exc.value.code == 2


def test_every_query_file_is_one_annotated_statement():
    files = sorted(QUERY_DIR.glob("*.sql"))
    assert [f.name for f in files] == [
        "01_amrt_margin_trend.sql", "02_amrt_fcf_vs_ni.sql",
        "03_amrt_valuation_upside.sql", "04_amrt_sensitivity.sql",
        "05_bbri_credit_risk.sql", "06_bbri_profitability_liquidity.sql",
        "07_bbri_targets.sql", "08_cross_company_snapshot.sql",
    ]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert text.lstrip().startswith("--"), f"{path.name}: no header comment"
        code = "\n".join(line for line in text.splitlines()
                         if line.strip() and not line.strip().startswith("--"))
        # Ignore semicolons inside string literals (e.g. a footnote in a label).
        code_no_strings = re.sub(r"'(?:''|[^'])*'", "''", code)
        assert code_no_strings.count(";") == 1 and code_no_strings.rstrip().endswith(";"), \
            f"{path.name}: expected exactly one statement"


def test_all_eight_queries_run_and_return_rows(query_results):
    assert len(query_results) == 8
    for name, res in query_results.items():
        assert res["error"] is None, f"{name}: {res['error']}"
        assert res["rows"], f"{name}: no rows"


def test_no_query_output_contains_a_stale_vintage(query_results):
    forbidden = ("1933", "1911", "77.45")
    for name, res in query_results.items():
        for row in res["rows"]:
            for cell in row:
                text = "" if cell is None else str(cell)
                for token in forbidden:
                    assert token not in text, f"{name} returned {cell!r} (contains {token})"


def test_query_01_margin_trend(query_results):
    res = query_results["01_amrt_margin_trend.sql"]
    assert res["columns"] == ["fiscal_year", "revenue_idr_tn", "ebit_margin_pct",
                              "is_forecast", "revenue_growth_pct"]
    rows = {r[0]: r for r in res["rows"]}
    assert sorted(rows) == list(range(2021, 2031))
    assert rows[2021][4] is None  # no prior year for growth
    assert rows[2023][2] == pytest.approx(4.14, abs=0.005)
    assert rows[2024][2] == pytest.approx(3.45, abs=0.005)
    assert rows[2024][4] == pytest.approx(10.55, abs=0.01)
    assert rows[2025][1] == pytest.approx(126.7, abs=0.05)
    assert rows[2025][2] == pytest.approx(3.60, abs=0.005)
    assert rows[2025][3] == 0 and rows[2025][4] == pytest.approx(7.20, abs=0.01)
    assert rows[2026][3] == 1 and rows[2026][4] == pytest.approx(7.50, abs=0.01)
    assert rows[2030][2] == pytest.approx(4.00, abs=0.005)
    assert rows[2030][3] == 1 and rows[2030][4] == pytest.approx(5.50, abs=0.01)


def test_query_02_fcf_vs_ni(query_results):
    res = query_results["02_amrt_fcf_vs_ni.sql"]
    rows = {r[0]: r for r in res["rows"]}
    assert sorted(rows) == list(range(2021, 2031))
    # Plan section 2.1: FY2025 OCF 7,674,891; capex 2,555,332; D&A 4,501,264.
    assert rows[2025][1:] == pytest.approx((7.7, 3.6, 2.16, 2.02, 3.55), abs=0.011)
    assert rows[2021][3] == pytest.approx(3.23, abs=0.011)
    assert rows[2030][1] == pytest.approx(11.4, abs=0.05)


def test_query_03_valuation_upside(query_results):
    res = query_results["03_amrt_valuation_upside.sql"]
    assert res["columns"] == [
        "method", "valuation_date", "value_per_share_idr", "price_anchor_idr",
        "price_date", "upside_pct", "terminal_value_share_of_ev_pct", "wacc_pct",
    ]
    rows = res["rows"]
    assert [r[0] for r in rows] == ["dcf_bull", "dcf_base", "target_5050", "relative", "dcf_bear"]
    by = {r[0]: r for r in rows}
    for method, value in AMRT_VALUATION.items():
        r = by[method]
        assert r[1] == "2026-09-07"                    # valuation vintage
        assert r[2] == pytest.approx(value, abs=0.01)
        assert r[3] == pytest.approx(1315.0, abs=0.005)  # chosen primary anchor
        assert r[4] == "2026-09-07"                    # explicit price date
        assert r[5] == pytest.approx(round(100.0 * (value / 1315.0 - 1), 2), abs=0.005)
    assert by["dcf_base"][5] == pytest.approx(60.20, abs=0.005)
    assert by["dcf_bear"][5] == pytest.approx(6.74, abs=0.005)
    # Terminal-value share of EV only exists for DCF outputs; base = 64.94 / 84.59.
    assert round(100.0 * 64.94 / 84.59, 1) == 76.8
    assert {m: by[m][6] for m in by} == {
        "dcf_base": 76.8, "dcf_bull": 77.3, "dcf_bear": 71.0,
        "relative": None, "target_5050": None,
    }
    assert {m: by[m][7] for m in by} == {
        "dcf_base": 10.13, "dcf_bull": 10.13, "dcf_bear": 10.13,
        "relative": None, "target_5050": None,
    }


def test_query_04_sensitivity_is_a_clean_pivot(query_results, db):
    res = query_results["04_amrt_sensitivity.sql"]
    assert res["columns"] == [
        "wacc_pct", "fv_g3_5", "fv_g4_0", "fv_g4_5",
        "price_anchor_idr", "price_date", "base_case_below_price",
    ]
    grid = {
        8.0: (2917.32, 3225.45, 3621.62),
        8.5: (2625.54, 2867.53, 3170.02),
        8.8: (2476.94, 2688.61, 2949.51),
        9.0: (2386.89, 2581.28, 2818.86),
        9.5: (2188.09, 2347.13, 2537.99),
        10.13: (1980.37, 2106.59, 2255.22),
    }
    rows = res["rows"]
    assert [r[0] for r in rows] == list(grid)
    for r in rows:
        assert r[1:4] == pytest.approx(grid[r[0]], abs=0.005), r[0]
        assert r[4] == pytest.approx(1315.0, abs=0.005)
        assert r[5] == "2026-09-07"
        assert r[6] == 0  # every cell of the grid (min 1980.37) is above Rp1,315
    centre = {r[0]: r for r in rows}[10.13][2]
    dcf_base = _val(db, "SELECT value_per_share_idr FROM fact_valuation "
                        "WHERE company_id = 1 AND method = 'dcf_base'")
    assert centre == pytest.approx(dcf_base, abs=0.005) == pytest.approx(2106.59, abs=0.01)


def test_query_05_credit_risk(query_results, db):
    res = query_results["05_bbri_credit_risk.sql"]
    rows = {r[0]: r for r in res["rows"]}
    assert sorted(rows) == [2021, 2022, 2023, 2024, 2025]
    assert rows[2021][4] is None and rows[2021][5] is None  # no prior year
    assert rows[2022][3] == pytest.approx(291.54, abs=0.005)
    assert rows[2023][4] == pytest.approx(2.45, abs=0.005)
    assert rows[2025][1:] == pytest.approx((3.29, 0.96, 165.14, 3.25, 11.93, 5.46), abs=0.005)
    # Recompute cost of credit from the consolidated facts (plan: 2022 2.51 ... 2025 3.25).
    for year in (2022, 2023, 2024, 2025):
        prov = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 2 "
                        "AND period_id = ? AND line_item = 'provision_expense'", (f"{year}FY",))
        loans = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 2 "
                         "AND period_id = ? AND line_item = 'gross_loans'", (f"{year}FY",))
        prev = _val(db, "SELECT value_idr_mn FROM fact_financials WHERE company_id = 2 "
                        "AND period_id = ? AND line_item = 'gross_loans'", (f"{year - 1}FY",))
        assert rows[year][4] == pytest.approx(round(100.0 * prov / ((loans + prev) / 2.0), 2),
                                              abs=0.005), year


def test_query_06_profitability_and_liquidity(query_results):
    res = query_results["06_bbri_profitability_liquidity.sql"]
    rows = {r[0]: r for r in res["rows"]}
    assert sorted(rows) == [2021, 2022, 2023, 2024, 2025]
    assert rows[2025][1:] == pytest.approx((6.54, 16.84, 3.26, 91.96, 70.89, 21.06, 38.92),
                                           abs=0.005)


def test_query_07_target_median_is_4055_with_explicit_filters(query_results, db):
    res = query_results["07_bbri_targets.sql"]
    assert res["columns"] == [
        "price_idr", "price_date", "price_basis", "min_target_idr",
        "median_target_idr", "max_target_idr", "n_calls",
        "min_upside_pct", "max_upside_pct",
    ]
    rows = res["rows"]
    assert len(rows) == 1
    price, date, basis, low, median, high, n, low_up, high_up = rows[0]
    primary = db.execute(
        "SELECT price_idr, price_date FROM v_price_primary WHERE company_id = 2"
    ).fetchone()
    if primary is not None:
        # A primary BBRI price loaded into dim_price takes precedence.
        assert price == pytest.approx(primary[0], abs=0.005)
        assert date == primary[1]
        assert "primary anchor in dim_price" in basis
    else:
        assert price == pytest.approx(3180.0, abs=0.005)
        assert date == "2026-09-22"
        assert "secondary" in basis and "not an audited price" in basis
    assert (low, median, high, n) == (3659.0, 4055.0, 4900.0, 8)
    assert low_up == pytest.approx(round(100.0 * (low / price - 1), 1), abs=0.05)
    assert high_up == pytest.approx(round(100.0 * (high / price - 1), 1), abs=0.05)
    if primary is None:
        assert low_up == pytest.approx(15.1, abs=0.05)
        assert high_up == pytest.approx(54.1, abs=0.05)

    # Independent check straight from the committed CSV.
    with open(DATA / "bbri_analyst_targets.csv", newline="", encoding="utf-8") as fh:
        raw = list(csv.DictReader(fh))
    assert len(raw) == 10
    fundamental_12m = sorted(int(r["target_idr"]) for r in raw
                             if int(r["is_fundamental"]) == 1 and r["horizon"] == "12m")
    assert fundamental_12m == [3659, 3786, 4000, 4010, 4100, 4500, 4600, 4900]
    assert len(fundamental_12m) == 8
    assert statistics.median(fundamental_12m) == 4055.0
    # Rp4,100 is what you get only by dropping the lowest call (Bloomberg 3,659).
    assert statistics.median(fundamental_12m[1:]) == 4100.0
    # The excluded rows, and why: JPMorgan is a Jun-2027 call; Bareksa is technical.
    assert [int(r["target_idr"]) for r in raw if r["horizon"] == "Jun-2027"] == [3400]
    assert [(int(r["target_idr"]), int(r["is_fundamental"]))
            for r in raw if r["horizon"] == "short-term"] == [(3550, 0)]
    # JPMorgan 3,400 is the call that is "barely above" Rp3,180 (+6.9%); the
    # Rp2,860 street low quoted elsewhere is 10% BELOW it (-10.1%).
    assert round(100.0 * (3400 / 3180 - 1), 1) == 6.9
    assert round(100.0 * (2860 / 3180 - 1), 1) == -10.1


def test_query_07_prefers_a_primary_bbri_price_in_dim_price(tmp_path):
    copy = tmp_path / "with_bbri_price.sqlite"
    shutil.copyfile(DB, copy)
    con = sqlite3.connect(copy)
    con.execute("INSERT INTO dim_price (company_id, as_of_date, price_idr, is_primary, source_id) "
                "VALUES (2, '2026-09-22', 3180.0, 1, 4)")
    con.commit()
    con.close()
    res = run_queries.run_queries(copy)["07_bbri_targets.sql"]
    assert res["error"] is None
    price, date, basis, low, median, high, n, low_up, high_up = res["rows"][0]
    assert price == pytest.approx(3180.0)
    assert date == "2026-09-22"
    assert basis == "primary anchor in dim_price (source 4)"
    assert (low, median, high, n) == (3659.0, 4055.0, 4900.0, 8)
    assert low_up == pytest.approx(15.1, abs=0.05)


def test_query_08_cross_company_snapshot(query_results):
    res = query_results["08_cross_company_snapshot.sql"]
    got = {(r[0], r[1]): (r[2], r[3]) for r in res["rows"]}
    assert got == {
        ("AMRT", "revenue growth FY2025 %"): (pytest.approx(7.2, abs=0.011), "consolidated"),
        ("AMRT", "ROE FY2025 %"): (pytest.approx(17.6, abs=0.005),
                                   "consolidated, total equity (incl. NCI)"),
        ("BBRI", "gross loans growth FY2025 %"): (pytest.approx(12.3, abs=0.011), "consolidated"),
        ("BBRI", "ROE FY2025 %"): (pytest.approx(16.84, abs=0.005), "bank-only, as reported"),
    }
    # AMRT ROE here is the model's total-equity basis (17.60%), not the plan's
    # 18.93% attributable-equity quote from a different source.
    assert round(100.0 * (1521485857 / 1354640779 - 1), 1) == 12.3
    assert round(100.0 * (3410889 / 19382897), 2) == 17.6


# --------------------------------------------------------------------------- 3. clean build from committed CSVs

def test_csv_only_build_counts_and_integrity(csv_build):
    con, path = csv_build
    counts = {table: _count(con, f"SELECT COUNT(*) FROM {table}") for table in TABLES}
    assert counts == CSV_ONLY_COUNTS
    assert con.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert _count(con, "SELECT COUNT(*) FROM fact_financials WHERE company_id = 2") == 80
    assert _count(con, "SELECT COUNT(*) FROM fact_ratios WHERE basis = 'bank_only_reported'") == 60


def test_csv_only_build_reproduces_bbri_anchors(csv_build):
    con, _ = csv_build
    for line_item, expected in BBRI_FY2025.items():
        got = _val(con, "SELECT value_idr_mn FROM fact_financials "
                        "WHERE company_id = 2 AND period_id = '2025FY' AND line_item = ?",
                   (line_item,))
        assert got == pytest.approx(expected, abs=0.5), line_item
    assert _val(con, "SELECT value_idr_mn FROM fact_financials "
                     "WHERE company_id = 2 AND period_id = '2021FY' AND line_item = 'nii'") == \
        pytest.approx(114094429, abs=0.5)
    ratios = dict(con.execute(
        "SELECT ratio_code, value_pct FROM fact_ratios "
        "WHERE company_id = 2 AND period_id = '2025FY' AND basis = 'bank_only_reported'"
    ).fetchall())
    assert ratios["npl_gross"] == pytest.approx(3.29, abs=0.005)
    assert ratios["npl_coverage"] == pytest.approx(165.14, abs=0.005)
    assert ratios["roe_bank_only_bs"] == pytest.approx(16.84, abs=0.005)
    assert _count(con, "SELECT COUNT(*) FROM fact_financials "
                       "WHERE company_id = 2 AND (is_forecast <> 0 OR is_audited <> 1)") == 0


def test_csv_only_build_runs_the_bbri_queries(csv_build):
    _, path = csv_build
    results = run_queries.run_queries(path)
    for name in ("05_bbri_credit_risk.sql", "06_bbri_profitability_liquidity.sql",
                 "07_bbri_targets.sql"):
        assert results[name]["error"] is None, f"{name}: {results[name]['error']}"
        assert results[name]["rows"], f"{name}: no rows"
    credit = {r[0]: r for r in results["05_bbri_credit_risk.sql"]["rows"]}
    assert credit[2025][4] == pytest.approx(3.25, abs=0.005)
    targets = results["07_bbri_targets.sql"]["rows"][0]
    assert targets[4] == 4055.0 and targets[6] == 8


# --------------------------------------------------------------------------- 4. full rebuild from the workbook

def test_full_rebuild_matches_committed_database(db, rebuilt):
    con, path, counts = rebuilt
    assert counts == EXPECTED_COUNTS
    assert con.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    for table in TABLES:
        committed = [repr(row) for row in db.execute(f"SELECT * FROM {table}").fetchall()]
        fresh = [repr(row) for row in con.execute(f"SELECT * FROM {table}").fetchall()]
        assert sorted(fresh) == sorted(committed), f"{table} differs from a clean rebuild"


def test_full_rebuild_passes_all_gates_and_returns_identical_queries(rebuilt):
    _, path, _ = rebuilt
    results = checks.run_checks(path)
    assert all(r["error"] is None and r["ok"] for r in results), \
        [r for r in results if r["error"] is not None or not r["ok"]]
    fresh = run_queries.run_queries(path)
    committed = run_queries.run_queries(DB)
    assert sorted(fresh) == sorted(committed)
    for name in committed:
        assert fresh[name]["error"] is None, f"{name}: {fresh[name]['error']}"
        assert fresh[name]["rows"] == committed[name]["rows"], f"{name} differs from committed db"
