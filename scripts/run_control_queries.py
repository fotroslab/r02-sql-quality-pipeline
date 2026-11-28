"""Run sql/control_queries.sql against a store and print each result set.

Usage: python scripts/run_control_queries.py --db data/demo_real.db
Read-only convenience runner so the control queries can be checked
without installing the sqlite3 CLI.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import connect


def main() -> int:
    parser = argparse.ArgumentParser(description="Print the result set of every control query.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--sql", default=str(ROOT / "sql" / "control_queries.sql"))
    args = parser.parse_args()

    statements = [s.strip() for s in re.split(r";\s*\n", Path(args.sql).read_text(encoding="utf-8")) if s.strip() and not all(line.strip().startswith("--") or not line.strip() for line in s.splitlines())]
    conn = connect(Path(args.db))
    for i, stmt in enumerate(statements, start=1):
        title = next(
            (line.lstrip("- ").strip() for line in stmt.splitlines() if re.match(r"^--\s*\d+\.", line.strip())),
            f"query {i}",
        )
        body = "\n".join(line for line in stmt.splitlines() if not line.strip().startswith("--")).strip()
        print(f"=== {i}. {title}")
        cursor = conn.execute(body)
        headers = [d[0] for d in cursor.description]
        print(" | ".join(headers))
        rows = cursor.fetchall()
        for row in rows[:20]:
            print(" | ".join("" if v is None else str(v) for v in row))
        if len(rows) > 20:
            print(f"... ({len(rows) - 20} more rows)")
        print()
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
