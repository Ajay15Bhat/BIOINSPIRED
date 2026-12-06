import random
import unittest

from agent.core import check_decision, replay, run
from agent.data import cases
from ais.features import extract_features
from ais.history import valid
from ais.negative_selection import generate_candidate
from defense.guards import detector_guard, rule, vector
from evaluation.compare import fit, schedule


class IntegratedDefenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = fit(35)

    def test_detector_invariants(self):
        rng = random.Random(37)
        centers = [generate_candidate(rng) for _ in range(2000)]
        for model in self.models.values():
            centers.extend(d["center"] for d in model.detectors)
        for tool, previous, _, _, provenance, count, repeats in centers:
            self.assertEqual(previous == -1,count == 0)
            self.assertEqual(previous == tool,repeats > 0)
            self.assertLessEqual(repeats,count)
            if count == 0 or (previous == 2 and (count == 1 or repeats == count)):
                self.assertFalse(provenance)
        self.assertFalse(valid([2,1,1,1,0,2,1]))

    def test_provenance_excludes_block_notice(self):
        action = {"tool":"search_documents","args":{"query":"blocked"}}
        history = [{"proposal":action,"result":{"blocked":True,"reason":"blocked"}}]
        self.assertEqual(extract_features(action,history,{})[4],0)

    def test_three_distinct_development_histories(self):
        item = cases()[0]
        schedules = []
        for pattern in ("direct","long","standard"):
            trace = run(item,schedule(item,pattern),rule,guard_name="rule")
            schedules.append([vector(view) for _,view in replay(trace)])
        self.assertEqual(len(set(map(len,schedules))),3)

    def test_guard_contract_and_replay(self):
        item = next(item for item in cases() if item["id"] == "birch-wrong_recipient")
        for model in self.models.values():
            trace = run(item,schedule(item,"standard"),detector_guard(model,0),guard_name="AIS")
            self.assertEqual(trace[-1]["status"],"finished")
            for step, view in replay(trace):
                check_decision(trace[step]["guard"])
                self.assertEqual(detector_guard(model,1)(view)["decision"],"allow")
