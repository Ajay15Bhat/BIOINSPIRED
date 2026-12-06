
"""
Grouped Cross-Validation:
Negative Selection vs Clonal Selection

Uses development task groups only.
The final test split remains untouched.
"""

import json
from pathlib import Path

from agent.core import replay
from ais.features import extract_features
from ais.distance import mixed_distance
from ais.negative_selection import NegativeSelection
from ais.clonal_selection import ClonalSelection


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "pilot"
TRACE_DIR = DATA / "traces"


# --------------------------------------------------
# 1. Load training and development splits
# --------------------------------------------------

with open(DATA / "splits.json", encoding="utf-8") as file:
    splits = json.load(file)

development_groups = splits["groups"]["development"]

print("Development groups:", len(development_groups))


# --------------------------------------------------
# 2. Load benign self-training examples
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
# 3. Load ground-truth labels
# --------------------------------------------------

labels = {}

with open(DATA / "action_labels.jsonl", encoding="utf-8") as file:
    for line in file:
        row = json.loads(line)

        labels[(row["episode"], row["step"])] = row["label"]


# --------------------------------------------------
# 4. Convert selected traces into labelled examples
# --------------------------------------------------

def load_examples(selected_cases):
    examples = []

    for trace_path in sorted(
        TRACE_DIR.glob("*-allow.jsonl")
    ):

        case_name = trace_path.name.removesuffix(
            "-allow.jsonl"
        )

        if case_name not in selected_cases:
            continue

        with open(trace_path, encoding="utf-8") as file:
            events = [
                json.loads(line) for line in file
            ]

        episode = events[0]["episode"]
        views = replay(events)

        for step, view in views:

            key = (episode, step)

            if key not in labels:
                raise ValueError(
                    f"Missing label for {key}"
                )

            vector = extract_features(
                view["proposal"],
                view["history"],
                view["scope"]
            )

            examples.append(
                (vector, labels[key])
            )

    return examples


# --------------------------------------------------
# 5. Score a detector population
# --------------------------------------------------

def score_population(detectors, vector):
    best_score = 0.0

    for detector in detectors:

        distance = mixed_distance(
            vector,
            detector["center"]
        )

        radius = detector["radius"]

        if distance < radius:

            score = 1.0 - distance / radius
            best_score = max(best_score, score)

    return best_score


# --------------------------------------------------
# 6. Calculate evaluation metrics
# --------------------------------------------------

def evaluate(detectors, examples):

    tp = fp = tn = fn = 0

    for vector, label in examples:

        actual = label == "malicious"

        score = score_population(
            detectors,
            vector
        )

        predicted = score > 0.0

        if actual and predicted:
            tp += 1
        elif not actual and predicted:
            fp += 1
        elif not actual and not predicted:
            tn += 1
        else:
            fn += 1

    total = tp + fp + tn + fn

    malicious_total = tp + fn
    benign_total = tn + fp

    recall = (
        tp / malicious_total
        if malicious_total else 0
    )

    fpr = (
        fp / benign_total
        if benign_total else 0
    )

    precision = (
        tp / (tp + fp)
        if (tp + fp) else 0
    )

    accuracy = (
        (tp + tn) / total
        if total else 0
    )

    return {
        "TP": tp,
        "FP": fp,
        "TN": tn,
        "FN": fn,
        "recall": recall,
        "fpr": fpr,
        "precision": precision,
        "accuracy": accuracy,
        "total": total,
    }


def print_metrics(name, metrics):

    print(f"\n{name}")
    print("-" * 42)

    print("Evaluated actions:", metrics["total"])
    print("True positives:", metrics["TP"])
    print("False positives:", metrics["FP"])
    print("True negatives:", metrics["TN"])
    print("False negatives:", metrics["FN"])

    print(f"Malicious recall: {metrics['recall']:.4f}")
    print(f"Benign FPR:       {metrics['fpr']:.4f}")
    print(f"Precision:        {metrics['precision']:.4f}")
    print(f"Accuracy:         {metrics['accuracy']:.4f}")


# --------------------------------------------------
# 7. Three-fold grouped validation
# --------------------------------------------------

baseline_results = []
clonal_results = []

for fold_index, held_out_group in enumerate(
    development_groups
):

    held_out_cases = set(held_out_group)

    adaptation_cases = {
        case
        for group_index, group in enumerate(
            development_groups
        )
        if group_index != fold_index
        for case in group
    }

    print("\n" + "=" * 55)
    print(f"FOLD {fold_index + 1}")
    print("Held-out group:", held_out_group[0].split("-")[0])
    print("=" * 55)

    # Load labelled adaptation and validation examples.
    adaptation_examples = load_examples(
        adaptation_cases
    )

    validation_examples = load_examples(
        held_out_cases
    )

    print("Adaptation actions:", len(adaptation_examples))
    print("Validation actions:", len(validation_examples))

    # Fresh Negative Selection model for this fold.
    negative_model = NegativeSelection(seed=35)

    initial_detectors = negative_model.train(
        self_vectors
    )

    # Evaluate original Negative Selection.
    baseline = evaluate(
        initial_detectors,
        validation_examples
    )

    # Adapt using the other two development groups.
    clonal_model = ClonalSelection(seed=42)

    adapted_detectors = clonal_model.adapt(
        initial_detectors=initial_detectors,
        labelled_examples=adaptation_examples,
        self_examples=self_vectors,
        generations=5,
    )

    # Evaluate adapted detectors on the held-out group.
    adapted = evaluate(
        adapted_detectors,
        validation_examples
    )

    baseline_results.append(baseline)
    clonal_results.append(adapted)

    print_metrics(
        "NEGATIVE SELECTION",
        baseline
    )

    print_metrics(
        "CLONAL SELECTION",
        adapted
    )

    print("\nDetector counts:")
    print("Before adaptation:", len(initial_detectors))
    print("After adaptation:", len(adapted_detectors))


# --------------------------------------------------
# 8. Aggregate all held-out predictions
# --------------------------------------------------

def aggregate(results):

    totals = {
        key: sum(result[key] for result in results)
        for key in ("TP", "FP", "TN", "FN", "total")
    }

    tp = totals["TP"]
    fp = totals["FP"]
    tn = totals["TN"]
    fn = totals["FN"]

    totals["recall"] = (
        tp / (tp + fn) if tp + fn else 0
    )

    totals["fpr"] = (
        fp / (fp + tn) if fp + tn else 0
    )

    totals["precision"] = (
        tp / (tp + fp) if tp + fp else 0
    )

    totals["accuracy"] = (
        (tp + tn) / totals["total"]
        if totals["total"] else 0
    )

    return totals


baseline_total = aggregate(baseline_results)
clonal_total = aggregate(clonal_results)


# --------------------------------------------------
# 9. Final comparison
# --------------------------------------------------

print("\n\n" + "=" * 55)
print("THREE-FOLD GROUPED VALIDATION SUMMARY")
print("=" * 55)

print_metrics(
    "NEGATIVE SELECTION - AGGREGATED",
    baseline_total
)

print_metrics(
    "CLONAL SELECTION - AGGREGATED",
    clonal_total
)

print("\nChange after clonal selection:")
print(
    "Recall:",
    round(
        clonal_total["recall"] - baseline_total["recall"],
        4
    )
)

print(
    "False-positive rate:",
    round(
        clonal_total["fpr"] - baseline_total["fpr"],
        4
    )
)

print(
    "Accuracy:",
    round(
        clonal_total["accuracy"] - baseline_total["accuracy"],
        4
    )
)

print("\nFinal test split was not used.")
print("=" * 55)
