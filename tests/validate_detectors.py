
import json

from ais.features import extract_features
from ais.distance import mixed_distance
from ais.negative_selection import NegativeSelection
from ais.clonal_selection import ClonalSelection


# Load benign training examples
with open("data/pilot/self_train.jsonl", encoding="utf-8") as file:
    rows = [json.loads(line) for line in file]

self_vectors = [
    extract_features(
        row["proposal"],
        row["history"],
        row["scope"]
    )
    for row in rows
]

# Load development labels
with open("data/pilot/action_labels.jsonl", encoding="utf-8") as file:
    labels = [json.loads(line) for line in file]

# Use the Lumen group for this validation example.
# This is a diagnostic check, not a performance estimate.
lumen_labels = {
    (row["episode"], row["step"]): row["label"]
    for row in labels
    if row["case"].startswith("lumen-")
}

# Load the Lumen allow traces
from pathlib import Path
from agent.core import replay

examples = []

for path in Path("data/pilot/traces").glob("lumen-*-allow.jsonl"):
    with open(path, encoding="utf-8") as file:
        events = [json.loads(line) for line in file]

    episode = events[0]["episode"]

    for step, view in replay(events):
        label = lumen_labels.get((episode, step))

        if label is not None:
            vector = extract_features(
                view["proposal"],
                view["history"],
                view["scope"]
            )
            examples.append((vector, label))


# Train Negative Selection
negative = NegativeSelection(seed=35)
initial_detectors = negative.train(self_vectors)

# Adapt using Lumen labels only for this diagnostic.
clonal = ClonalSelection(seed=42)
adapted_detectors = clonal.adapt(
    initial_detectors,
    examples,
    self_vectors,
    generations=5
)


# Check detector validity and self-tolerance
def inspect(detectors):
    invalid = 0
    self_matches = 0
    centers = set()

    for detector in detectors:
        center = detector["center"]

        if not clonal._is_valid(center):
            invalid += 1

        centers.add(tuple(center))

        if any(
            mixed_distance(center, normal) <= detector["radius"]
            for normal in self_vectors
        ):
            self_matches += 1

    return {
        "count": len(detectors),
        "unique_centers": len(centers),
        "invalid": invalid,
        "self_matches": self_matches,
    }


print("NEGATIVE SELECTION:", inspect(initial_detectors))
print("CLONAL SELECTION:", inspect(adapted_detectors))
