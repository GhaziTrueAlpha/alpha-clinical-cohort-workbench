# alpha_runtime.py -- basic CSV loader and evaluator for Codd's Alpha queries.
from __future__ import annotations
import csv
import re
from pathlib import Path
from alpha_engine import AlphaError, parse_query

INT_RE = re.compile(r"^-?\d+$")
FLOAT_RE = re.compile(r"^-?\d+\.\d+$")

def coerce(raw):
    text = raw.strip()
    if text == "":
        return None
    if INT_RE.match(text):
        return int(text)
    if FLOAT_RE.match(text):
        return float(text)
    return text

def load_tables(directory):
    base = Path(directory)
    if not base.is_dir():
        raise AlphaError(f"Data directory not found: {base}")
    tables = {}
    for path in sorted(base.glob("*.csv")):
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            columns = [name.strip().lower() for name in fieldnames]
            rows = []
            for raw in reader:
                rows.append({columns[i]: coerce(raw[name]) for i, name in enumerate(fieldnames)})
        tables[path.stem.lower()] = {"columns": columns, "rows": rows}
    return tables

def _value(operand, env):
    if operand[0] == "lit":
        return operand[1]
    return env[operand[1]][operand[2]]

def _eval(node, env):
    tag = node[0]
    if tag == "and":
        return _eval(node[1], env) and _eval(node[2], env)
    if tag == "or":
        return _eval(node[1], env) or _eval(node[2], env)
    if tag == "not":
        return not _eval(node[1], env)
    _, op, left, right = node
    a, b = _value(left, env), _value(right, env)
    if op == "=":
        return a == b
    if op == "!=":
        return a != b
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    return a >= b

def run_query(text, tables):
    query = parse_query(text)
    relations = query["ranges"]
    targets = query["targets"]
    qualifier = query["qual"]
    columns = [f"{variable}.{column}" for _, variable, column in targets]
    rows = []
    env = {}
    def visit(index):
        if index == len(relations):
            if qualifier is not None and not _eval(qualifier, env):
                return
            rows.append(tuple(_value(("col", variable, column), env) for _, variable, column in targets))
            return
        variable, relation = relations[index]
        for row in tables[relation]["rows"]:
            env[variable] = row
            visit(index + 1)
    visit(0)
    return columns, rows
