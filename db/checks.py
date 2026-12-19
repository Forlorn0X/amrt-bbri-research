#!/usr/bin/env python3
"""Run db/checks.sql against the database and fail if any gate is not ok."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "amrt_bbri.sqlite"


def main() -> int:
    if not DB.exists():
        print(f"missing database {DB}; run db/etl.py first")
        return 2
    con = sqlite3.connect(DB)
    sql = (ROOT / "db" / "checks.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if s.strip() and not all(
        line.strip().startswith("--") or not line.strip() for line in s.splitlines())]
    failed = []
    for stmt in statements:
        name, ok = con.execute(stmt).fetchone()
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        if not ok:
            failed.append(name)
    con.close()
    if failed:
        print(f"FAILED: {failed}")
        return 1
    print(f"all {len(statements)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
