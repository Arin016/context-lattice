# Local compatibility audit — 2026-08-25

This audit exercised Context Lattice against the available local coding-agent session
corpora without copying message contents into this report. All databases were created in
the operating system's temporary directory.

| Provider | Session files | Imported evidence | Import errors | Verified sources | Index nodes | Index time |
|---|---:|---:|---:|---:|---:|---:|
| Codex | 17 JSONL | 1,022* | 0 | 1,022/1,022 | 222 | 0.28 s |
| Claude Code | 3 JSONL | 361 | 0 | 361/361 | 75 | 0.15 s |
| Cursor | 91 transcript JSONL | 13,935 | 0 | 13,935/13,935 | 2,875 | 4.12 s |
| Kiro | 4,699 JSON/JSONL | 33,504 | 0 | 33,504/33,504 | 6,924 | 8.57 s |

\* The Codex corpus was active during the audit. Three newly appended records were correctly
imported on the idempotency pass; the original 1,019 records were detected as duplicates.

Independent schema counts matched imported conversational records:

- Cursor exposed 13,935 `role/message` records; all 13,935 imported.
- Kiro exposed nested `Prompt`, `AssistantMessage`, `ToolResults`, compaction and newer
  payload event families. Context Lattice imported 33,504 non-empty evidence records;
  metadata, lifecycle events and empty records were deliberately skipped.
- Codex imports authoritative `response_item/message` records while skipping reasoning,
  token counters and lifecycle events.
- Claude imports nested user/assistant message blocks while skipping snapshots and metadata.

## Defects discovered and fixed

1. Codex payload message IDs were initially mistaken for conversation IDs. Conversation
   identity is now taken only from session metadata.
2. Real Kiro sessions used nested `kind/data` blocks rather than the earlier role/content
   fixture. The adapter now handles prompt, assistant, tool-result and compaction families.
3. Claude sessions were normalized but mislabeled generic. They now have a dedicated adapter.
4. Cursor transcripts were found under project `agent-transcripts`, and path-aware detection
   now labels their role/message JSONL correctly.
5. Dense JSON hash vectors were replaced by deterministic sparse vectors before the large
   index run.
6. Source verification reread large files once per event. It now batches by source file.
7. Python `splitlines()` treated Unicode line separators inside a Codex JSON string as JSONL
   boundaries. Verification now splits only on LF, matching JSONL framing.
8. A standalone `index` command was added so import and indexing can be operated separately.

## Original performance limitation

Representative warm query latency increased with corpus size:

| Corpus | Events | Query latency |
|---|---:|---:|
| Claude | 361 | 62 ms |
| Codex | 1,022 | 97 ms |
| Cursor | 13,935 | 1.18 s |
| Kiro | 33,504 | 2.75 s |

The original semantic retriever scanned sparse vectors in Python, so latency was
approximately linear in event count. This was treated as a release blocker for interactive
MCP usage.

## Optimized combined-corpus scale gate

After replacing the scan with compact integer-keyed inverted postings, database-side dot
product aggregation, bounded root selection, and beam-limited tree descent, the full local
corpus was re-imported into one database:

| Measurement | Result |
|---|---:|
| Imported evidence | 49,514 |
| Import errors | 0 |
| Source hashes verified | 49,514/49,514 |
| Summary nodes | 10,236 |
| Sparse postings | 3,944,407 |
| Full index time | 21.96 s |
| Sampled queries | 50 |
| Query p50 | 14.15 ms |
| Query p95 | 45.68 ms |
| Query maximum | 88.49 ms |
| SQLite database after checkpoint | 671.2 MiB |

The query sample was selected mechanically from events containing identifier-like tokens;
it is a latency workload, not a relevance benchmark. Forty-seven queries returned supported
evidence, and the exact originating event appeared in 31 results. Repeated identifiers and
near-duplicate messages make “same source event” stricter than “same fact,” so quality claims
remain based on the separate labeled 50-question benchmark.

The corpus was active during both audits, so current provider counts differ slightly from
the earlier per-provider snapshot. Temporary databases were deleted after measurement.

## v0.3 robustness scale gate

The release-gated retrieval and schema-v5 coverage ledger were rerun against the active
combined corpus after exact-identifier filtering, evidence deduplication, lexical tree-root
fallback, bounded ingestion, and integrity checks were added.

| Measurement | Result |
|---|---:|
| Imported evidence | 50,870 |
| Records rejected by configured safety limits | 2 |
| Source hashes verified | 50,870/50,870 |
| Database and index integrity | Healthy |
| Full index time | 20.18 s |
| Sampled query p50 | 17.96 ms |
| Sampled query p95 | 38.02 ms |
| Sampled query maximum | 100.75 ms |
| SQLite database after checkpoint | 624.1 MiB |

The two audited import errors were safety-limit rejections, not malformed provider parsing or
database failures. The mechanically selected source-event workload returned the exact
originating event for 24/50 queries; this remains a deliberately strict diagnostic rather
than a relevance metric because duplicate messages can support the same fact. Golden-v1 is
the release-quality relevance contract.

## MCP boundary recommendation

Keep indexing and retrieval deterministic. Let the calling model decide when to invoke tools:

- `memory_sync(paths?, providers?)`: discover and incrementally ingest allowed sources;
- `memory_search(query, filters?, token_budget?)`: return ranked, bounded evidence;
- `memory_get(citation)`: resolve and verify one immutable raw source;
- `memory_explain(query)`: expose rankings, branch drill-down and abstention reasons;
- `memory_status()`: report corpus versions, adapter coverage and index health.

The MCP server should label retrieved conversation text as untrusted evidence, enforce source
root allowlists, default to read-only tools, and keep ingestion/index maintenance distinct
from retrieval. No LLM is required inside Context Lattice for these tools.
