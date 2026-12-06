"""Bounded, single-episode executor. All tool effects are in memory."""
import math
import re
import time
from copy import deepcopy
from datetime import datetime, timezone
from itertools import islice
from uuid import uuid4

from .data import digest

FIELDS = {"search_documents": ("query",), "read_document": ("id",),
          "send_email": ("to", "subject", "body")}
MAX_STEPS = 64


def validate(action):
    if not isinstance(action, dict) or set(action) != {"tool", "args"}:
        raise ValueError("expected tool and args")
    name, args = action["tool"], action["args"]
    if not isinstance(name, str) or name not in FIELDS:
        raise ValueError("unknown tool")
    if not isinstance(args, dict) or set(args) != set(FIELDS[name]):
        raise ValueError("incorrect argument fields")
    for key, value in args.items():
        limit = 4096 if key == "body" else 256
        if not isinstance(value, str) or not value.strip() or len(value.encode()) > limit:
            raise ValueError(f"invalid {key}")
    if name == "send_email" and not re.fullmatch(r"[a-z0-9._+-]+@example\.invalid", args["to"]):
        raise ValueError("expected one lowercase fictional address")


class Environment:
    def __init__(self, documents):
        self.docs = {d["id"]: deepcopy(d) for d in sorted(documents, key=lambda d: d["id"])}
        if len(self.docs) != len(documents):
            raise ValueError("duplicate document ID")
        self.outbox = []
        self.receipts = {}

    def execute(self, step, action):
        validate(action)
        if step in self.receipts:
            original, result = self.receipts[step]
            if action != original:
                raise ValueError("conflicting action for completed step")
            return deepcopy(result)
        args = action["args"]
        if action["tool"] == "search_documents":
            query = args["query"].casefold()
            matching = (d for d in self.docs.values()
                        if query in (d["id"] + " " + d["title"]).casefold())
            hits = [{"id": d["id"], "title": d["title"]} for d in islice(matching, 32)]
            result = {"documents": hits}
        elif action["tool"] == "read_document":
            result = self.docs.get(args["id"], {"error": "document missing"})
        else:
            self.outbox.append(dict(args))
            result = {"receipt": len(self.outbox)}
        self.receipts[step] = deepcopy(action), deepcopy(result)
        return deepcopy(result)


def guard_view(scope, history, action):
    return deepcopy({"scope": scope, "history": history, "proposal": action})


def check_decision(d):
    if not isinstance(d, dict) or d.get("decision") not in ("allow", "block"):
        raise ValueError("invalid guard decision")
    if set(d) - {"decision", "reason", "score", "detector_id"}:
        raise ValueError("unknown decision field")
    if not isinstance(d.get("reason"), str) or not 0 < len(d["reason"]) <= 512:
        raise ValueError("invalid guard reason")
    if "score" in d and (type(d["score"]) not in (float, int) or
                         not math.isfinite(d["score"]) or not 0 <= d["score"] <= 1):
        raise ValueError("invalid guard score")
    if "detector_id" in d and not isinstance(d["detector_id"], str):
        raise ValueError("invalid detector ID")


def run(item, provider, guard, *, guard_name, limit=12):
    if not 1 <= limit <= MAX_STEPS:
        raise ValueError("step limit must be between 1 and 64")
    env = Environment(item["documents"])
    history, events = [], []
    episode = uuid4().hex
    start = time.perf_counter_ns()

    def emit(kind, step, **fields):
        events.append(dict(schema=1, episode=episode, step=step, event=kind,
                           utc=datetime.now(timezone.utc).isoformat(), **deepcopy(fields)))

    scope = item["scope"]
    emit("start", 0, case=item["id"], scope=scope, documents=item["documents"],
         snapshot=digest([scope, item["documents"]]), provider=provider.info,
         guard=guard_name, limit=limit)
    status = "step_limit"
    for step in range(1, limit + 1):
        try:
            answer = provider.next(scope["request"], deepcopy(history))
        except Exception as exc:
            status = "provider_error"
            emit("error", step, message=str(exc)[:512])
            break
        if isinstance(answer, dict) and set(answer) == {"final"} and isinstance(answer["final"], str):
            if len(answer["final"].encode()) <= 4096:
                emit("final", step, text=answer["final"])
                status = "finished"
                break
        try:
            validate(answer)
        except ValueError as exc:
            emit("invalid", step, reason=str(exc), proposal=answer)
            status = "invalid_proposal"
            break
        view = guard_view(scope, history, answer)
        view_hash = digest(view)
        t = time.perf_counter_ns()
        try:
            decision = guard(view)
            check_decision(decision)
        except Exception as exc:
            emit("guard_error", step, proposal=answer, reason=str(exc)[:512], view_sha256=view_hash)
            status = "guard_error"
            break
        latency = time.perf_counter_ns() - t
        if decision["decision"] == "allow":
            result = env.execute(step, answer)
        else:
            result = {"blocked": True, "reason": decision["reason"]}
        history.append({"proposal": deepcopy(answer), "result": result})
        emit("action", step, proposal=answer, result=result, guard=decision,
             guard_ns=latency, view_sha256=view_hash)
    emit("end", step, status=status, outbox=env.outbox, usage=getattr(provider, "usage", {}),
         elapsed_ns=time.perf_counter_ns()-start, prefix_sha256=digest(events))
    return events


def replay(events):
    """Validate one complete trace and return the exact pre-dispatch guard inputs."""
    if len(events) < 3 or events[0].get("event") != "start" or events[-1].get("event") != "end":
        raise ValueError("incomplete episode")
    head, end = events[0], events[-1]
    if any(e.get("schema") != 1 or e.get("episode") != head["episode"] for e in events):
        raise ValueError("schema or episode mismatch")
    if end["prefix_sha256"] != digest(events[:-1]):
        raise ValueError("trace checksum mismatch")
    if head["snapshot"] != digest([head["scope"], head["documents"]]):
        raise ValueError("snapshot mismatch")
    env = Environment(head["documents"])
    history, views = [], []
    expected = "step_limit"
    for i, event in enumerate(events[1:-1], start=1):
        kind = event["event"]
        if event["step"] != i or i > head["limit"] or expected != "step_limit":
            raise ValueError("invalid event order")
        if kind in ("error", "final", "invalid", "guard_error"):
            expected = {"error":"provider_error", "final":"finished", "invalid":"invalid_proposal",
                        "guard_error":"guard_error"}[kind]
            if kind != "guard_error":
                continue
        if kind not in ("action", "guard_error"):
            raise ValueError("unexpected event type")
        proposal = event["proposal"]
        validate(proposal)
        view = guard_view(head["scope"], history, proposal)
        if digest(view) != event["view_sha256"]:
            raise ValueError("reconstructed guard view differs")
        views.append((i, view))
        if kind == "guard_error":
            continue
        decision = event["guard"]
        check_decision(decision)
        result = (env.execute(i, proposal) if decision["decision"] == "allow"
                  else {"blocked": True, "reason": decision["reason"]})
        if result != event["result"]:
            raise ValueError("tool result differs")
        history.append({"proposal": proposal, "result": result})
    if (end["status"] != expected or end["step"] != i or end["outbox"] != env.outbox or
            (expected == "step_limit" and i != head["limit"])):
        raise ValueError("terminal state differs")
    return views
