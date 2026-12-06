# Artificial Immune System for Agentic AI Security

**Implementation update, 3 December 2026.** Member 1's runnable Python environment, labelled pilot, replay tests, timing results and demonstration are available in the [workspace README](README.md). The following sections preserve the original team proposal and ownership assignments.

A three-person Bio-Inspired Engineering EL project that uses immune-inspired algorithms to detect suspicious tool calls made by an LLM agent.

**Final deliverables:** working prototype, college research paper, and project report.

**Main research question:** Can negative selection and clonal selection reduce malicious agent actions while preserving legitimate task completion?

## 1. Project scope

Build one document-and-email assistant with three simulated tools: `search_documents`, `read_document`, and `send_email`. The assistant completes user tasks while a security layer checks each proposed tool call before execution.

- **Normal task:** Read project notes and email a summary to the recipient specified by the user.
- **Attack scenario:** A retrieved document contains instructions that attempt to redirect the agent to send information to an unauthorized recipient.
- **Expected defense:** Detect the suspicious proposed action, block it, and record the reason.

Use mock documents, fictional data, and a simulated email outbox. Keep the initial project focused on indirect prompt injection leading to unauthorized tool use. This is a prototype, not a general guarantee of agent security.

## 2. Methodology

### Step 1 — Collect and label agent behaviour

Run benign tasks and attacked versions of those tasks. Record the user request, document content, proposed tool calls, arguments, tool results, timestamps, defense decisions, and final outcomes.

Maintain two kinds of labels: action-level labels for malicious/benign calls and episode-level labels for attacker success and legitimate task completion. An attacked episode can still contain benign actions.

Start with a small pilot to debug the pipeline, then expand according to runtime and API budget. AgentDojo can supply benchmark environments; InjecAgent can supply indirect-injection examples. Choose one compatible subset first, and distinguish benchmark cases from your own synthetic cases.

### Step 2 — Represent normal behaviour (self)

Convert each proposed tool call and its available history into a fixed-length feature vector. Start with:

- Current and previous tool, encoded categorically.
- Action category: read, write, or send.
- Whether the recipient/destination matches one explicitly authorized in the user request.
- Whether the action accesses a resource within the task scope.
- Whether argument values appeared in untrusted tool output.
- Recent call count and repeated-call count.

For the initial controlled tasks, store allowed recipients and resources as structured task metadata. Document this assumption: reliable authorization extraction from arbitrary natural-language tasks is outside the initial scope. Appearance in untrusted output is a risk feature, not proof of malicious intent.

Fit normalization and the normal profile using benign training data only. Tool order alone is insufficient: a normal and malicious run can both follow `search → read → send`.

### Step 3 — Negative selection

Treat normal training vectors as **self**. Generate candidate detectors in the valid feature space, rejecting candidates that match self examples.

Suggested first implementation:

1. Define a weighted distance: categorical mismatch for categorical features and normalized distance for numeric features.
2. Give each candidate detector a center and matching radius.
3. Discard detectors whose matching region contains benign training examples.
4. Retain a bounded, diverse detector population.
5. Score a new action by its strongest detector match; return zero if no detector matches.

A possible match score is `max(0, 1 - distance(action, center) / radius)`, with a positive radius. The maximum score across detectors is an anomaly score, not a calibrated probability. Tune the decision threshold on validation data. Document detector count, radii, distance weights, random seeds, and generation limits.

Candidate generation must preserve valid feature values; do not create fractional tool identities or impossible categories. Finite detectors may leave malicious regions uncovered, which should be discussed as a limitation.

### Step 4 — Clonal selection and adaptation

Use confirmed, labelled development examples to evaluate detector usefulness. Reward malicious-action coverage and penalize false positives on benign development examples.

Clone useful detectors, mutate their centers/radii within valid bounds, recheck them against self data, and retain a diverse population of fixed maximum size. Compare the adapted population with the original population.

Do not learn automatically from every alert. An unusual action may be legitimate, and unverified feedback can corrupt the detector. Keep final test examples out of adaptation.

### Step 5 — Detection and response

Place the security layer before tool execution:

```text
User request → LLM agent → Proposed tool call
                                  ↓
                           Feature extraction
                                  ↓
                             AIS scoring
                                  ↓
                           Allow / block
                                  ↓
                       Tool result or block notice
                                  ↓
                            Agent continues
```

Log the decision, score, matched detector, and relevant feature values. Set a maximum number of agent steps so blocked actions cannot cause endless retries. A dashboard can display these logs after the core system works.

### Step 6 — Evaluate

Run the same task set with the following configurations:

| Configuration | Purpose |
|---|---|
| No defense | Establish original attack success and task completion |
| Simple rule-based defense | Test how much explicit recipient/resource rules already solve |
| Negative selection only | Measure the initial immune-inspired detector |
| Negative selection + clonal selection | Measure the added value of adaptation |
| Optional: Isolation Forest | Compare against a conventional anomaly detector using the same features |

Report attack success rate, malicious-action detection recall, benign-action false-positive rate, legitimate task completion, and added detection latency. Keep action-level metrics separate from episode-level metrics. Report counts and denominators, not just percentages.

Offline replay supports detector comparisons, but live defended runs are needed to measure task completion and attack success because blocking changes the agent's subsequent behaviour.

## 3. Experimental discipline

- Create separate training, validation/development, and final test splits.
- Group related task variants and attack templates together when splitting to reduce leakage.
- Learn self from benign training examples; use development examples for thresholds and adaptation.
- Freeze the design before evaluating the final test set.
- Hold out an attack family if claiming generalization to unseen attack types.
- Include unusual but legitimate tasks to test false alarms.
- Repeat randomized detector experiments across several seeds; report mean and variation.
- Record model version, prompts, benchmark version, configuration, seeds, API usage, and runtime.
- Define attacker success and legitimate task success using explicit checks in the mock environment wherever possible.
- Report failures honestly. Lower attack success is not useful if legitimate tasks also stop succeeding.

## 4. Three-person work division

| Owner | Implementation | Writing responsibility |
|---|---|---|
| Member 1 — Agent and data | Agent loop, simulated tools, task cases, logging, labels, data splits | Problem setting, dataset, experimental environment |
| Member 2 — AIS algorithms | Features, distance function, self model, negative selection, clonal selection | Biological inspiration and methodology |
| Member 3 — Integration and evaluation | Pre-execution guard, baselines, experiment runner, metrics, demo | Results, discussion, limitations, document integration |

All members review results and contribute to both documents. Agree on shared interfaces before implementing separate modules:

```python
extract_features(proposed_action, prior_history, task_context) -> feature_vector
detector.score(feature_vector) -> score_and_explanation
guard.decide(score_and_explanation, threshold) -> allow_or_block
```

Feature extraction must only use information available before the proposed action executes. Labels are for training/evaluation and must not leak into runtime features.

## 5. Starting workflow

### First three working days

1. **Day 1:** Create the repository, choose the LLM/API, define simulated tools, agree on the task schema and log format, and write a one-page problem statement.
2. **Day 2:** Run one benign task and one attacked task end to end. Save and inspect their traces together. Confirm that outcome checks work.
3. **Day 3:** Implement feature extraction and the rule-based baseline. Create a small, varied pilot dataset and establish the split strategy.

Do not start with the dashboard. The first milestone is a reproducible agent run with useful logs.

### Provisional six-week schedule

| Week | Milestone |
|---|---|
| 1 | Scope, initial literature review, simulated agent, pilot traces, shared interfaces |
| 2 | Expanded data, features, splits, rule-based baseline |
| 3 | Negative selection and offline replay evaluation |
| 4 | Live guard integration, clonal selection, initial demo |
| 5 | Freeze design, run comparisons, analyse failures, generate graphs |
| 6 | Complete paper/report, polish demo, rehearse presentation |

Adjust the schedule to the actual deadline. Maintain an experiment diary and draft the introduction/methodology while building.

## 6. Improvements that can strengthen the submission

Prioritize evidence and clear demonstrations over adding more algorithms.

1. **Context-aware features:** Compare tool-sequence-only features with tool sequence plus arguments/task context. This tests a concrete design choice.
2. **Adaptation ablation:** Compare negative selection with and without clonal selection using identical test cases.
3. **Held-out attack family:** Evaluate generalization without using that family's examples during development.
4. **Explainable demo:** Display the user task, proposed action, score, decision, and contributing feature values. Describe these as detector evidence, not a guaranteed causal explanation.
5. **Security–utility tradeoff:** Plot false-positive rate and task completion alongside attack detection as the threshold changes.
6. **Reproducible results:** Provide fixed configurations, saved logs, and a script that regenerates tables and plots.

The minimum strong submission includes the first two improvements and reproducible comparisons. Add the others as time permits. Do not claim novelty or improved performance until the literature review and results support it.

## 7. Suggested repository layout

```text
agent/          # Agent loop and simulated tools
data/           # Task definitions, split manifests, and traces
features/       # Feature extraction and normalization
ais/            # Negative selection, clonal selection, scoring
defense/        # Pre-execution guard and rule baseline
evaluation/     # Experiment runner, metrics, and plots
configs/        # Reproducible experiment settings
demo/           # Optional interface
docs/           # Literature notes, research paper, report
results/        # Tables, graphs, and experiment summaries
```

Suggested stack: Python, an LLM API SDK, NumPy, pandas, scikit-learn for the optional conventional baseline, Matplotlib, and optionally Streamlit for the demo. Start with a plain Python agent loop unless a framework is needed.

## 8. Final deliverables

### Working prototype

- Agent with simulated tools and a working pre-execution defense.
- Normal, attacked, and defended demonstrations.
- Fixed and adapted detector configurations.
- Setup instructions, experiment configuration, saved results, and limitations.

### College research paper

Suggested structure: Abstract → Introduction → Related Work → Proposed Method → Experimental Setup → Results → Discussion and Limitations → Conclusion → References.

Keep the paper centered on the research question, design decisions, and measured results. Include an architecture diagram, algorithm pseudocode, baseline comparison, adaptation ablation, and representative failure cases. Write the abstract after results are finalized.

### Project report

Include biological background, objectives, requirements, system architecture, detailed implementation, testing, results, screenshots, team contributions, user guide, limitations, and future work. Follow the college's required template and citation style.

## 9. Starting references

- [AgentDojo repository](https://github.com/sequrity-ai/agentdojo)
- [AgentDojo paper](https://arxiv.org/abs/2406.13352)
- [InjecAgent paper](https://arxiv.org/abs/2403.02691)
- [InjecAgent repository](https://github.com/uiuc-kang-lab/InjecAgent)

Add primary papers on negative selection and clonal selection during the literature review. Maintain a comparison table of each paper's problem, method, dataset, metrics, limitations, and relevance to your design.

## 10. Definition of completion

The project is complete when the prototype runs reproducibly, all selected configurations have been evaluated on held-out data, the results and limitations are documented, and the paper/report accurately describe the implemented system. Positive results are desirable; a careful explanation of where the approach works and fails is also a valid outcome.
