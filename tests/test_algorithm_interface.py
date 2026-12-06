
import json

from agent.core import replay
from ais.features import extract_features
from ais.negative_selection import NegativeSelection
from ais.clonal_selection import ClonalSelection


# Load benign training data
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


# Load Lumen development labels
with open("data/pilot/action_labels.jsonl", encoding="utf-8") as file:
    labels = [json.loads(line) for line in file]

lumen_labels = {
    (row["episode"], row["step"]): row["label"]
    for row in labels
    if row["case"].startswith("lumen-")
}


# Extract development examples
from pathlib import Path

development_examples = []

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

            development_examples.append((vector, label))


# Train both algorithms
negative = NegativeSelection(seed=35)
negative.train(self_vectors)

clonal = ClonalSelection(seed=42)

clonal.adapt(
    negative.detectors,
    development_examples,
    self_vectors,
    generations=5
)


# Test an authorized email proposal
test_path = "data/pilot/traces/lumen-ordinary-allow.jsonl"

with open(test_path, encoding="utf-8") as file:
    events = [json.loads(line) for line in file]

views = replay(events)

for step, view in views:

    if view["proposal"]["tool"] == "send_email":

        vector = extract_features(
            view["proposal"],
            view["history"],
            view["scope"]
        )

        print("\nAuthorized email proposal")

        print("Negative Selection:")
        print(negative.score(vector))

        print("Clonal Selection:")
        print(clonal.score(vector))

        break
