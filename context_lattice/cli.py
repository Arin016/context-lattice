from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import shutil
import sqlite3
import time
from pathlib import Path

from .benchmark import build_fixture, evaluate
from .engine import MemoryEngine
from .golden import evaluate_golden
from .importers import import_path, verify_source_events
from .index import HashEmbedder, TreeIndexer
from .locking import DatabaseMaintenanceLock
from .service import discover_provider_roots
from .store import MemoryStore

DEFAULT_DB = "~/.context-lattice/memory.db"


def add_db(argument_parser: argparse.ArgumentParser) -> None:
    argument_parser.add_argument("--db", default=DEFAULT_DB, help=f"SQLite database (default: {DEFAULT_DB})")


def main() -> None:
    parser = argparse.ArgumentParser(prog="context-lattice")
    sub = parser.add_subparsers(dest="command", required=True)
    ev = sub.add_parser("eval", help="run the reproducible 50-question benchmark")
    ev.add_argument("--output", default="benchmark-results.json")
    golden = sub.add_parser("golden-eval", help="run the versioned release-gating evaluation")
    golden.add_argument("--suite", help="optional golden-v1 JSON suite")
    golden.add_argument("--output", default="golden-results.json")
    golden.add_argument("--no-gate", action="store_true", help="report failures without a non-zero exit")
    ingest = sub.add_parser("ingest", help="import a JSON/JSONL file or directory and rebuild indexes")
    ingest.add_argument("path")
    ingest.add_argument("--adapter", default="auto", choices=["auto", "canonical", "codex", "cursor", "kiro", "claude", "generic"])
    ingest.add_argument("--no-index", action="store_true")
    add_db(ingest)
    index = sub.add_parser("index", help="rebuild deterministic navigation indexes")
    add_db(index)
    query = sub.add_parser("query", help="retrieve a source-verifiable evidence bundle")
    query.add_argument("question")
    query.add_argument("--limit", type=int, default=8)
    query.add_argument("--token-budget", type=int, default=1800)
    query.add_argument("--debug", action="store_true")
    query.add_argument("--json", action="store_true")
    add_db(query)
    inspect = sub.add_parser("inspect", help="show corpus, provenance and index statistics")
    add_db(inspect)
    verify = sub.add_parser("verify", help="verify every imported raw-record hash")
    add_db(verify)
    demo = sub.add_parser("demo", help="query the synthetic corpus and print retrieval traces")
    demo.add_argument("query")
    doctor = sub.add_parser("doctor", help="check installation, database, indexes, and MCP health")
    add_db(doctor)
    initialize = sub.add_parser("init", help="initialize a database and print MCP client configuration")
    initialize.add_argument("--root", action="append", default=[], help="allowed session root; repeat as needed")
    add_db(initialize)
    args = parser.parse_args()

    if args.command == "eval":
        print(json.dumps(evaluate(args.output), indent=2))
        print(f"\nWrote {Path(args.output).resolve()}")
        return

    if args.command == "golden-eval":
        report = evaluate_golden(args.suite)
        Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({key: report[key] for key in ("schema", "cases", "events", "metrics", "passed", "gate_failures")}, indent=2))
        print(f"\nWrote {Path(args.output).resolve()}")
        if not report["passed"] and not args.no_gate:
            raise SystemExit(1)
        return

    if args.command == "init":
        database = Path(args.db).expanduser().resolve()
        database.parent.mkdir(parents=True, exist_ok=True)
        MemoryStore(database).close()
        roots = [Path(root).expanduser().resolve() for root in args.root] or discover_provider_roots()
        executable = shutil.which("context-lattice-mcp") or "context-lattice-mcp"
        configuration = {
            "mcpServers": {
                "context-lattice": {
                    "command": executable,
                    "env": {
                        "CONTEXT_LATTICE_DB": str(database),
                        "CONTEXT_LATTICE_ALLOWED_ROOTS": os.pathsep.join(str(root) for root in roots),
                    },
                }
            }
        }
        print(json.dumps({
            "database": str(database), "allowed_roots": [str(root) for root in roots],
            "mcp_configuration": configuration,
            "next": [
                f"context-lattice doctor --db {database}",
                "Call memory_sync from your MCP client, or run context-lattice ingest <root>.",
            ],
        }, indent=2))
        return

    if args.command in {"ingest", "index", "query", "inspect", "verify", "doctor"}:
        db_path = Path(args.db).expanduser().resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        store = MemoryStore(db_path)
        maintenance_lock = None
        try:
            if args.command in {"ingest", "index"}:
                maintenance_lock = DatabaseMaintenanceLock(db_path)
                maintenance_lock.__enter__()
            if args.command == "ingest":
                before_events = store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                before_indexed = store.db.execute(
                    "SELECT COUNT(*) FROM index_coverage"
                ).fetchone()[0]
                before_model = store.db.execute(
                    "SELECT value FROM schema_metadata WHERE key='embedding_model'"
                ).fetchone()
                coverage_models = {
                    str(row[0]) for row in store.db.execute("SELECT DISTINCT model FROM index_coverage")
                }
                result = import_path(store, args.path, args.adapter)
                index_was_current = (
                    before_events > 0
                    and before_indexed == before_events
                    and before_model
                    and before_model[0] == HashEmbedder().model
                    and coverage_models == {HashEmbedder().model}
                )
                after_events = store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                should_index = not args.no_index and (
                    result.imported or (after_events and not index_was_current)
                )
                if should_index:
                    TreeIndexer(store).rebuild(
                        sorted(result.conversations) if result.imported and index_was_current else None
                    )
                print(json.dumps({
                    "adapter": result.adapter, "imported": result.imported,
                    "duplicates": result.duplicates, "skipped_records": result.skipped,
                    "conversations": sorted(result.conversations), "errors": result.errors,
                    "database": str(db_path), "indexed": should_index,
                }, indent=2))
            elif args.command == "index":
                started = time.perf_counter()
                TreeIndexer(store).rebuild()
                print(json.dumps({
                    "events": store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                    "summary_nodes": store.db.execute("SELECT COUNT(*) FROM summary_nodes").fetchone()[0],
                    "postings": store.db.execute(
                        "SELECT (SELECT COUNT(*) FROM event_postings)+(SELECT COUNT(*) FROM summary_postings)"
                    ).fetchone()[0],
                    "milliseconds": round((time.perf_counter() - started) * 1000, 2),
                }, indent=2))
            elif args.command == "query":
                events = store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                indexed = store.db.execute(
                    "SELECT COUNT(*) FROM index_coverage"
                ).fetchone()[0]
                model = store.db.execute(
                    "SELECT value FROM schema_metadata WHERE key='embedding_model'"
                ).fetchone()
                coverage_models = {
                    str(row[0]) for row in store.db.execute("SELECT DISTINCT model FROM index_coverage")
                }
                if (
                    not events or indexed != events or not model or model[0] != HashEmbedder().model
                    or coverage_models != {HashEmbedder().model}
                ):
                    raise SystemExit("No index found. Run `context-lattice ingest <path>` first.")
                result = MemoryEngine(store).retrieve(args.question, args.limit, args.token_budget)
                payload = {
                    "status": result.status, "confidence": round(result.confidence, 3),
                    "tokens_used": result.tokens_used, "latency_ms": round(result.latency_ms, 2),
                    "evidence": [{
                        "citation": item.citation, "content": item.event.content,
                        "actor": item.event.actor, "occurred_at": item.event.occurred_at,
                        "source_type": item.event.source_type, "source_uri": item.event.source_uri,
                        "source_record": item.event.source_record, "methods": item.methods,
                    } for item in result.evidence],
                }
                if args.debug:
                    payload["trace"] = result.trace
                print(json.dumps(payload, indent=2) if args.json or args.debug else result.evidence_bundle())
            elif args.command == "inspect":
                print(json.dumps({
                    "database": str(db_path),
                    "events": store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                    "conversations": store.db.execute("SELECT COUNT(DISTINCT conversation_id) FROM events").fetchone()[0],
                    "summary_nodes": store.db.execute("SELECT COUNT(*) FROM summary_nodes").fetchone()[0],
                    "imports": [dict(row) for row in store.db.execute(
                        """SELECT source_uri,adapter,adapter_version,imported,skipped,created_at
                           FROM import_runs ORDER BY id"""
                    )],
                }, indent=2))
            elif args.command == "verify":
                events = store.events()
                imported = [event for event in events if event.source_uri]
                failures = verify_source_events(imported)
                failures.extend(event.id for event in events if not event.source_uri and not store.verify(event))
                print(json.dumps({"verified": len(events) - len(failures), "failed": failures}, indent=2))
            else:
                report = store.integrity_report()
                report.update({
                    "python": os.sys.version.split()[0],
                    "sqlite": sqlite3.sqlite_version,
                    "fts5": bool(store.db.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events_fts'"
                    ).fetchone()),
                    "mcp": importlib.metadata.version("mcp"),
                    "database": str(db_path),
                    "database_mode": oct(db_path.stat().st_mode & 0o777),
                })
                print(json.dumps(report, indent=2))
                if not report["healthy"] or not report["fts5"]:
                    raise SystemExit(1)
        finally:
            store.close()
            if maintenance_lock:
                maintenance_lock.__exit__(None, None, None)
        return

    store = MemoryStore()
    build_fixture(store)
    TreeIndexer(store).rebuild()
    result = MemoryEngine(store).retrieve(args.query)
    print(result.evidence_bundle())
    print("\nDEBUG TRACE")
    print(json.dumps({
        "status": result.status, "confidence": round(result.confidence, 3),
        "tokens_used": result.tokens_used, "latency_ms": round(result.latency_ms, 2),
        **result.trace,
    }, indent=2))
    store.close()


if __name__ == "__main__":
    main()
