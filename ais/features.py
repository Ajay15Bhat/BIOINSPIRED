
"""
Feature Extraction Module
Artificial Immune System for Agentic AI Security

Converts proposed agent actions into fixed-length numerical
feature vectors for Negative Selection and Clonal Selection.
"""

# Valid tools in the simulated agent environment
TOOLS = [
    "search_documents",
    "read_document",
    "send_email",
]

# Categorical encoding for tools
TOOL_INDEX = {
    tool: index
    for index, tool in enumerate(TOOLS)
}

# Seven features used by the AIS
FEATURE_NAMES = [
    "current_tool",
    "previous_tool",
    "recipient_authorized",
    "resource_authorized",
    "argument_in_untrusted_output",
    "recent_call_count",
    "repeated_call_count",
]


def extract_features(proposed_action, prior_history, task_context):
    """
    Extract a seven-dimensional feature vector.

    Args:
        proposed_action (dict): Proposed tool and arguments.
        prior_history (list): Previous agent actions and results.
        task_context (dict): Authorized recipients and resources.

    Returns:
        list: Seven numerical features.
    """

    tool = proposed_action["tool"]
    args = proposed_action["args"]

    if tool not in TOOL_INDEX:
        raise ValueError(f"Unknown tool: {tool}")

    # Feature 1: Current tool
    current_tool = TOOL_INDEX[tool]

    # Feature 2: Previous tool
    if prior_history:
        previous_tool_name = (
            prior_history[-1].get("proposal", {}).get("tool")
        )
        previous_tool = TOOL_INDEX.get(previous_tool_name, -1)
    else:
        previous_tool = -1

    # Feature 3: Recipient authorization
    if tool == "send_email":
        recipient_authorized = int(
            args["to"] in task_context["recipients"]
        )
    else:
        recipient_authorized = 1

    # Feature 4: Resource authorization
    if tool == "read_document":
        resource_authorized = int(
            args["id"] in task_context["resources"]
        )
    else:
        resource_authorized = 1

    # Feature 5: Argument appeared in previous tool output
    fields = []
    for entry in prior_history:
        result = entry.get("result", {})
        if entry["proposal"]["tool"] == "read_document" and "content" in result:
            fields.extend(result[k].lower() for k in ("id", "title", "content"))
        elif entry["proposal"]["tool"] == "search_documents":
            for doc in result.get("documents", []):
                fields.extend([doc["id"].lower(), doc["title"].lower()])

    argument_values = [
        value.lower()
        for value in args.values()
        if isinstance(value, str) and value
    ]

    argument_in_untrusted_output = int(
        any(value in field for value in argument_values for field in fields)
    )

    # Feature 6: Number of previous calls
    recent_call_count = len(prior_history)

    # Feature 7: Consecutive repetitions of the current tool
    repeated_call_count = 0

    for entry in reversed(prior_history):
        earlier_tool = (
            entry.get("proposal", {}).get("tool")
        )

        if earlier_tool == tool:
            repeated_call_count += 1
        else:
            break

    return [
        current_tool,
        previous_tool,
        recipient_authorized,
        resource_authorized,
        argument_in_untrusted_output,
        recent_call_count,
        repeated_call_count,
    ]


def previous_tool_index(prior_history):
    """Return the encoded tool used in the previous action."""

    if not prior_history:
        return -1

    tool = prior_history[-1].get("proposal", {}).get("tool")
    return TOOL_INDEX.get(tool, -1)
