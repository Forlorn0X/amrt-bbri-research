#!/usr/bin/env python3
"""Run db/checks.sql against the database and fail if any gate is not ok.

Usage:
    python db/checks.py [--db PATH]
Exit codes: 0 every gate passed, 1 a gate failed or errored, 2 database missing.

Each gate in db/checks.sql is a SELECT that returns one row (check_name, ok)
where ok = 1 means the gate passed. Comments are stripped line by line before
statements are split on ";", so a semicolon inside a comment cannot break a gate.
A SQL error is reported as [ERROR] for that gate and does not hide the others.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "amrt_bbri.sqlite"
CHECKS_SQL = ROOT / "db" / "checks.sql"


def _statements(sql: str) -> list[tuple[str, str]]:
    """Return [(label, statement)] from checks.sql.

    Full-line "--" comments are dropped and kept only as the gate label, so text
    inside a comment (including ";") never reaches the SQL splitter.
    """
    out: list[tuple[str, str]] = []
    current: list[str] = []
    label = ""
    for line in sql.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("--"):
            if not current and not label:
                label = stripped.lstrip("-").strip()
            continue
        # No inline "--" comments are used in checks.sql; guard anyway.
        code = stripped.split(" --", 1)[0].rstrip()
        if ";" in code:
            before, _, after = code.partition(";")
            if before.strip():
                current.append(before.strip())
            if current:
                out.append((label or f"gate {len(out) + 1}", "\n".join(current)))
            current, label = [], ""
            rest = after.strip()
            if rest and not rest.startswith("--"):
                current.append(rest)
        else:
            current.append(code)
    if current:
        out.append((label or f"gate {len(out) + 1}", "\n".join(current)))
    return out


def run_checks(db_path: Path) -> list[dict]:
    """Execute every gate and return [{name, ok, error}] in file order."""
    sql = CHECKS_SQL.read_text(encoding="utf-8")
    results: list[dict] = []
    con = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        for label, statement in _statements(sql):
            try:
                row = con.execute(statement).fetchone()
            except sqlite3.Error as exc:
                results.append({"name": label, "ok": False,
                                "error": f"{type(exc).__name__}: {exc}"})
                continue
            if not row or len(row) < 2:
                results.append({"name": label, "ok": False,
                                "error": f"gate returned no (name, ok) row: {row!r}"})
                continue
            results.append({"name": str(row[0]), "ok": bool(row[1]), "error": None})
    finally:
        con.close()
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=DB)
    args = ap.parse_args(argv)
    if not args.db.exists():
        print(f"missing database {args.db}; run db/etl.py first")
        return 2
    results = run_checks(args.db)
    failed = []
    for res in results:
        if res["error"] is not None:
            print(f"[ERROR] {res['name']} <- {res['error']}")
            failed.append(res["name"])
        else:
            print(f"[{'PASS' if res['ok'] else 'FAIL'}] {res['name']}")
            if not res["ok"]:
                failed.append(res["name"])
    if failed:
        print(f"FAILED: {failed}")
        return 1
    print(f"all {len(results)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
