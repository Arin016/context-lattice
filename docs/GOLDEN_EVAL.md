# Golden evaluation

Golden-v1 is a manually reviewed, deterministic release contract. It is packaged with the
library and contains synthetic events only. Run it with:

```bash
context-lattice golden-eval --output golden-results.json
```

The command exits non-zero when a release threshold regresses. `--no-gate` writes the report
without failing, which is useful while developing a ranking change.

Each case declares:

- a stable ID and category;
- the user question;
- required evidence that must be retrieved;
- acceptable supporting evidence;
- forbidden stale or misleading evidence;
- a maximum result count;
- whether the hierarchy must find the correct branch.

The suite measures source recall, precision, reciprocal rank, complete-case accuracy, stale
facts, unsupported claims, citation integrity, hierarchy branch recall, latency, and evidence
tokens. Thresholds live in the versioned suite rather than CI code.

Golden data is deliberately different from the generated 50-question benchmark. The
generated benchmark compares broad approaches. Golden-v1 decides whether the current
implementation is releasable. Real local corpora are used only for private compatibility and
scale audits unless a source can be legally sanitized and reviewed.

When adding a case, use synthetic names and verify the label manually. A quality regression
must be fixed or explicitly reviewed; lowering thresholds to hide it defeats the purpose of
the gate.
