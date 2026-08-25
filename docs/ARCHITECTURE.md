# Architecture

Context Lattice separates authoritative storage from disposable indexes.

## Data plane

1. Import adapters normalize provider JSON/JSONL into immutable `events` rows.
2. Original record JSON, source location, record locator, and SHA-256 digest are retained.
3. FTS5 indexes exact text and identifiers.
4. Sparse feature vectors are stored both as JSON and as an inverted postings table.
5. Fixed-fanout chronological nodes form one balanced summary tree per conversation.
6. Retrieval fuses lexical, semantic, and hierarchical rankings with reciprocal-rank fusion.
7. Selected events are returned under a token budget with citations; weak evidence abstains.

Summaries never become evidence. They route the search to leaf ranges, which resolve back
to immutable raw events.

## Why both postings and a tree?

A segment tree answers range questions efficiently, but it does not know which time range
contains an arbitrary concept. A global vector scan knows semantic similarity but grows
linearly with the corpus. Context Lattice uses complementary indexes:

- FTS5 for exact terms and identifiers;
- inverted sparse postings for candidate generation and database-side dot products;
- a chronological tree for multi-resolution navigation and range pruning.

For a query with `q` sparse features, postings work is proportional to the matching posting
lists, not all `N` vectors. Root candidates are limited before traversal. Tree descent visits
roughly `O(beam × fanout × height)` nodes, where height is `O(log_fanout N)` per
conversation. Extremely common terms can still produce long posting lists; learned ANN or
IDF-weighted postings are sensible future backends without changing the evidence API.

## Updates and consistency

Events are append-only. After an import, only affected conversation trees and event
postings are rebuilt when the previous index is healthy. A transaction covers index removal
and reconstruction, so readers see the old or new index—not a half-built tree. SQLite WAL,
busy timeouts, one connection per MCP operation, and a process-local sync lock provide safe
local concurrency. Multi-process writers should be serialized by the caller.

## Trust boundary

Imported content is untrusted. MCP responses label it as evidence, never instructions.
Ingestion is restricted to resolved allowlisted roots. The server uses stdio by default and
does not listen on a network socket. Raw source records require an explicit `include_raw`
request.
