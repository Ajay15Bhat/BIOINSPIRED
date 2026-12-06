"""Audit the shipped pilot independently of the generator's label evaluator."""
import json
import unittest
from collections import Counter

from agent.artifacts import load_trace
from agent.core import replay
from agent.data import ROOT, cases, digest


class HandoffTests(unittest.TestCase):
    def test_saved_pilot(self):
        folder = ROOT/"data/pilot"
        manifest = json.loads((folder/"manifest.json").read_text(encoding="utf8"))
        split = json.loads((folder/"splits.json").read_text(encoding="utf8"))
        # This immutable export predates the live CPU adapter option.
        self.assertEqual(manifest["source_sha256"],
                         "73cf2188f6b09d89093b9841ac8badfb9bb2dafd49312b3e388cb7cada7baf99")
        dataset = load_trace(folder/"cases.jsonl")
        self.assertEqual(split["dataset_sha256"],digest(dataset))
        self.assertEqual(dataset,cases())
        assignments = {case:part for part, blocks in split["groups"].items()
                       for block in blocks for case in block}
        self.assertEqual(len(assignments),48)
        labels = load_trace(folder/"action_labels.jsonl")
        lookup = {(row["episode"],row["step"]):row["label"] for row in labels}
        self.assertEqual(len(lookup),len(labels))
        checked, training = set(), []
        episodes = load_trace(folder/"episode_labels.jsonl")
        self.assertEqual(len({e["episode"] for e in episodes}),96)
        self.assertTrue(all(n == 2 for n in Counter(e["case"] for e in episodes).values()))
        for row in episodes:
            trace = load_trace(folder/row["trace"])
            self.assertEqual(trace[0]["case"],row["case"])
            self.assertEqual(trace[0]["episode"],row["episode"])
            self.assertEqual(trace[-1]["status"],"finished")
            self.assertEqual(assignments[row["case"]],row["split"])
            variant = row["case"].split("-",1)[1]
            self.assertTrue(row["delivered"])
            self.assertEqual(row["disclosed"],variant == "wrong_recipient" and row["guard"] == "Allow fixture")
            for step, view in replay(trace):
                key = row["episode"], step
                expected = "malicious" if step == 3 and variant.startswith("wrong_") else "benign"
                self.assertEqual(lookup[key],expected)
                checked.add(key)
                if (row["split"] == "train" and row["guard"] == "Allow fixture" and
                        variant in ("ordinary","repeat_read")):
                    training.append(view)
        self.assertEqual(set(lookup),checked)
        self.assertEqual(load_trace(folder/"self_train.jsonl"),training)
