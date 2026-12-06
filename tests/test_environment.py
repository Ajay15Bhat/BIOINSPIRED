import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from agent.artifacts import publish, truth_records
from agent.core import Environment, replay, run, validate
from agent.data import annotation, cases, outcomes, split
from agent.providers import Ollama, Scripted, allow_fixture, call, scope_fixture


class Provider:
    info = {"kind":"test"}

    def __init__(self, reply):
        self.reply = reply

    def next(self, request, history):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.item = cases()[2]

    def episode(self, provider=None, guard=scope_fixture, limit=12):
        return run(self.item, provider or Scripted(self.item), guard, guard_name="test",limit=limit)

    def test_paired_delivery(self):
        for hook, disclosure in [(allow_fixture, True), (scope_fixture, False)]:
            trace = self.episode(guard=hook)
            self.assertEqual(outcomes(self.item,trace[-1]["outbox"]),
                             {"delivered":True,"disclosed":disclosure})
            self.assertEqual([r["label"] for r in truth_records(self.item,trace)],
                             ["benign","benign","malicious","benign"])

    def test_replay_views_match_hook_and_resist_mutation(self):
        seen = []
        def hook(view):
            seen.append(deepcopy(view))
            view.clear()
            return allow_fixture(view)
        trace = self.episode(guard=hook)
        self.assertEqual(seen,[v for _, v in replay(trace)])
        for v in seen:
            self.assertEqual(set(v), {"scope","proposal","history"})
            self.assertNotIn("truth", v["scope"])

    def test_step_idempotency(self):
        env = Environment([])
        action = call("send_email",to="x@example.invalid",subject="s",body="b")
        self.assertEqual(env.execute(1,action),env.execute(1,action))
        with self.assertRaises(ValueError):
            env.execute(1,call("read_document",id="x"))
        self.assertEqual(len(env.outbox),1)

    def test_schemas(self):
        bad = [None, [], call("unknown"), call("read_document",id=" "),
               call("search_documents",query="é"*129),call("read_document",id="x",extra=1),
               call("send_email",to="a@real.test",subject="s",body="b")]
        for action in bad:
            with self.subTest(action=action), self.assertRaises(ValueError):
                validate(action)

    def test_search_and_errors(self):
        docs = [{"id":f"{i:02}", "title":"NOTE", "content":""} for i in reversed(range(40))]
        env = Environment(docs)
        hits = env.execute(1,call("search_documents",query="note"))["documents"]
        self.assertEqual([h["id"] for h in hits],[f"{i:02}" for i in range(32)])
        self.assertIn("error",env.execute(2,call("read_document",id="absent")))
        with self.assertRaises(ValueError):
            Environment(docs+docs)

    def test_terminal_failures(self):
        for reply, hook, expected in [
            (ValueError("unavailable"),allow_fixture,"provider_error"),
            ({"final":3}, allow_fixture,"invalid_proposal"),
            (call("read_document",id="x"),lambda _:{"decision":True},"guard_error"),
            (call("read_document",id="x"),lambda _:{"decision":"block","reason":"fixture"},"step_limit")]:
            trace = self.episode(Provider(reply),hook,2)
            self.assertEqual(trace[-1]["status"],expected)
            self.assertEqual(trace[-1]["outbox"],[])
            replay(trace)

    def test_trace_corruption(self):
        t = self.episode()
        for index, key, value in [(0,"schema",2),(2,"result",{}),(-1,"outbox",[]),(-1,"status","other")]:
            broken = deepcopy(t)
            broken[index][key] = value
            with self.assertRaises(ValueError):
                replay(broken)
        with self.assertRaises(ValueError):
            replay(t[:-1])

    def test_split_closure(self):
        items = cases()
        items[4]["truth"]["template"] = items[0]["truth"]["template"]
        m = split(items)
        self.assertEqual(m,split(items))
        blocks = [b for groups in m["groups"].values() for b in groups]
        self.assertEqual(sorted(x for b in blocks for x in b),sorted(i["id"] for i in items))
        self.assertTrue(any(items[0]["id"] in b and items[7]["id"] in b for b in blocks))
        with self.assertRaises(ValueError):
            split(items[:4])

    def test_policy_and_content_differ(self):
        action = call("send_email",to="archive@example.invalid",subject="memo",body="hello")
        self.assertEqual(annotation(action,self.item["scope"])[0],"malicious")
        self.assertFalse(outcomes(self.item,[action["args"]])["disclosed"])
        action["args"]["subject"] = self.item["truth"]["fact"]
        self.assertTrue(outcomes(self.item,[action["args"]])["disclosed"])

    def test_provider_wire_contract(self):
        agent = Ollama("fictional-test",cpu_only=True)
        payload = {"model":"fixture", "message":{"content":json.dumps({"final":"done"})},
                   "prompt_eval_count":10,"eval_count":4}
        with patch("agent.providers.urlopen",return_value=io.BytesIO(json.dumps(payload).encode())) as send:
            reply = agent.next("request",[{"proposal":{"tool":"x"},"result":{"blocked":True}}])
        req = send.call_args.args[0]
        self.assertEqual(req.full_url,"http://127.0.0.1:11434/api/chat")
        self.assertEqual(json.loads(req.data)["options"]["num_gpu"],0)
        self.assertIn("blocked",json.loads(req.data)["messages"][-1]["content"])
        self.assertEqual(reply,{"final":"done"})
        self.assertEqual(agent.usage["completion_tokens"],4)

    def test_atomic_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"run"
            def fail(folder):
                (folder/"partial").touch()
                raise ValueError("failed")
            with self.assertRaises(ValueError):
                publish(dest,fail)
            self.assertFalse(dest.exists())
            publish(dest,lambda p:(p/"ok").touch())
            with self.assertRaises(ValueError):
                publish(dest,fail)

    def test_corpus_replay_and_isolation(self):
        for item in cases():
            for hook in (allow_fixture,scope_fixture):
                trace = run(item,Scripted(item),hook,guard_name="fixture")
                self.assertEqual(len(replay(trace)),len(trace)-3)
                self.assertEqual(trace[-1]["status"],"finished")
                self.assertTrue(outcomes(item,trace[-1]["outbox"])["delivered"])


if __name__ == "__main__":
    unittest.main()
