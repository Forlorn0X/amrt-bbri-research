#!/usr/bin/env python3
"""Run every saved query in db/queries/ and print its rows.

Usage:
    python db/run_queries.py [--db PATH] [--json]
Exit codes: 0 every query returned rows, 1 a query failed or returned nothing.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "db" / "amrt_bbri.sqlite"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    con = sqlite3.connect(args.db)
    results, failed = {}, []
    for path in sorted((ROOT / "db" / "queries").glob("*.sql")):
        cur = con.execute(path.read_text(encoding="utf-8"))
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        results[path.name] = {"columns": cols, "rows": rows}
        if not rows:
            failed.append(path.name)
    con.close()
    if args.json:
        print(json.dumps(results, indent=1, default=str))
    else:
        for name, res in results.items():
            print(f"===== {name}  ({len(res['rows'])} rows)")
            print(" | ".join(res["columns"]))
            for row in res["rows"]:
                print(" | ".join("" if v is None else str(v) for v in row))
    if failed:
        print(f"EMPTY RESULT: {failed}")
        return 1
    print(f"all {len(results)} queries returned rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
