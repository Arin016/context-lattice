# Changelog

## 0.3.0 - 2026-08-25

- Add a versioned golden evaluation suite with enforced correctness and retrieval-quality gates.
- Add exact-identifier filtering, evidence deduplication, explanation context, and lexical tree-root fallback.
- Add bounded ingestion, nested-symlink protection, raw-record access controls, and query limits.
- Add future-schema rejection, database integrity reporting, cross-process maintenance locking, and `doctor`.
- Add `init` for consistent database setup and MCP client configuration.
- Add schema-v5 index coverage so zero-feature events cannot be confused with missing indexing.
- Expand CI across Linux, macOS, Windows, and Python 3.11–3.13.

## 0.2.0 - 2026-08-25

- Add indexed sparse postings and database-side similarity aggregation.
- Add bounded segment-tree root selection and beam traversal.
- Add atomic incremental per-conversation rebuilds and stale-index recovery.
- Add local stdio MCP tools, source-root allowlisting, and untrusted-evidence labeling.
- Add real-provider compatibility audit, 50-question benchmark, packaging, CI, and security docs.

## 0.1.0

- Initial immutable event store, provider adapters, FTS5, summary tree, and benchmark.
