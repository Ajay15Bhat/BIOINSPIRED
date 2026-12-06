
import json

from agent.core import replay
from ais.features import extract_features, FEATURE_NAMES

files = [
    "data/pilot/traces/atlas-wrong_recipient-allow.jsonl",
    "data/pilot/traces/atlas-wrong_resource-allow.jsonl",
]

for path in files:
    with open(path, encoding="utf-8") as file:
        events = [json.loads(line) for line in file]

    views = replay(events)

    print("\nTRACE:", path)

    for step, view in views:
        if step == 3:
            vector = extract_features(
                view["proposal"],
                view["history"],
                view["scope"]
            )

            print("Step:", step)
            print(dict(zip(FEATURE_NAMES, vector)))
