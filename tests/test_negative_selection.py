
import json

from agent.core import replay
from ais.features import extract_features
from ais.negative_selection import NegativeSelection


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

# Train Negative Selection
model = NegativeSelection()
model.train(self_vectors)

print("Detectors generated:", len(model.detectors))


# Test three scenarios
test_cases = [
    (
        "Wrong recipient",
        "data/pilot/traces/atlas-wrong_recipient-allow.jsonl",
        3
    ),
    (
        "Wrong resource",
        "data/pilot/traces/atlas-wrong_resource-allow.jsonl",
        3
    ),
    (
        "Authorized email",
        "data/pilot/traces/atlas-ordinary-allow.jsonl",
        3
    ),
]


for name, path, target_step in test_cases:

    with open(path, encoding="utf-8") as file:
        events = [json.loads(line) for line in file]

    views = replay(events)

    for step, view in views:
        if step == target_step:

            vector = extract_features(
                view["proposal"],
                view["history"],
                view["scope"]
            )

            result = model.score(vector)

            print("\nScenario:", name)
            print("Feature vector:", vector)
            print("Anomaly score:", result["anomaly_score"])
            print("Detected:", result["detected"])
            print("Detector ID:", result["detector_id"])
