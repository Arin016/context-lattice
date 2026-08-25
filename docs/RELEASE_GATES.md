# Release gates

Context Lattice releases are evaluated across five independent areas. Passing one area does
not compensate for failing another.

## Correctness

- immutable event triggers and correction-chain tests;
- deterministic rebuild and partial-rebuild isolation tests;
- source hash and citation integrity checks;
- future-schema rejection and schema migration tests;
- golden complete-case accuracy and stale-fact gates.

## Retrieval quality

- required, acceptable, and forbidden evidence labels;
- recall, precision, reciprocal rank, unsupported-answer, and hierarchy-branch metrics;
- exact-identifier filtering and conflicting-identifier suppression;
- evidence deduplication, explanation-context expansion, and abstention;
- generated 50-question comparison retained as a separate broad regression benchmark.

## Reliability

- WAL, busy timeout, transactional index rebuilds, and explicit index coverage;
- process-local sync guard plus cross-process database maintenance lock;
- stale-index and embedding-model recovery;
- `doctor` integrity, foreign-key, permission, FTS5, and dependency checks;
- bounded private-corpus scale audit with temporary database cleanup.

## Security

- resolved source-root allowlists and nested-symlink escape rejection;
- owner-only database and lock files on POSIX systems;
- raw-record MCP access disabled by default;
- bounded file count, file size, record size, content size, queries, citations, evidence, and tokens;
- retrieved content explicitly labeled untrusted; malformed-record errors do not include content.

## Installation and compatibility

- Python 3.11–3.13 package metadata;
- official MCP SDK 2.x dependency and protocol-level client test;
- `init` produces matching CLI/MCP database configuration;
- wheel and source distribution builds include the golden suite;
- clean-wheel golden smoke test;
- CI matrix covers Linux, macOS, and Windows, plus adapter fixtures for Codex, Cursor,
  Claude, Kiro, canonical, and generic inputs.

## Known non-gates for v0.3

The current release does not claim multi-tenant network safety, encrypted storage, learned
semantic embeddings, automatic contradiction extraction, or logarithmic append-only tree
updates. Golden-v1 is intentionally small and must grow with independently reviewed,
synthetic or legally sanitized cases before broad quality claims are made.
