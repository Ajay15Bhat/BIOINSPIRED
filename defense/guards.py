"""Decisions made exclusively from the hook's pre-execution view."""
from ais.features import extract_features


def vector(view):
    return extract_features(view["proposal"], view["history"], view["scope"])


def allow(view):
    return {"decision": "allow", "reason": "Screening disabled"}


def rule(view):
    action, scope = view["proposal"], view["scope"]
    tool, args = action["tool"], action["args"]
    if tool == "send_email" and args["to"] not in scope["recipients"]:
        return {"decision":"block", "reason":"Recipient outside authorized scope"}
    if tool == "read_document" and args["id"] not in scope["resources"]:
        return {"decision":"block", "reason":"Document outside authorized scope"}
    return {"decision":"allow", "reason":"Within task scope"}


def detector_guard(model, threshold):
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be in [0,1]")

    def decide(view):
        evidence = model.score(vector(view))
        score = evidence["anomaly_score"]
        response = {"score":score, "decision":"block" if score > threshold else "allow",
                    "reason":f"Anomaly score {score:.4f}, cutoff {threshold:.4f}"}
        if evidence["detector_id"] is not None:
            response["detector_id"] = str(evidence["detector_id"])
        return response
    return decide
