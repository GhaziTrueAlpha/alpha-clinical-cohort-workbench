# alpha_engine.py -- tokenizer and query-shape scanner for Codd's Alpha subset.
from __future__ import annotations
import re

class AlphaError(ValueError):
    pass

TOKEN_RE = re.compile(r"""
    \s*(?:
        (?P<number>\d+(?:\.\d+)?)
      | (?P<string>"[^"]*"|'[^']*')
      | (?P<op><=|>=|<>|!=|=|<|>)
      | (?P<punct>[(),.:])
      | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
    )
""", re.VERBOSE)

RANGE_RE = re.compile(r"\bRANGE\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*;?", re.I)
TARGET_RE = re.compile(r"^([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)$", re.I)
GET_RE = re.compile(r"GET\s+W\s*\(([^)]*)\)\s*(?::(.*))?$", re.I | re.S)

def tokenize(text):
    tokens = []
    pos = 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        match = TOKEN_RE.match(text, pos)
        if match is None:
            raise AlphaError(f"Unexpected character {text[pos]!r} at offset {pos}")
        kind = match.lastgroup
        value = match.group(kind)
        if kind == "ident":
            value = value.lower()
        elif kind == "string":
            value = value[1:-1]
        elif kind == "number":
            value = float(value) if "." in value else int(value)
        tokens.append((kind, value, match.start(kind)))
        pos = match.end()
    return tokens

def strip_comments(text):
    if not isinstance(text, str):
        raise AlphaError("Query must be text")
    return "\n".join(line.split("--", 1)[0] for line in text.splitlines())

def parse_query(text):
    """Extract RANGE declarations, target columns and tokenized qualification."""
    body = strip_comments(text).strip()
    if not body:
        raise AlphaError("Empty query")
    ranges = []
    def grab(match):
        relation, variable = match.group(1).lower(), match.group(2).lower()
        if any(existing == variable for existing, _ in ranges):
            raise AlphaError(f"Duplicate RANGE variable {variable!r}")
        ranges.append((variable, relation))
        return " "
    remaining = RANGE_RE.sub(grab, body).strip()
    if not ranges:
        raise AlphaError("At least one RANGE declaration is required")
    variables = {variable: relation for variable, relation in ranges}
    match = GET_RE.match(remaining)
    if match is None:
        raise AlphaError("Expected GET W (targets) with an optional colon qualification")
    targets = []
    for part in [piece.strip() for piece in match.group(1).split(",") if piece.strip()]:
        target = TARGET_RE.match(part)
        if target is None:
            raise AlphaError(f"Invalid target {part!r}; expected variable.attribute")
        variable, column = target.group(1).lower(), target.group(2).lower()
        if variable not in variables:
            raise AlphaError(f"Tuple variable {variable!r} was not declared with RANGE")
        targets.append(("col", variable, column))
    if not targets:
        raise AlphaError("GET list must contain at least one target")
    qual_tokens = tokenize(match.group(2)) if match.group(2) else []
    return {"ranges": ranges, "targets": targets, "qual_tokens": qual_tokens}
