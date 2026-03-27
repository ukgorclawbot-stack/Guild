#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Query workspace sqlite FTS index")
    parser.add_argument("--index-file", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=200)
    return parser.parse_args()


def to_fts_query(raw: str) -> str:
    terms = [t for t in re.split(r"\s+", raw.strip()) if t]
    if not terms:
        return '""'
    escaped = ['"' + t.replace('"', "") + '"' for t in terms]
    return " AND ".join(escaped)


def main() -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(errors="replace")

    args = parse_args()
    db = Path(args.index_file)
    if not db.exists():
        print(f"[error] sqlite index not found: {db}")
        return 1

    query = to_fts_query(args.query)

    conn = sqlite3.connect(str(db))
    try:
        cur = conn.execute(
            """
            SELECT
              path,
              snippet(docs, 1, '[', ']', ' ... ', 24) AS excerpt,
              bm25(docs) AS score
            FROM docs
            WHERE docs MATCH ?
            ORDER BY score
            LIMIT ?
            """,
            (query, args.limit),
        )
        rows = cur.fetchall()
    except sqlite3.Error as ex:
        print(f"[error] sqlite query failed: {ex}")
        return 1
    finally:
        conn.close()

    if not rows:
        print("[info] no indexed results")
        return 2

    for path, excerpt, _score in rows:
        if excerpt:
            excerpt = excerpt.replace("\n", " ")
        print(f"{path}: {excerpt or ''}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
