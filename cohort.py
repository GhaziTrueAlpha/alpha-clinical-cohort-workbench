#!/usr/bin/env python3
"""Run Codd's Alpha cohort queries over CSV tables."""
import argparse
import csv
import sys
from pathlib import Path
from alpha_engine import AlphaError
from alpha_runtime import load_tables, run_query

def main(argv=None):
    parser = argparse.ArgumentParser(description="Run Codd's Alpha relational queries over CSV tables.")
    parser.add_argument("--data", default="data", help="directory containing CSV tables")
    parser.add_argument("--query", required=True, help="Alpha query file")
    args = parser.parse_args(argv)
    try:
        tables = load_tables(args.data)
        query_text = Path(args.query).read_text(encoding="utf-8")
        columns, rows = run_query(query_text, tables)
    except (AlphaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
