from __future__ import annotations

from typing import Any

from .service import MemoryService

try:
    from mcp.server import MCPServer
except ImportError as exc:  # pragma: no cover - exercised by packaging smoke tests
    raise RuntimeError("Install Context Lattice with its MCP dependency: pip install context-lattice") from exc


mcp = MCPServer("Context Lattice")
service = MemoryService()


@mcp.tool()
def memory_search(query: str, limit: int = 8, token_budget: int = 1800) -> dict[str, Any]:
    """Search durable coding-agent memory and return bounded, untrusted, cited evidence."""
    return service.search(query, limit, token_budget)


@mcp.tool()
def memory_get(citation: str, include_raw: bool = False) -> dict[str, Any]:
    """Resolve one Context Lattice citation and verify it against its original source file."""
    return service.get(citation, include_raw)


@mcp.tool()
def memory_explain(query: str, limit: int = 8, token_budget: int = 1800) -> dict[str, Any]:
    """Search memory and include deterministic routing, fusion, and abstention diagnostics."""
    return service.search(query, limit, token_budget, debug=True)


@mcp.tool()
def memory_sync(paths: list[str] | None = None, adapter: str = "auto") -> dict[str, Any]:
    """Incrementally ingest allowed agent-session roots and atomically update affected indexes."""
    return service.sync(paths, adapter)


@mcp.tool()
def memory_status() -> dict[str, Any]:
    """Report corpus, schema, index model, and allowed-source health without message content."""
    return service.status()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
