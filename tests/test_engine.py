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

class AlphaBaselineTests(unittest.TestCase):
    def setUp(self):
        self.tables = {
            "items": table(["id", "kind", "score"], [("a", "x", 1), ("b", "x", 5), ("c", "y", 5)]),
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
        _, audit = run_query((ROOT / "queries" / "active_site_audit.alpha").read_text(encoding="utf-8"), tables)
        self.assertEqual([row[0] for row in audit], ["P001", "P002", "P003", "P004", "P006", "P008"])

if __name__ == "__main__":
    unittest.main()
