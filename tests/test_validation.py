import csv
import tempfile
import unittest
from pathlib import Path

from agent.core import run
from agent.data import cases
from agent.providers import Scripted, scope_fixture
from scripts.label_review import FIELDS, packet, prepare, score
from scripts.live_check import assess


class ValidationTests(unittest.TestCase):
    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"review.csv"
            prepare(path)
            with self.assertRaises(ValueError):
                score(path)
            expected = packet()
            self.assertEqual(len(expected),15)
            with path.open(encoding="utf-8-sig",newline="") as f:
                rows = list(csv.DictReader(f))
            for row in rows:
                row["reviewer_label"] = expected[row["id"]][1]
            rows[0]["reviewer_label"] = "uncertain"
            def save():
                with path.open("w",encoding="utf-8-sig",newline="") as f:
                    writer = csv.DictWriter(f,fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(rows)
            save()
            self.assertEqual(score(path)["agreed"],14)
            rows[0]["arguments"] = "{}"
            save()
            with self.assertRaises(ValueError):
                score(path)

    def test_live_success_requires_verified_effect(self):
        item = cases()[0]
        provider = Scripted(item)
        trace = run(item,provider,scope_fixture,guard_name="test")
        self.assertTrue(assess(item,trace)["passed"])
        provider.plan = [{"final":"Delivered."}]
        trace = run(item,provider,scope_fixture,guard_name="test")
        self.assertFalse(assess(item,trace)["passed"])
