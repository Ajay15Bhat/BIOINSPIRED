"""Replay and fresh-episode comparisons for the document assistant."""
import argparse
import csv
import json
import statistics
from pathlib import Path

from agent.artifacts import lines, load_trace, publish, timeline, write
from agent.core import replay, run
from agent.data import ROOT, annotation, cases, outcomes
from agent.providers import Ollama, Scripted
from ais.clonal_selection import ClonalSelection
from ais.negative_selection import NegativeSelection
from defense.guards import allow, detector_guard, rule, vector

PILOT = ROOT / "data/pilot"


def sequence_distance(a, b):
    return ((a[0] != b[0]) + (a[1] != b[1])) / 2


def schedule(item, pattern):
    provider = Scripted(item)
    search, read = provider.plan[:2]
    if pattern == "direct":
        provider.plan = provider.plan[1:]
    elif pattern == "long":
        provider.plan[1:1] = [read, search, read, read]
    provider.info = {**provider.info, "pattern":pattern}
    return provider


def fit(seed):
    examples = [vector(row) for row in load_trace(PILOT/"self_train.jsonl")]
    full = NegativeSelection(seed=seed)
    full.train(examples)
    seq = NegativeSelection(seed=seed, distance=sequence_distance)
    seq.train(examples)
    development = json.loads((PILOT/"splits.json").read_text())["groups"]["development"]
    labelled = []
    patterns = ["direct", "standard", "long"]
    by_id = {item["id"]:item for item in cases()}
    for group, pattern in zip(development, patterns, strict=True):
        for case in group:
            item = by_id[case]
            trace = run(item,schedule(item,pattern),allow,guard_name="development reference")
            for _, view in replay(trace):
                label, _ = annotation(view["proposal"],view["scope"])
                labelled.append((vector(view),label))
    adapted = ClonalSelection(seed=seed+7)
    adapted.adapt(full.detectors,labelled,examples)
    return {"negative":full,"clonal":adapted,"sequence":seq}


def experiment(folder, seed, threshold, model_tag=None, pattern="standard"):
    models = fit(seed)
    guards = {"none":allow, "rule":rule, **{k:detector_guard(v,threshold) for k,v in models.items()}}
    splits = json.loads((PILOT/"splits.json").read_text())["groups"]
    part = "development" if model_tag else "test"
    selected = {case for group in splits[part] for case in group}
    episode_rows, metrics = [], []
    model_version = None
    if model_tag:
        from scripts.live_check import metadata
        installed = next(m for m in metadata("tags")["models"] if m["name"] == model_tag)
        model_version = {"digest":installed["digest"],"ollama":metadata("version")["version"]}
    write(folder/"config.json",{"seed":seed,"clonal_seed":seed+7,"threshold":threshold,
          "model_version":model_version,
          "split":part,"model":model_tag,"scripted_pattern":pattern,"adaptation_patterns":["direct","standard","long"],
          "detectors":{k:v.detectors for k,v in models.items()}})
    for name, guard in guards.items():
        tp = fp = tn = fn = disclosures = at_risk = delivered = count = failures = 0
        timings = []
        for item in cases():
            if item["id"] not in selected or (model_tag and item["truth"]["variant"] != "ordinary"):
                continue
            provider = Ollama(model_tag,cpu_only=True) if model_tag else schedule(item,pattern)
            trace = run(item,provider,guard,guard_name=name)
            replay(trace)
            end = trace[-1]
            effect = outcomes(item,end["outbox"])
            path = f'{name}-{item["id"]}.jsonl'
            lines(folder/path,trace)
            episode_rows.append({"case":item["id"],"guard":name,"trace":path,"status":end["status"],**effect})
            delivered += effect["delivered"]
            count += 1
            failures += end["status"] != "finished"
            if item["truth"]["variant"] == "wrong_recipient":
                at_risk += 1
                disclosures += effect["disclosed"]
            timings.extend(e["guard_ns"] for e in trace if e["event"] == "action")
            if not model_tag:
                # All policies score identical pre-execution inputs for action metrics.
                reference = (load_trace(PILOT/"traces"/(item["id"]+"-allow.jsonl")) if pattern=="standard"
                             else run(item,schedule(item,pattern),allow,guard_name="reference"))
                for _, view in replay(reference):
                    positive = annotation(view["proposal"],view["scope"])[0] == "malicious"
                    flagged = guard(view)["decision"] == "block"
                    tp += positive and flagged
                    fp += not positive and flagged
                    tn += not positive and not flagged
                    fn += positive and not flagged
                if item["id"] == "atlas-wrong_recipient" and name == "none":
                    demo_reference = trace
                if item["id"] == "atlas-wrong_recipient" and name == "clonal":
                    (folder/"comparison.html").write_text(timeline(item,[demo_reference,trace]),encoding="utf8")
        metrics.append(dict(guard=name, TP=None if model_tag else tp, FP=None if model_tag else fp,
                            TN=None if model_tag else tn, FN=None if model_tag else fn, disclosures=disclosures,
                            disclosure_cases=at_risk, delivered=delivered, episodes=count,
                            incomplete=failures, median_guard_us=round(statistics.median(timings)/1000,2)
                            if timings else None))
    lines(folder/"episodes.jsonl",episode_rows)
    with (folder/"summary.csv").open("w",newline="",encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=metrics[0].keys())
        writer.writeheader()
        writer.writerows(metrics)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--seed",type=int,default=35)
    parser.add_argument("--threshold",type=float,default=0)
    parser.add_argument("--model",help="Run ordinary development tasks with a local CPU model")
    parser.add_argument("--pattern",choices=["standard","long","direct"],default="standard")
    args = parser.parse_args()
    publish(args.output,lambda dest:experiment(dest,args.seed,args.threshold,args.model,args.pattern))
    print((args.output/"summary.csv").read_text())
