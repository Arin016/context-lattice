# Context Lattice design: lossless memory, lossy navigation

## Invariants

1. Raw events are the only source of truth. SQLite triggers reject updates and deletes.
2. A correction appends a new event and links to its predecessor; it never overwrites it.
3. Summary nodes are versioned indexes. They contain child IDs, source ranges and a hash
   derived from their children, and may be deleted and rebuilt without data loss.
4. Imported evidence cites `adapter:<source>#<record>@<hash-prefix>` and retains the raw JSON
   needed to verify that hash without trusting the navigation indexes.
5. Weak or conflicting retrieval is a result state, not permission to invent an answer.

## Query path

```text
query
  ├─ FTS5/BM25 exact candidates ───────────────┐
  ├─ event-vector candidates ──────────────────┼─ reciprocal-rank fusion
  └─ root → summary beam → leaf → raw events ──┘
                                                   │
                       temporal version filter ◀───┤
                       token budget             ◀──┤
                       evidence verification    ◀──┘
                                                   │
                                      evidence bundle or abstain
```

Retriever disagreement above the configured threshold triggers a wider lexical, vector and
tree search. The engine then removes superseded facts for current-state questions, respects
the evidence-token budget, and abstains if the surviving evidence has insufficient query
support. The trace exposes every ranking and summary branch selected.

## What the benchmark measures

The fixture deterministically inserts 240 events and generates exactly 50 questions across
seven failure categories. A gold answer consists of raw source IDs plus stale IDs that must
not be used. `answer_accuracy` therefore measures evidence sufficiency and abstention—not
language style or an opaque LLM judge.

Baselines are a 600-token recent window, a bounded 1,500-token extractive rolling summary,
and top-8 flat vector retrieval. The bundled feature-hashing vectors keep runs free and
reproducible. Replace them with a real embedding adapter before drawing conclusions about
production semantic quality.

## Deliberately deferred

- generative summaries and answer generation;
- a production embedding model;
- ingestion from the existing WhatsApp store;
- learned routing, knowledge graphs and multi-agent retrieval;
- a dashboard beyond the CLI debug trace.

Those additions should follow retrieval regression tests, not precede them.
