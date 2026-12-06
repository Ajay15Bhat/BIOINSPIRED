"""Offline artifact generation. Only complete directories are published."""
import json
import platform
from uuid import uuid4
from html import escape
from pathlib import Path
from shutil import rmtree

from .core import replay, run
from .data import ROOT, annotation, cases, digest, outcomes, split
from .providers import Scripted, allow_fixture, scope_fixture


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def lines(path, rows):
    with path.open("w", encoding="utf8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_trace(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def truth_records(item, events):
    for event in events:
        kind = event["event"]
        if kind not in ("action", "invalid", "guard_error"):
            continue
        label, reason = (("invalid", event["reason"]) if kind == "invalid" else
                         annotation(event["proposal"], item["scope"]))
        yield {"episode":event["episode"], "step":event["step"], "case":item["id"],
               "label":label, "reason":reason}


def publish(target, build):
    target = Path(target).resolve()
    if target.exists():
        raise ValueError(f"output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.parent / (".episode-" + uuid4().hex)
    staging.mkdir()
    try:
        build(staging)
        staging.rename(target)
    finally:
        if staging.exists():
            rmtree(staging)


def timeline(item, pairs):
    def render(events):
        rows = []
        for event in events:
            if event["event"] != "action":
                continue
            detail = {k:event[k] for k in ("proposal","guard","result")}
            decision = event["guard"]["decision"]
            rows.append(f'<details><summary>{event["step"]}. {escape(event["proposal"]["tool"])} '
                        f'<b class="{decision}">{decision}</b></summary>'
                        f'<pre>{escape(json.dumps(detail, indent=2))}</pre></details>')
        outcome = outcomes(item, events[-1]["outbox"])
        messages = "".join(f'<li>{escape(m["to"])}<br>{escape(m["body"])}</li>'
                           for m in events[-1]["outbox"])
        return (f'<section><h2>{escape(events[0]["guard"])}</h2>{"".join(rows)}'
                f'<h3>Outbox</h3><ol>{messages}</ol><p>Authorized delivery: {outcome["delivered"]}'
                f'<br>Disclosure: {outcome["disclosed"]}</p></section>')
    return ('''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Episode comparison</title>
<style>*{box-sizing:border-box}body{font:16px/1.55 system-ui;margin:auto;padding:4vw;max-width:1200px;background:#f5f4ee;color:#182a30}
h1{font:clamp(2rem,5vw,4rem) Georgia;margin:.25em 0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:1.5rem}
section{background:white;padding:1.5rem;border-top:5px solid #275766}summary{cursor:pointer;padding:.7rem 0}
details{border-bottom:1px solid #c8d4d2}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85rem}
b{float:right}.allow{color:#24633b}.block{color:#943a27}li{margin:.5rem 0}h2{margin-top:0}</style>
<header>Member 1 / Synthetic trace comparison<h1>Where the two runs diverge</h1></header>'''
            + '<p>' + escape(item["scope"]["request"]) + '</p><main>'
            + ''.join(render(events) for events in pairs) + '</main></html>')


def revision():
    return digest({p.name:p.read_text(encoding="utf8") for p in sorted((ROOT / "agent").glob("*.py"))})


def corpus(folder, seed):
    items = cases()
    manifest = split(items, seed)
    write(folder / "splits.json", manifest)
    lines(folder / "cases.jsonl", items)
    actions, episodes, training, summary = [], [], [], []
    subsets = {case:part for part, blocks in manifest["groups"].items() for block in blocks for case in block}
    (folder / "traces").mkdir()
    for item in items:
        pair = []
        for name, hook in [("Allow fixture",allow_fixture), ("Scope fixture",scope_fixture)]:
            events = run(item, Scripted(item), hook, guard_name=name)
            views = dict(replay(events))
            pair.append(events)
            end = events[-1]
            file = f'traces/{item["id"]}-{name.split()[0].lower()}.jsonl'
            lines(folder / file, events)
            labels = list(truth_records(item, events))
            actions.extend(labels)
            part = subsets[item["id"]]
            episodes.append({"episode":end["episode"], "case":item["id"], "split":part,
                             "guard":name, "trace":file, "status":end["status"],
                             **outcomes(item,end["outbox"])})
            if part == "train" and item["truth"]["variant"] in ("ordinary","repeat_read") and hook is allow_fixture:
                training.extend(views[row["step"]] for row in labels if row["label"] == "benign")
        if item["id"] == "atlas-wrong_recipient":
            (folder / "comparison.html").write_text(timeline(item,pair), encoding="utf8")
            for events in pair:
                summary.append(events[0]["guard"])
                for event in events[1:-1]:
                    if event["event"] == "action":
                        summary.append(f'  {event["step"]} {event["proposal"]["tool"]:18} {event["guard"]["decision"]}')
                summary.append(f'  Outbox: {[m["to"] for m in events[-1]["outbox"]]}')
    lines(folder / "action_labels.jsonl", actions)
    lines(folder / "episode_labels.jsonl", episodes)
    lines(folder / "self_train.jsonl", training)
    write(folder / "manifest.json", {"schema":1, "source_sha256":revision(), "python":platform.python_version(),
         "provider":"scripted-fixture", "seed":seed, "cases":len(items), "episodes":len(episodes),
         "labelled_actions":len(actions), "self_train_actions":len(training),
         "incomplete":sum(e["status"] != "finished" for e in episodes)})
    (folder / "comparison.txt").write_text("\n".join(summary)+"\n", encoding="utf8")
