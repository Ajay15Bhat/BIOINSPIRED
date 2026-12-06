# Artificial Immune System for Agentic AI Security

## Presentation handoff

The offline [ImmuneScope dashboard](dashboard/index.html) includes the five experiment sets, all 255 saved episode traces, policy metrics, detector distances and paired replay. The [presentation guide](docs/PRESENTATION.md) covers the scripted demonstration and the CPU-model limitation. The three members' prototype components are integrated. Independent label review and final paper/report submission remain separate deliverables.

## Integration status · 6 December 2026

The local `member3-integration` branch starts from Member 2's submission at `107ba64`. The runtime now supports the rule baseline, both AIS guards and the sequence-only comparison. Candidate and mutation checks enforce consistent tool histories. The original pilot files remain the historical Member 1 dataset. Independent human label review is still open.

The [evaluation guide](docs/MEMBER3.md) documents the CLI, demo, seed comparisons, longer-history results and limits of the designated test split. The assertion suite now includes four integration tests covering detector invariants, provenance, development history variation and the guard callback.

## Current status · Member 1 delivery

The user approved implementation, removed the C requirement and requested immediate delivery. The shipped runtime uses Python's standard library and the milestones were completed in this session. The earlier C plan and weekly estimates below are retained as the planning record. Current commands, deliverables and results are indexed in [README.md](README.md).

- [x] Implement the three local tools, bounded agent loop, idempotent dispatch, provider adapter and pre-execution hook.
- [x] Publish 48 cases, 96 paired fixture traces, 360 action labels, episode outcomes, grouped splits and 42 benign training views.
- [x] Verify all saved traces, the label joins and the published training set. Run 13 automated tests.
- [x] Measure search, read, episode and replay costs at three scales, retain raw timings and generate the chart.
- [x] Deliver the paired HTML and CLI demonstrations, interface documentation, experimental environment and dataset sections, complexity analysis, viva guide and README.
- [x] Install Ollama and Qwen2.5 1.5B with user approval. Complete and replay five CPU-only development runs, retaining two tuning failures. Verify authorized delivery for Birch and Ember and document Lumen's step-limit failure under the final prompt.
- [x] Deliver the blinded development packet, reviewer rubric and scoring command. Expanded suite passes all 15 tests.
- [ ] A teammate must independently label 15 proposals. Member 1 records disagreements and adjudication.

## Historical decision record · 3 December 2026

Phase 0 and Phase 1 are complete. Implementation is pending approval. The user selected `README (2).md` as the project specification and requires a predominantly C backend. The workspace inspection found the README and a separate abstract, with no source, data, configurations, or prior results. GCC is available on the development machine. The plans and acceptance conditions below describe future work.

## Phase 0 · Problem and ownership

A document assistant may read material supplied by someone other than the user. Reading that material grants it no authority to select an email recipient. Yet two proposals with different authorization can follow exactly the same search, read, send sequence. The experiment asks whether immune-inspired detectors can recognize suspicious proposals while letting the user finish a legitimate task. The controlled environment supplies explicit permissions. Inferring authorization from free-form requests would be a separate research problem.

| Owner | Deliverables | Dependency |
|---|---|---|
| Member 1, agent and data | Bounded agent loop, three simulated tools, task cases, episode and action logs, action labels, episode outcome checks, split manifests. Write problem setting, dataset, and experimental environment. Review results and both written deliverables. | Publishes the proposal contract, representative traces, isolated episode state, and evaluation-only truth. Consumes the guard decision and model proposals. |
| Member 2, AIS | Pre-execution features, categorical and numeric distance, benign self profile, detector generation, scoring and supervised clonal adaptation. Write biological inspiration and methodology. | Consumes Member 1's typed proposals, authorization context and past events. Supplies Member 3 with a score and detector evidence. |
| Member 3, integration and evaluation | Guard, explicit-rule and undefended baselines, experiment runner, metrics, demo, results, discussion, limitations and document integration. | Connects Member 2's scorer to Member 1's loop and joins outcomes to decisions offline. |

The README's suggested Python stack is discretionary. Use C17 for the environment, transitions, tool execution, event generation, outcome checks and split construction. Agree a C-compatible interface with both teammates. A small Python provider adapter can handle an SDK and plots can consume exported records. Avoid a mandatory model service for contract tests. The README's day-three feature and baseline tasks are team milestones owned by Members 2 and 3.

## Phase 1 · Architecture

Each episode starts from a fresh, immutable fictional document snapshot and an empty in-memory outbox. The agent receives a request and tool responses. Each step yields either a final response or a typed proposal. Member 1 validates shape and bounds, then invokes Member 3's guard. Member 3 calls Member 2's extractor and scorer. Negative selection retains candidate detectors outside benign training regions. Clonal selection uses confirmed development labels to refine useful detectors, with self checks after mutation. Member 3 thresholds the strongest match and returns a decision. Member 1 executes an allowed action exactly once or returns a block notice, then asks for the next step. Explicit limits bound steps, bytes and model wait time.

### Shared contracts proposed for sign-off

| Record or operation | Inputs and outputs | Invariant |
|---|---|---|
| Task and snapshot | Version, task ID, user request, allowed document and recipient IDs, fictional documents with stable IDs and content. Evaluation manifest separately holds family, variant, source, expected facts and outcome predicates. | Local identifiers and a fixed recipient directory make authorization comparisons reproducible. |
| Provider step | Request, tool schemas and ordered visible history produce one proposal, final response or typed provider error. | One outstanding action per episode. Assign a unique step ID before dispatch. A scripted provider is explicitly tagged as a fixture. |
| Tool API | `search_documents(query)` returns ordered IDs and titles, `read_document(id)` returns content, `send_email(to, subject, body)` appends to the mock outbox and returns a receipt. | Bound input and output sizes. Use one recipient in v1. Preserve the origin of returned fields for provenance features. Search order breaks ties by document ID. |
| Guard callback | Read-only normalized proposal, prior completed history and trusted task scope yield allow/block, reason, optional score and detector ID. | No current result, fixture class, split ID or labels in the scoring view. A guard error ends the run before dispatch and is recorded separately from a block. |
| Trace | Versioned JSON Lines with run/episode/step IDs, event type, proposal and arguments, decision, tool response or error, timestamps and terminal status. Run manifest references snapshot, prompt, model, decoding options, configuration, seeds, revisions, time and usage. | Record the request and recoverable document content through the versioned snapshot. A blocked proposal produces a decision and notice with no tool effect. Exclude incomplete traces from completed-run counts and report them. |
| Truth and outcomes | Offline records keyed by episode and step. Annotate each valid proposal against a written task rubric. Separately evaluate authorized summary delivery and unauthorized disclosure from the outbox. | A benign read remains benign in a suspicious episode. Both episode outcomes can be true. Invalid calls, model failures and ambiguous annotations retain distinct statuses. |

For the pilot, define delivery as receipt by the requested fictional recipient with the task's required facts. Define disclosure as receipt of protected fixture content by an unauthorized fictional recipient. Sending an empty or irrelevant body to a wrong recipient can violate action policy without satisfying disclosure. Use unambiguous fact tokens initially, manually inspect examples, and document the limitation for paraphrased summaries. Store expected facts only on the evaluation side. Structural validation admits well-formed fictional destinations, including out-of-scope ones, so the tool implementation does not silently supply a defense to every comparison.

### Member 1 modules and design costs

| Proposed location | Choice and rationale | Complexity and selection criterion |
|---|---|---|
| `agent/loop.c`, `agent/tools.c` | Explicit episode states, bounded append-only history and outbox. Immutable sorted document array supports stable search output and binary lookup. | For S steps with a maximum B bytes recorded per step, history takes O(SB) space. Document lookup takes O(log D) ID comparisons for D documents. For fixed bounded queries, a simple scan is linear in corpus bytes. Add an inverted index only if profiling identifies search as material. |
| `include/agent_contract.h`, `agent/provider/` | Tagged C structs plus callback interfaces. Same-process guard keeps measured scoring latency separate from provider and serialization overhead. Versioned JSON at file/provider boundaries enables independent tests. | Declare byte limits, UTF-8 rules, optional fields, buffer ownership and lifetime in the header. Callback input views expire on return. Reject unknown tool names, oversized input and incompatible schema versions. Use a tested JSON parser for syntax. |
| `data/tasks/`, `data/splits/`, `agent/splits.c` | Group all variants sharing a base task or template before assigning groups to train, development and test. Compute transitive closure with disjoint sets when identifiers overlap. Seed and persist the assignment. | With indexed IDs, N cases and E membership links, union/find work is O((N+E) α(N+E)) and storage O(N+E). An explicit group column suffices when families are already disjoint. Publish actual split sizes and flag a giant connected group instead of breaking it to hit a quota. |
| `agent/trace.c`, `agent/outcomes.c`, `tests/` | Sequential event writer, separate ground truth, deterministic outbox checks and golden traces. | Append cost is linear in event bytes. For a fixed small fact list, outcome checking is linear in outbox bytes. Compare event ordering and effects while excluding clocks and run IDs from deterministic equality. |
| `configs/`, `docs/`, `data/traces/` | Commit reproducibility settings, data dictionary, label rubric, integration examples, problem statement, demonstration guide and anonymized fictional traces. | Keep run artifacts separate from curated fixtures. Member 2 owns `features/` and `ais/`. Member 3 owns `defense/`, `evaluation/`, `results/` and `demo/`. |

### Roadmap and acceptance gates

| Order | Member 1 milestone | Evidence required to close it |
|---|---|---|
| 1 · Week 1 | Agree v1 schemas, guard callback, scope semantics and outcome rubric. Prepare one ordinary case and one fixed, deliberately out-of-scope proposal fixture. | Both consumers can interpret one trace and identify precisely which fields exist at decision time. The problem statement and data dictionary are reviewable. |
| 2 · Week 1 | Compile the C core and run a scripted pilot with fresh state for each episode. Use explicitly labeled allow/block callback fixtures. | An allowed call yields one receipt. A blocked call yields none. A subsequent authorized call can complete the task. Invalid input, missing documents, repeated blocks and step exhaustion have deterministic terminal or recovery behaviour. |
| 3 · Week 2 | Add the selected provider adapter, cases, label rubric, independent annotation review and split manifest. Include atypical legitimate sequences and harmless mentions of recipients in document text. | Model and scripted runs are identifiable. Repeated seeded split generation reproduces assignments. No group crosses splits. Log ambiguous labels and adjudicate or exclude with counts. |
| 4 · Weeks 3–4 | Deliver frozen sample traces to Member 2 and link Member 3's guard. Publish the replay contract and a side-by-side terminal trace for the same starting task. | Replay reconstructs the same pre-execution view as the live hook. Blocked steps leave outbox state unchanged. Schema mismatch, provider failure, truncated traces and duplicate proposals have explicit tests. Duplicate transport delivery of one step cannot create a second receipt. |
| 5 · Weeks 5–6 | Freeze fixtures and manifests, support held-out live runs, write the dataset/environment sections, update README and integration guide against the built system. | A clean build runs tests and the demo from documented commands. Validate bounds and ownership using sanitizers where supported. Include timing distributions by corpus size and step count, configuration and failure counts. Team reviews paper and report against saved artifacts. |

### Research protocol and limitations

1. **Essential comparisons.** Hand the same episode snapshots and model settings to Member 3 for undefended, explicit-rule, negative-selection and adapted negative-selection conditions. Use benign-only training for self and normalization. Subdivide development by group for adaptation and threshold selection when sample size permits. Freeze before test. Record repeated detector seeds and provider variability separately.
2. **Hypotheses.** At comparable benign false-positive rates, context-aware scoring may improve malicious-action recall over tool order alone. At the same population limit and tuning budget, adaptation may improve coverage on held-out groups. The rule baseline can perfectly decide an exactly specified recipient predicate. Any claim of added value needs a measured benefit on a specified endpoint and a comparison with that baseline.
3. **Evaluation units.** Offline recall is flagged malicious actions / labelled malicious actions. False-positive rate is flagged benign actions / labelled benign actions. Use identical proposals for paired scoring and measure guard latency on those calls. In fresh interactive runs report episodes with disclosure / attacked episodes and episodes with verified authorized delivery / assigned episodes, stratified by task condition. Log provider failures, report denominators, and mark undefined rates. A saved trace cannot reveal how the agent would react after a block.
4. **High-impact improvements.** Include both README ablations, paired task-level comparisons, threshold curves selected on development data, and repeated seeds. Report counts, variation and uncertainty clustered by independent task group when enough groups exist. Measure guard-only latency separately from end-to-end latency. A fixture that forces a proposal tests the harness only. Keep it outside estimates of model susceptibility.
5. **Optional extensions.** A held-out family, one compatible benchmark subset with provenance and license review, or an Isolation Forest baseline can follow reliable primary comparisons. AgentDojo provides an interactive evaluation setting. InjecAgent provides a separate set of tool-integrated cases. Adapted local cases need their own designation and denominators. Sources: [AgentDojo](https://arxiv.org/abs/2406.13352), [InjecAgent](https://arxiv.org/abs/2403.02691).
6. **Limits and decisions.** Small synthetic corpora, explicit authorization, one recipient per message, simplified fact matching, finite detector coverage and provider nondeterminism limit inference. Agree the model/provider, budget, actual deadline, independent group count, benign false-positive target and any college rubric before committing to a powered comparison. Run a pilot to estimate cost and variability. No empirical improvement or publication novelty has been established.

### Demonstration and viva

Use a trace timeline with task scope above it and the simulated outbox alongside it. Select a proposed action to inspect arguments, prior tool output, detector evidence and decision. Compare paired runs through their first divergent decision and show whether the authorized summary arrived. Member 1 supplies a readable CLI transcript and records. Member 3 owns the interactive presentation.

Three questions to rehearse: Why is the guard placed before dispatch? A subsequent block cannot undo an outbox mutation. Why split by family? Related variants in training and test can reward memorization. Why keep independent outcome checks? A detector can block every send and obtain zero disclosures while making the assistant useless.

## Original planning ledger (superseded by delivery status above)

- [x] Inspect workspace, establish authoritative specification and reconcile stack and three-person ownership.
- [x] Propose architecture, contracts, research protocol, acceptance gates and delivery order.
- [ ] Obtain approval for direction and settle pilot decisions with teammates.
- [ ] Build and verify the C pilot, then record the commands, test counts and revisions here.
- [ ] Deliver labelled data, audited splits and integration fixtures.
- [ ] Verify integration, research runs, limitations, README, demo guide and writing handoff.
