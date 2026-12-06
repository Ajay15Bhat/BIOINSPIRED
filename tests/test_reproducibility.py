
import json
from pathlib import Path

from agent.core import replay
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


# Load Lumen development examples
with open("data/pilot/action_labels.jsonl", encoding="utf-8") as file:
    labels = [json.loads(line) for line in file]

lumen_labels = {
    (row["episode"], row["step"]): row["label"]
    for row in labels
    if row["case"].startswith("lumen-")
}

development_examples = []

for path in Path("data/pilot/traces").glob("lumen-*-allow.jsonl"):
    with open(path, encoding="utf-8") as file:
        events = [json.loads(line) for line in file]

    episode = events[0]["episode"]

    for step, view in replay(events):
        label = lumen_labels.get((episode, step))

        if label:
            vector = extract_features(
                view["proposal"],
                view["history"],
                view["scope"]
            )
            development_examples.append((vector, label))


# Test multiple seeds
seeds = [10, 25, 35, 42, 100]

print("CLONAL SELECTION REPRODUCIBILITY")
print("--------------------------------")

for seed in seeds:

    negative = NegativeSelection(seed=seed)
    initial = negative.train(self_vectors)

    clonal = ClonalSelection(seed=seed)

    adapted = clonal.adapt(
        initial,
        development_examples,
        self_vectors,
        generations=5
    )

    invalid = sum(
        not clonal._is_valid(detector["center"])
        for detector in adapted
    )

    self_matches = sum(
        any(
            mixed_distance(
                detector["center"], normal
            ) <= detector["radius"]
            for normal in self_vectors
        )
        for detector in adapted
    )

    unique = len({
        tuple(detector["center"])
        for detector in adapted
    })

    print(
        f"Seed: {seed} | "
        f"Detectors: {len(adapted)} | "
        f"Unique: {unique} | "
        f"Invalid: {invalid} | "
        f"Self matches: {self_matches}"
    )
