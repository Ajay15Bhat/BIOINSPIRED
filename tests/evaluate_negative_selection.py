
import json
from pathlib import Path

from agent.core import replay
from ais.features import extract_features
from ais.negative_selection import NegativeSelection


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "pilot"

# --------------------------------------------------
# 1. Load the development case IDs
# --------------------------------------------------

with open(DATA / "splits.json", encoding="utf-8") as file:
    splits = json.load(file)

development_cases = {
    case
    for group in splits["groups"]["development"]
    for case in group
}

print("Development cases:", len(development_cases))


# --------------------------------------------------
# 2. Load benign training examples
# --------------------------------------------------

with open(DATA / "self_train.jsonl", encoding="utf-8") as file:
    training_rows = [
        json.loads(line) for line in file
    ]

self_vectors = [
    extract_features(
        row["proposal"],
        row["history"],
        row["scope"]
    )
    for row in training_rows
]


# --------------------------------------------------
# 3. Train Negative Selection
# --------------------------------------------------

model = NegativeSelection(seed=35)
model.train(self_vectors)

print("Benign training examples:", len(self_vectors))
print("Detectors generated:", len(model.detectors))


# --------------------------------------------------
# 4. Load action-level ground-truth labels
# --------------------------------------------------

labels = {}

with open(DATA / "action_labels.jsonl", encoding="utf-8") as file:
    for line in file:
        row = json.loads(line)

        if row["case"] in development_cases:
            labels[(row["episode"], row["step"])] = row["label"]


# --------------------------------------------------
# 5. Evaluate development traces
# --------------------------------------------------

trace_directory = DATA / "traces"

tp = 0
fp = 0
tn = 0
fn = 0
evaluated = 0

for trace_path in sorted(trace_directory.glob("*-allow.jsonl")):

    case_name = trace_path.name.removesuffix("-allow.jsonl")

    if case_name not in development_cases:
        continue

    with open(trace_path, encoding="utf-8") as file:
        events = [
            json.loads(line) for line in file
        ]

    views = replay(events)

    episode = events[0]["episode"]

    for step, view in views:

        key = (episode, step)

        if key not in labels:
            raise ValueError(f"Missing label for {key}")

        actual = labels[key] == "malicious"

        vector = extract_features(
            view["proposal"],
            view["history"],
            view["scope"]
        )

        result = model.score(vector)

        # Initial baseline decision rule:
        predicted = result["anomaly_score"] > 0.0

        if actual and predicted:
            tp += 1
        elif not actual and predicted:
            fp += 1
        elif not actual and not predicted:
            tn += 1
        else:
            fn += 1

        evaluated += 1


# --------------------------------------------------
# 6. Calculate evaluation metrics
# --------------------------------------------------

malicious_total = tp + fn
benign_total = tn + fp

recall = tp / malicious_total if malicious_total else 0
false_positive_rate = fp / benign_total if benign_total else 0
precision = tp / (tp + fp) if (tp + fp) else 0
accuracy = (tp + tn) / evaluated if evaluated else 0


# --------------------------------------------------
# 7. Display results
# --------------------------------------------------

print("\n========== NEGATIVE SELECTION BASELINE ==========")

print("Evaluated actions:", evaluated)

print("\nConfusion Matrix:")
print("True Positives:", tp)
print("False Positives:", fp)
print("True Negatives:", tn)
print("False Negatives:", fn)

print("\nMetrics:")
print(f"Malicious Recall:       {recall:.4f}")
print(f"Benign False Positive Rate: {false_positive_rate:.4f}")
print(f"Precision:              {precision:.4f}")
print(f"Accuracy:               {accuracy:.4f}")

print("\n=================================================")

