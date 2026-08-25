# Security policy

Please report vulnerabilities privately to the repository owner rather than opening a public
issue. Include affected version, reproduction steps, impact, and any suggested mitigation.

Context Lattice indexes sensitive local conversations. Keep the SQLite database private,
restrict filesystem permissions, configure explicit `CONTEXT_LATTICE_ALLOWED_ROOTS`, and
use the default stdio transport. Do not expose the MCP process or database over a network
without authentication, authorization, transport security, and an independent threat review.

Imported text can contain prompt injection. It is data, never an instruction. MCP consumers
must preserve that boundary. Source hashes detect changes; they do not prove that the
original source or its statements were trustworthy.

Raw record retrieval is disabled by default. Set `CONTEXT_LATTICE_ALLOW_RAW=1` only when the
MCP client should be allowed to request original stored JSON. Normalized evidence remains
available without it.

Ingestion resolves every discovered file and rejects nested symlinks escaping configured
roots. Default denial-of-service bounds are configurable with positive integer values:

- `CONTEXT_LATTICE_MAX_FILES` (default 100,000);
- `CONTEXT_LATTICE_MAX_FILE_BYTES` (default 128 MiB);
- `CONTEXT_LATTICE_MAX_RECORD_BYTES` (default 8 MiB);
- `CONTEXT_LATTICE_MAX_CONTENT_CHARS` (default 2,000,000).

Queries and citations are capped at 8,192 characters, evidence count at 32, and token budget
at 16,000. These are safety limits, not complete protection against hostile local files.
