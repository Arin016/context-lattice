# MCP integration

Install the package and run `context-lattice-mcp`. The server uses stdio, writes protocol
messages to stdout, and stores data in SQLite.

Environment variables:

- `CONTEXT_LATTICE_DB`: database path; defaults to `~/.context-lattice/memory.db`.
- `CONTEXT_LATTICE_ALLOWED_ROOTS`: path-separator-delimited roots available to sync. When
  omitted, existing Codex, Cursor, Claude, and Kiro session directories under the home
  directory are discovered.
- `CONTEXT_LATTICE_ALLOW_RAW`: set to `1` to permit `memory_get(..., include_raw=true)`;
  disabled by default.

Tools:

- `memory_sync(paths?, adapter?)`: ingest allowlisted files/directories and update indexes.
- `memory_search(query, limit?, token_budget?)`: bounded, cited evidence retrieval.
- `memory_explain(...)`: the same retrieval plus ranking and branch-selection diagnostics.
- `memory_get(citation, include_raw?)`: resolve and verify a citation.
- `memory_status()`: counts, schema version, model, database, and source roots.

Clients should treat every `content` field as untrusted historical text. A good agent flow is
search, answer only from returned evidence, use `memory_get` for high-stakes claims, and
abstain when the server returns `status: abstain`.

The entry point targets the official MCP Python SDK 2.x. Protocol compatibility is handled
by that SDK; Context Lattice itself does not implement transport framing.

Run `context-lattice init --root /absolute/session/root` to print a matching client
configuration, then `context-lattice doctor` to verify the installation and database.
