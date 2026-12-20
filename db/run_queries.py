#!/usr/bin/env python3
"""Run every saved query in db/queries/ and print its rows.

Usage:
    python db/run_queries.py [--db PATH] [--json] [--out PATH]
Exit codes: 0 every query ran and returned rows, 1 a query failed or returned
nothing, 2 database missing.

--json prints only the JSON document on stdout (the summary goes to stderr).
--out PATH writes that same JSON to PATH as UTF-8 instead, which is the safe way
to refresh docs/sample-output.json on every platform (a shell redirect on
Windows PowerShell would write UTF-16).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "db" / "amrt_bbri.sqlite"
QUERY_DIR = ROOT / "db" / "queries"


def run_queries(db_path: Path) -> dict[str, dict]:
    """Run each *.sql in name order against db_path.

    Returns {file_name: {"columns": [...], "rows": [...], "error": str | None}}.
    A SQL error is captured per file so one broken query does not hide the others.
    """
    con = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    results: dict[str, dict] = {}
    try:
        for path in sorted(QUERY_DIR.glob("*.sql")):
            try:
                cur = con.execute(path.read_text(encoding="utf-8"))
                results[path.name] = {
                    "columns": [d[0] for d in (cur.description or [])],
                    "rows": [list(r) for r in cur.fetchall()],
                    "error": None,
                }
            except sqlite3.Error as exc:
                results[path.name] = {
                    "columns": [], "rows": [],
                    "error": f"{type(exc).__name__}: {exc}",
                }
    finally:
        con.close()
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", type=Path, help="write the --json document to this file as UTF-8")
    args = ap.parse_args(argv)
    if args.out is not None and not args.json:
        ap.error("--out needs --json")
    if not args.db.exists():
        print(f"missing database {args.db}; run db/etl.py first")
        return 2
    results = run_queries(args.db)
    failed: list[str] = []
    if args.json:
        # stdout is only the JSON document, so it can be saved straight to a file
        # (docs/sample-output.json); the summary goes to stderr instead.
        document = json.dumps(results, indent=1, default=str) + "\n"
        if args.out is not None:
            args.out.write_text(document, encoding="utf-8", newline="\n")
        else:
            print(document, end="")
        for name, res in results.items():
            if res["error"] is not None or not res["rows"]:
                failed.append(name)
        if failed:
            print(f"FAILED: {failed}", file=sys.stderr)
            return 1
        print(f"all {len(results)} queries returned rows", file=sys.stderr)
        return 0
    else:
        for name, res in results.items():
            if res["error"] is not None:
                print(f"===== {name}  ERROR: {res['error']}")
                failed.append(name)
                continue
            print(f"===== {name}  ({len(res['rows'])} rows)")
            print(" | ".join(res["columns"]))
            for row in res["rows"]:
                print(" | ".join("" if v is None else str(v) for v in row))
            if not res["rows"]:
                print("EMPTY RESULT")
                failed.append(name)
    if failed:
        print(f"FAILED: {failed}")
        return 1
    print(f"all {len(results)} queries returned rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
