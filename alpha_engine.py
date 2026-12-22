# alpha_engine.py -- tokenizer and parser for a practical Codd Alpha subset.
from __future__ import annotations
import re

class AlphaError(ValueError):
    pass

TOKEN_RE = re.compile(r"""
    \s*(?:
        (?P<number>\d+(?:\.\d+)?)
      | (?P<string>"[^"]*"|'[^']*')
      | (?P<op><=|>=|<>|!=|=|<|>|\+|-)
      | (?P<punct>[(),.:])
      | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
    )
""", re.VERBOSE)

RANGE_RE = re.compile(r"\bRANGE\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*;?", re.I)
COMPARISONS = ("=", "!=", "<>", "<", "<=", ">", ">=")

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

class _Parser:
    def __init__(self, tokens, variables):
        self.tokens = tokens
        self.pos = 0
        self.variables = variables

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return (None, None, -1)

    def take(self):
        token = self.peek()
        if token[0] is None:
            raise AlphaError("Unexpected end of query")
        self.pos += 1
        return token

    def at(self, kind, value):
        k, v, _ = self.peek()
        return k == kind and v == value

    def expect(self, kind, value=None):
        token = self.take()
        if token[0] != kind or (value is not None and token[1] != value):
            wanted = value if value is not None else kind
            raise AlphaError(f"Expected {wanted!r} at offset {token[2]}, got {token[1]!r}")
        return token

    def parse_colref(self):
        variable = self.expect("ident")[1]
        if variable not in self.variables:
            raise AlphaError(f"Tuple variable {variable!r} was not declared with RANGE")
        self.expect("punct", ".")
        column = self.expect("ident")[1]
        return ("col", variable, column)

    def parse_targets(self):
        targets = [self.parse_colref()]
        while self.at("punct", ","):
            self.take()
            targets.append(self.parse_colref())
        return targets

    def parse_or(self):
        node = self.parse_and()
        while self.at("ident", "or"):
            self.take()
            node = ("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.at("ident", "and"):
            self.take()
            node = ("and", node, self.parse_not())
        return node

    def parse_not(self):
        if self.at("ident", "not"):
            self.take()
            return ("not", self.parse_not())
        return self.parse_atom()

    def parse_atom(self):
        if self.at("punct", "("):
            self.take()
            node = self.parse_or()
            self.expect("punct", ")")
            return node
        left = self.parse_operand()
        if self.peek()[0] is None:
            raise AlphaError("Expected comparison operator at end of query")
        kind, op, offset = self.take()
        if kind != "op" or op not in COMPARISONS:
            raise AlphaError(f"Expected comparison operator at offset {offset}, got {op!r}")
        if op == "<>":
            op = "!="
        right = self.parse_operand()
        return ("cmp", op, left, right)

    def parse_operand(self):
        kind, value, offset = self.peek()
        if kind == "op" and value in ("+", "-"):
            self.take()
            number = self.expect("number")
            return ("lit", -number[1] if value == "-" else number[1])
        if kind == "number" or kind == "string":
            self.take()
            return ("lit", value)
        if kind == "ident":
            return self.parse_colref()
        raise AlphaError(f"Expected a literal or column reference at offset {offset}")

def parse_query(text):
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
    parser = _Parser(tokenize(remaining), variables)
    parser.expect("ident", "get")
    parser.expect("ident", "w")
    parser.expect("punct", "(")
    targets = parser.parse_targets()
    parser.expect("punct", ")")
    qualifier = None
    if parser.at("punct", ":"):
        parser.take()
        qualifier = parser.parse_or()
    elif parser.at("ident", "where"):
        parser.take()
        qualifier = parser.parse_or()
    if parser.pos != len(parser.tokens):
        token = parser.peek()
        raise AlphaError(f"Unexpected token {token[1]!r} at offset {token[2]}")
    return {"ranges": ranges, "targets": targets, "qual": qualifier}
