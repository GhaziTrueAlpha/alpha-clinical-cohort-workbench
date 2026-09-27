# alpha_runtime.py -- CSV loading and set-based evaluation for Codd's Alpha queries.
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
    paths = sorted(base.glob("*.csv"))
    if not paths:
        raise AlphaError(f"No CSV tables found in {base}")
    tables = {}
    for path in paths:
        try:
            handle = path.open(newline="", encoding="utf-8")
        except OSError as exc:
            raise AlphaError(f"Cannot read {path}: {exc}") from exc
        with handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise AlphaError(f"{path.name}: missing header row")
            columns = [name.strip().lower() for name in reader.fieldnames]
            if len(set(columns)) != len(columns):
                raise AlphaError(f"{path.name}: duplicate column names")
            rows = []
            for line_no, raw in enumerate(reader, start=2):
                if None in raw or any(value is None for value in raw.values()):
                    raise AlphaError(f"{path.name}:{line_no}: wrong number of fields")
                rows.append({
                    column: coerce(raw[original])
                    for original, column in zip(reader.fieldnames, columns)
                })
        tables[path.stem.lower()] = {"columns": columns, "rows": rows}
    return tables

def _validate(query, tables):
    relations = dict(query["ranges"])
    for relation in relations.values():
        if relation not in tables:
            available = ", ".join(sorted(tables)) or "none"
            raise AlphaError(f"Unknown relation {relation!r} (available: {available})")

    def check(reference):
        _, variable, column = reference
        relation = relations.get(variable)
        if relation is None:
            raise AlphaError(f"Undeclared tuple variable {variable!r}")
        if column not in tables[relation]["columns"]:
            raise AlphaError(f"Unknown attribute {column!r} on relation {relation!r}")

    for target in query["targets"]:
        check(target)

    def walk(node):
        if node is None:
            return
        tag = node[0]
        if tag in ("and", "or"):
            walk(node[1])
            walk(node[2])
        elif tag == "not":
            walk(node[1])
        elif tag == "cmp":
            for operand in (node[2], node[3]):
                if operand[0] == "col":
                    check(operand)

    walk(query["qual"])

def _value(operand, env):
    if operand[0] == "lit":
        return operand[1]
    return env[operand[1]].get(operand[2])

def _compare(op, left, right):
    if left is None or right is None:
        return False
    if op in ("=", "!="):
        if isinstance(left, (int, float)) and isinstance(right, (int, float)):
            equal = left == right
        elif type(left) is type(right):
            equal = left == right
        else:
            equal = False
        return equal if op == "=" else not equal
    numeric = isinstance(left, (int, float)) and isinstance(right, (int, float))
    textual = isinstance(left, str) and isinstance(right, str)
    if not (numeric or textual):
        raise AlphaError(f"Cannot order {type(left).__name__} against {type(right).__name__}")
    if op == "<":
        return left < right
    if op == "<=":
        return left <= right
    if op == ">":
        return left > right
    return left >= right

def _eval(node, env):
    tag = node[0]
    if tag == "and":
        return _eval(node[1], env) and _eval(node[2], env)
    if tag == "or":
        return _eval(node[1], env) or _eval(node[2], env)
    if tag == "not":
        return not _eval(node[1], env)
    _, op, left, right = node
    return _compare(op, _value(left, env), _value(right, env))

def run_query(text, tables):
    if not isinstance(tables, dict):
        raise AlphaError("tables must be a mapping of relation names to table dicts")
    query = parse_query(text)
    _validate(query, tables)
    relations = query["ranges"]
    targets = query["targets"]
    qualifier = query["qual"]
    columns = [f"{variable}.{column}" for _, variable, column in targets]
    rows = []
    seen = set()
    env = {}

    def visit(index):
        if index == len(relations):
            if qualifier is not None and not _eval(qualifier, env):
                return
            projected = tuple(_value(("col", variable, column), env) for _, variable, column in targets)
            if projected in seen:
                return
            seen.add(projected)
            rows.append(projected)
            return
        variable, relation = relations[index]
        for row in tables[relation]["rows"]:
            env[variable] = row
            visit(index + 1)

    visit(0)
    return columns, rows
