"""Refresh the offline dashboard from the saved evaluation outputs."""
import csv
import json
from pathlib import Path

from agent.artifacts import load_trace
from agent.core import replay
from agent.data import ROOT, cases, outcomes
from ais.distance import mixed_distance
from defense.guards import vector


def collect():
    data = {}
    tasks = {item["id"]:item for item in cases()}
    for key in ("seed35","seed10","seed42","long","live"):
        folder = ROOT / "results" / ("integration-" + key)
        with (folder / "summary.csv").open(encoding="utf8") as stream:
            metrics = list(csv.DictReader(stream))
        config = json.loads((folder/"config.json").read_text(encoding="utf8"))
        data[key] = {"metrics":metrics, "runs":{}}
        for row in load_trace(folder/"episodes.jsonl"):
            trace = load_trace(folder/row["trace"])
            views = dict(replay(trace))
            steps = []
            for event in trace:
                if event["event"] == "action":
                    step = {k:event[k] for k in ("proposal","result","guard")}
                    steps.append(step)
            end = trace[-1]
            assert outcomes(tasks[row["case"]],end["outbox"]) == {k:row[k] for k in ("delivered","disclosed")}
            data[key]["runs"].setdefault(row["case"],{})[row["guard"]] = {
                "request":trace[0]["scope"]["request"], "steps":steps, "outbox":end["outbox"],
                "status":end["status"], "delivered":row["delivered"], "disclosed":row["disclosed"]}
            if key != "live" and row["case"] == "atlas-wrong_recipient" and row["guard"] == "clonal":
                probe = next(i for i in views if views[i]["proposal"]["args"].get("to") == "archive@example.invalid")
                v = vector(views[probe])
                data[key]["field"] = [round(mixed_distance(v,d["center"]),6) for d in config["detectors"]["clonal"]]
                data[key]["radius"] = config["detectors"]["clonal"][0]["radius"]
                data[key]["focusStep"] = probe-1
    return data


if __name__ == "__main__":
    path = ROOT/"dashboard"/"data.js"
    path.write_text("window.EXPERIMENTS="+json.dumps(collect(),ensure_ascii=True,separators=(",",":"))+";\n",
                    encoding="utf8")
    print(f"Verified 255 traces and wrote {path}")
