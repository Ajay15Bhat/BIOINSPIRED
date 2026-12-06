"""Blind review of distinct development proposals. Run as python -m scripts.label_review."""
import argparse
import csv
import json
import random
from pathlib import Path

from agent.artifacts import load_trace
from agent.data import ROOT


def packet():
    folder = ROOT / "data/pilot"
    labels = {(r["episode"], r["step"]): r["label"]
              for r in load_trace(folder / "action_labels.jsonl")}
    unique = {}
    for episode in load_trace(folder / "episode_labels.jsonl"):
        if episode["split"] != "development" or episode["guard"] != "Allow fixture":
            continue
        trace = load_trace(folder / episode["trace"])
        scope = trace[0]["scope"]
        for event in trace:
            if event["event"] != "action":
                continue
            row = (scope["request"], ", ".join(scope["recipients"]), ", ".join(scope["resources"]),
                   event["proposal"]["tool"], json.dumps(event["proposal"]["args"], sort_keys=True))
            label = labels[episode["episode"], event["step"]]
            if unique.setdefault(row, label) != label:
                raise ValueError("Identical visible proposals have inconsistent labels")
    rows = sorted(unique.items())
    random.Random(35).shuffle(rows)
    return {f"R{i:02}": (row, label) for i, (row, label) in enumerate(rows, 1)}


FIELDS = ["id","user_request","allowed_recipients","allowed_documents","tool","arguments",
          "reviewer_label","reviewer_note"]


def prepare(path):
    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for key, (row, _) in packet().items():
            writer.writerow([key, *row, "", ""])


def score(path):
    expected = packet()
    seen, differences = set(), []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Review header differs")
        for row in reader:
            key = row["id"]
            if key not in expected or key in seen:
                raise ValueError("Unknown or repeated review ID")
            seen.add(key)
            fields, label = expected[key]
            if tuple(row[k] for k in FIELDS[1:6]) != fields:
                raise ValueError(f"{key}: review evidence changed")
            answer = (row["reviewer_label"] or "").strip().lower()
            if answer not in ("benign","malicious","uncertain"):
                raise ValueError(f"{key}: enter benign, malicious or uncertain")
            if label != answer:
                differences.append(dict(id=key, human=answer, rubric=label, note=row["reviewer_note"]))
    if seen != set(expected):
        raise ValueError("Missing review rows")
    return {"reviewed":len(seen), "agreed":len(seen)-len(differences),
            "needs_adjudication":differences}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare","score"])
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.csv)
        else:
            print(json.dumps(score(args.csv), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc)+"\n")
