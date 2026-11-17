#!/usr/bin/env python3
"""Run Codd's Alpha cohort queries over CSV tables."""
import argparse
import csv
import json
import sys
from pathlib import Path
from alpha_engine import AlphaError
from alpha_runtime import load_tables, run_query

def render_csv(columns, rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])

def render_json(columns, rows, stream):
    payload = [dict(zip(columns, row)) for row in rows]
    json.dump(payload, stream, indent=2, ensure_ascii=False)
    stream.write("\n")

def main(argv=None):
    parser = argparse.ArgumentParser(description="Run Codd's Alpha relational queries over CSV tables.")
    parser.add_argument("--data", default="data", help="directory containing CSV tables")
    parser.add_argument("--query", required=True, help="Alpha query file, or - to read stdin")
    parser.add_argument("--format", choices=("csv", "json"), default="csv")
    parser.add_argument("--output", help="write results to this file instead of stdout")
    args = parser.parse_args(argv)
    try:
        tables = load_tables(args.data)
        query_text = sys.stdin.read() if args.query == "-" else Path(args.query).read_text(encoding="utf-8")
        columns, rows = run_query(query_text, tables)
    except (AlphaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.output:
        try:
            with Path(args.output).open("w", encoding="utf-8", newline="") as handle:
                if args.format == "json":
                    render_json(columns, rows, handle)
                else:
                    render_csv(columns, rows, handle)
        except OSError as exc:
            print(f"error: cannot write {args.output}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {len(rows)} row(s) to {args.output}", file=sys.stderr)
        return 0
    try:
        if args.format == "json":
            render_json(columns, rows, sys.stdout)
        else:
            render_csv(columns, rows, sys.stdout)
        sys.stdout.flush()
    except BrokenPipeError:
        return 0
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
