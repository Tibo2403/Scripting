import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from scripts.python.audit_sqlite import audit
from scripts.python.llm_decision_ledger import Decision, DecisionLedger, Outcome

SCRIPTS = Path(__file__).resolve().parents[1]


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "sample.sqlite"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "audit_sqlite.py"), str(self.path), *args],
                              capture_output=True, text=True, check=False)

    def test_ledger_cli(self):
        ledger = DecisionLedger(self.path)
        for key, reason in [("a", "Choix local"), ("b", " choix  LOCAL ")]:
            ledger.record_decision(Decision(key, "résumé", "model-a", (), reason, 0.25))
            ledger.record_outcome(Outcome(key, True, 25, 0.125))
        before = self.path.read_bytes()
        result = self.cli("decisions", "--match", "reason")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((2, 0, 1), (report["rows"], report["exact_duplicate_excess"],
                                     report["near_duplicate_excess_excluding_exact"]))
        self.assertEqual(1, report["columns"]["approved_by"]["null_rate"])
        self.assertEqual({"min": 11, "mean": 12.5, "max": 14}, report["columns"]["reason"]["text_chars"])
        self.assertEqual(2, report["columns"]["created_at"]["text_patterns"]["iso_date_or_datetime"])
        self.assertEqual(2, audit(self.path, "outcomes", [])["columns"]["notes"]["blank_text"])
        self.assertEqual(before, self.path.read_bytes())

    def test_mixed_values_and_empty_table(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE x (a INTEGER, b TEXT);
                INSERT INTO x VALUES ('oops','1.23'), ('oops','1.23'), (3,'2026-02-30'),
                (NULL, CAST(x'80' AS TEXT)), (3,'  '), (2.5,'001');
                CREATE TABLE "empty table" (x);
            """)
        report = audit(self.path, "x", [])
        self.assertEqual(1, report["exact_duplicate_excess"])
        a, b = report["columns"].values()
        self.assertEqual((3, 3, 1), (a["outside_affinity"], a["distinct_non_null"], a["exact_float32_real"]))
        self.assertEqual((1, 1, 1), (b["blank_text"], b["suspect_encoding"], b["text_patterns"]["integer_string"]))
        empty = audit(self.path, "empty table", [])
        self.assertIsNone(empty["columns"]["x"]["null_rate"])
        self.assertEqual(1, self.cli("x", "--match", "absent").returncode)

    def test_missing_source_fails_without_creating_file(self):
        result = self.cli("x")
        self.assertEqual(1, result.returncode)
        self.assertEqual("", result.stdout)
        self.assertFalse(self.path.exists())
