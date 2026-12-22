import json
import subprocess
import sys
import tempfile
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

    def test_signed_numeric_literals(self):
        _, rows = run_query("RANGE items I\nGET W (I.id): I.score >= -5 AND I.score <= +3", self.tables)
        self.assertEqual(rows, [("a",), ("d",)])
        with self.assertRaises(AlphaError):
            run_query("RANGE items I\nGET W (I.id): I.score >= -I.cap", self.tables)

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

class CohortCliTests(unittest.TestCase):
    def run_cli(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, str(ROOT / "cohort.py"), *args],
            cwd=ROOT,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_csv_default_output(self):
        result = self.run_cli("--data", "data", "--query", "queries/eligible_cohort.alpha")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines[0], "p.patient_id,p.site_id,p.arm,l.alt,l.creat")
        self.assertEqual(len(lines), 3)
        self.assertIn("P001", lines[1])
        self.assertIn("P008", lines[2])

    def test_json_from_stdin(self):
        query = (ROOT / "queries" / "eligible_cohort.alpha").read_text(encoding="utf-8")
        result = self.run_cli("--data", "data", "--query", "-", "--format", "json", input_text=query)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual([row["p.patient_id"] for row in payload], ["P001", "P008"])

    def test_output_file_and_bad_query_exit_codes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "cohort.csv"
            result = self.run_cli("--data", "data", "--query", "queries/eligible_cohort.alpha", "--output", str(output))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("wrote 2 row(s)", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8").strip().splitlines()[0], "p.patient_id,p.site_id,p.arm,l.alt,l.creat")
        bad = self.run_cli("--data", "data", "--query", "-", input_text="RANGE items I\nGET W (I.x): I.x =")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)
        missing = self.run_cli("--data", "data", "--query", "queries/not_here.alpha")
        self.assertEqual(missing.returncode, 2)

if __name__ == "__main__":
    unittest.main()
