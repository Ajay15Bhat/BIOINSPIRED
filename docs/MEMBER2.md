# AIS detector handoff

Member 2 supplies feature extraction, mixed distance, negative selection and supervised clonal selection. Member 3 calls these components from the pre-execution hook in `defense/guards.py`.

The seven features are current tool, previous tool, recipient permission, document permission, an argument appearing in retrieved document fields, prior call count and consecutive repetitions of the current tool. The argument check is case-insensitive substring matching and records an association. Block notices and receipts have no document provenance. Inapplicable authorization bits default to one.

The mixed distance weights the two permission bits twice as heavily as tool identity. Numerical differences saturate at 12. This is a fixed scale aligned with the default episode limit. Negative selection draws up to 10,000 candidates, rejects duplicate centers and any center within radius 0.20 of a benign training example, and retains up to 100 centers. Generated counts span 0–12. Empty history implies zero repetitions and zero document provenance. A nonzero repetition count requires the preceding tool to match. A pure send history cannot supply document provenance. Longer actual histories are accepted by the scorer.

Clonal selection ranks detectors by development recall minus 1.5 times the benign false-positive rate. It mutates centers of positive-fitness elites and rechecks self-tolerance. Radius stays fixed for this comparison. Score is the strongest positive match, with zero for no match. The guard blocks strictly above the configured cutoff. Detector identifiers refer to indices in the saved population.

For N self vectors, C candidate attempts, D detectors and F features, generation costs up to O(CNF), scoring O(DF), and stored vectors O((N+D)F). Adaptation repeatedly evaluates parents and clones against labelled development actions. Repeated fitness evaluations dominate its cost on larger corpora.

The original submitted development reports are in `results/negative_selection_baseline.txt` and `results/results/clonal_selection_validation.txt`. Integrated results use the corrected detector constraints and a varied adaptation schedule. See [the evaluation guide](MEMBER3.md).
