import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_engine import AlphaError
from alpha_runtime import load_tables, run_query

def table(columns, rows):
    return {"columns": list(columns), "rows": [dict(zip(columns, row)) for row in rows]}

class AlphaEngineTests(unittest.TestCase):
    def setUp(self):
        self.tables = {
            "items": table(
                ["id", "kind", "score", "cap"],
                [("a", "x", 1, 2), ("b", "x", 5, 5), ("c", "y", 5, 4), ("d", None, 2, 2)],
            ),
            "flags": table(["id", "active"], [("a", "yes")]),
        }

    def test_and_binds_tighter_than_or(self):
        _, rows = run_query('RANGE items I\nGET W (I.id): I.kind = "x" OR I.kind = "y" AND I.score = 5', self.tables)
        self.assertEqual(rows, [("a",), ("b",), ("c",)])

    def test_parentheses_override_precedence(self):
        _, rows = run_query('RANGE items I\nGET W (I.id): (I.kind = "x" OR I.kind = "y") AND I.score = 5', self.tables)
        self.assertEqual(rows, [("b",), ("c",)])

    def test_not_and_multiple_ranges(self):
        _, rows = run_query('RANGE items I\nRANGE flags F\nGET W (I.id): I.id = F.id AND F.active = "yes" AND NOT I.score > 3', self.tables)
        self.assertEqual(rows, [("a",)])

    def test_set_semantics_remove_duplicate_projections(self):
        _, rows = run_query("RANGE items I\nGET W (I.kind): I.score >= 1", self.tables)
        self.assertEqual(rows, [("x",), ("y",), (None,)])

    def test_null_comparisons_are_false(self):
        _, rows = run_query('RANGE items I\nGET W (I.id): I.kind != "x"', self.tables)
        self.assertEqual(rows, [("c",)])
        _, rows = run_query("RANGE items I\nGET W (I.id): I.kind = I.kind", self.tables)
        self.assertEqual(rows, [("a",), ("b",), ("c",)])

    def test_cross_column_comparison(self):
        _, rows = run_query("RANGE items I\nGET W (I.id): I.score <= I.cap", self.tables)
        self.assertEqual(rows, [("a",), ("b",), ("d",)])

    def test_validation_errors_are_explicit(self):
        with self.assertRaisesRegex(AlphaError, "Unknown relation"):
            run_query("RANGE nope N\nGET W (N.x): N.x = 1", self.tables)
        with self.assertRaisesRegex(AlphaError, "Unknown attribute"):
            run_query("RANGE items I\nGET W (I.missing): I.missing = 1", self.tables)
        with self.assertRaisesRegex(AlphaError, "not declared"):
            run_query("RANGE items I\nGET W (J.id): I.id = 1", self.tables)
        with self.assertRaisesRegex(AlphaError, "Expected comparison operator"):
            run_query("RANGE items I\nGET W (I.id): I.score", self.tables)
        with self.assertRaisesRegex(AlphaError, "Cannot order"):
            run_query("RANGE items I\nGET W (I.id): I.kind < 3", self.tables)

    def test_sample_eligible_cohort(self):
        tables = load_tables(ROOT / "data")
        text = (ROOT / "queries" / "eligible_cohort.alpha").read_text(encoding="utf-8")
        columns, rows = run_query(text, tables)
        self.assertEqual(columns, ["p.patient_id", "p.site_id", "p.arm", "l.alt", "l.creat"])
        self.assertEqual(rows, [("P001", "S01", "treatment", 34, 0.9), ("P008", "S02", "treatment", 36, 1.0)])

    def test_sample_safety_and_site_queries(self):
        tables = load_tables(ROOT / "data")
        _, safety = run_query((ROOT / "queries" / "grade3_safety.alpha").read_text(encoding="utf-8"), tables)
        self.assertEqual([row[0] for row in safety], ["P002", "P006"])
        self.assertEqual([row[2] for row in safety], [3, 3])
        _, audit = run_query((ROOT / "queries" / "active_site_audit.alpha").read_text(encoding="utf-8"), tables)
        self.assertEqual([row[0] for row in audit], ["P001", "P002", "P003", "P004", "P006", "P008"])

if __name__ == "__main__":
    unittest.main()
