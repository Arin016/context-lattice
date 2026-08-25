from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

SCHEMA_VERSION = 5


@dataclass(frozen=True)
class Event:
    id: int
    conversation_id: str
    seq: int
    occurred_at: str
    actor: str
    content: str
    source_hash: str
    source_type: str = "generic"
    source_uri: str | None = None
    source_record: str | None = None
    fact_key: str | None = None
    supersedes_id: int | None = None


class MemoryStore:
    """SQLite source of truth. Events are immutable; indexes can be rebuilt."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        filesystem_path = Path(path) if str(path) != ":memory:" else None
        was_present = filesystem_path.exists() if filesystem_path else True
        self.db = sqlite3.connect(str(path), timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA busy_timeout = 30000")
        self.db.execute("PRAGMA synchronous = NORMAL")
        if str(path) != ":memory:":
            self.db.execute("PRAGMA journal_mode = WAL")
            if not was_present:
                for candidate in (filesystem_path, Path(f"{filesystem_path}-wal"), Path(f"{filesystem_path}-shm")):
                    if candidate.exists():
                        os.chmod(candidate, 0o600)
        try:
            self._guard_schema_version()
            self._schema()
        except Exception:
            self.db.close()
            raise

    def _guard_schema_version(self) -> None:
        exists = self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_metadata'"
        ).fetchone()
        if not exists:
            return
        row = self.db.execute(
            "SELECT value FROM schema_metadata WHERE key='schema_version'"
        ).fetchone()
        if row is None:
            return
        try:
            version = int(row[0])
        except (TypeError, ValueError) as exc:
            raise RuntimeError("database has an invalid schema version") from exc
        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"database schema {version} is newer than supported schema {SCHEMA_VERSION}"
            )

    def _schema(self) -> None:
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
              id INTEGER PRIMARY KEY,
              conversation_id TEXT NOT NULL,
              seq INTEGER NOT NULL,
              occurred_at TEXT NOT NULL,
              actor TEXT NOT NULL,
              content TEXT NOT NULL,
              source_hash TEXT NOT NULL,
              source_type TEXT NOT NULL DEFAULT 'generic',
              source_uri TEXT,
              source_record TEXT,
              raw_record_json TEXT,
              fact_key TEXT,
              supersedes_id INTEGER REFERENCES events(id),
              metadata_json TEXT NOT NULL DEFAULT '{}',
              UNIQUE(conversation_id, seq),
              UNIQUE(source_uri, source_record, source_hash)
            );
            CREATE INDEX IF NOT EXISTS events_time ON events(conversation_id, occurred_at);
            CREATE INDEX IF NOT EXISTS events_fact ON events(conversation_id, fact_key, occurred_at);
            CREATE TRIGGER IF NOT EXISTS events_immutable_update
              BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are immutable'); END;
            CREATE TRIGGER IF NOT EXISTS events_immutable_delete
              BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are immutable'); END;
            CREATE VIRTUAL TABLE IF NOT EXISTS events_fts USING fts5(
              content, actor, entities, tokenize='unicode61 tokenchars ''-_'''
            );

            CREATE TABLE IF NOT EXISTS summary_nodes (
              id INTEGER PRIMARY KEY,
              node_id TEXT NOT NULL UNIQUE,
              conversation_id TEXT NOT NULL,
              level INTEGER NOT NULL,
              start_seq INTEGER NOT NULL,
              end_seq INTEGER NOT NULL,
              summary TEXT NOT NULL,
              summary_version INTEGER NOT NULL,
              source_hash TEXT NOT NULL,
              created_at TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS summaries_fts USING fts5(
              node_id UNINDEXED, summary, tokenize='unicode61 tokenchars ''-_'''
            );
            CREATE TABLE IF NOT EXISTS summary_children (
              parent_node_id TEXT NOT NULL,
              child_node_id TEXT NOT NULL,
              ordinal INTEGER NOT NULL,
              PRIMARY KEY(parent_node_id, child_node_id)
            );
            CREATE INDEX IF NOT EXISTS summary_children_child ON summary_children(child_node_id);
            CREATE TABLE IF NOT EXISTS embeddings (
              target_kind TEXT NOT NULL CHECK(target_kind IN ('event','summary')),
              target_id TEXT NOT NULL,
              vector_json TEXT NOT NULL,
              model TEXT NOT NULL,
              PRIMARY KEY(target_kind, target_id, model)
            );
            CREATE TABLE IF NOT EXISTS embedding_postings (
              target_kind TEXT NOT NULL CHECK(target_kind IN ('event','summary')),
              model TEXT NOT NULL,
              dimension INTEGER NOT NULL,
              target_id TEXT NOT NULL,
              weight REAL NOT NULL,
              PRIMARY KEY(target_kind, model, dimension, target_id)
            ) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS postings_lookup
              ON embedding_postings(target_kind, model, dimension);
            CREATE TABLE IF NOT EXISTS event_postings (
              dimension INTEGER NOT NULL,
              target_id INTEGER NOT NULL,
              weight REAL NOT NULL,
              PRIMARY KEY(dimension, target_id)
            ) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS summary_postings (
              dimension INTEGER NOT NULL,
              target_id INTEGER NOT NULL,
              weight REAL NOT NULL,
              PRIMARY KEY(dimension, target_id)
            ) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS index_coverage (
              event_id INTEGER PRIMARY KEY REFERENCES events(id),
              model TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS entities (
              target_kind TEXT NOT NULL,
              target_id TEXT NOT NULL,
              entity TEXT NOT NULL,
              PRIMARY KEY(target_kind, target_id, entity)
            );
            CREATE TABLE IF NOT EXISTS import_runs (
              id INTEGER PRIMARY KEY,
              source_uri TEXT NOT NULL,
              adapter TEXT NOT NULL,
              imported INTEGER NOT NULL,
              skipped INTEGER NOT NULL,
              errors_json TEXT NOT NULL,
              adapter_version TEXT NOT NULL DEFAULT '1',
              created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS schema_metadata (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );
            INSERT INTO schema_metadata(key,value) VALUES('schema_version','5')
              ON CONFLICT(key) DO NOTHING;
            """
        )
        import_columns = {str(row[1]) for row in self.db.execute("PRAGMA table_info(import_runs)")}
        if "adapter_version" not in import_columns:
            self.db.execute("ALTER TABLE import_runs ADD COLUMN adapter_version TEXT NOT NULL DEFAULT '1'")
        self.db.execute(
            "UPDATE schema_metadata SET value=? WHERE key='schema_version' AND CAST(value AS INTEGER)<?",
            (str(SCHEMA_VERSION), SCHEMA_VERSION),
        )
        self.db.commit()

    def integrity_report(self) -> dict:
        quick_check = str(self.db.execute("PRAGMA quick_check(1)").fetchone()[0])
        foreign_key_errors = len(self.db.execute("PRAGMA foreign_key_check").fetchall())
        events = int(self.db.execute("SELECT COUNT(*) FROM events").fetchone()[0])
        indexed_events = int(self.db.execute("SELECT COUNT(*) FROM index_coverage").fetchone()[0])
        model_row = self.db.execute(
            "SELECT value FROM schema_metadata WHERE key='embedding_model'"
        ).fetchone()
        from .index import HashEmbedder

        coverage_models = {
            str(row[0]) for row in self.db.execute("SELECT DISTINCT model FROM index_coverage")
        }
        index_current = (
            events == indexed_events
            and (events == 0 or coverage_models == {HashEmbedder().model})
            and (events == 0 or bool(model_row and model_row[0] == HashEmbedder().model))
        )
        return {
            "healthy": quick_check == "ok" and foreign_key_errors == 0 and index_current,
            "quick_check": quick_check,
            "foreign_key_errors": foreign_key_errors,
            "events": events,
            "indexed_events": indexed_events,
            "index_current": index_current,
        }

    def append(
        self,
        conversation_id: str,
        occurred_at: str,
        actor: str,
        content: str,
        *,
        fact_key: str | None = None,
        entities: Iterable[str] = (),
        metadata: dict | None = None,
        source_type: str = "generic",
        source_uri: str | None = None,
        source_record: str | None = None,
        source_hash: str | None = None,
        raw_record_json: str | None = None,
        commit: bool = True,
    ) -> Event:
        if source_uri is not None and source_record is not None and source_hash is not None:
            existing = self.db.execute(
                "SELECT id FROM events WHERE source_uri=? AND source_record=? AND source_hash=?",
                (source_uri, source_record, source_hash),
            ).fetchone()
            if existing:
                return self.event(int(existing[0]))
        seq = self.db.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 FROM events WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()[0]
        digest = source_hash or event_digest(conversation_id, seq, occurred_at, actor, content)
        supersedes = None
        if fact_key:
            row = self.db.execute(
                "SELECT id FROM events WHERE conversation_id=? AND fact_key=? ORDER BY occurred_at DESC, id DESC LIMIT 1",
                (conversation_id, fact_key),
            ).fetchone()
            supersedes = row[0] if row else None
        cur = self.db.execute(
            """INSERT INTO events
               (conversation_id,seq,occurred_at,actor,content,source_hash,source_type,source_uri,source_record,raw_record_json,fact_key,supersedes_id,metadata_json)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                conversation_id,
                seq,
                occurred_at,
                actor,
                content,
                digest,
                source_type,
                source_uri,
                source_record,
                raw_record_json,
                fact_key,
                supersedes,
                json.dumps(metadata or {}, sort_keys=True),
            ),
        )
        event_id = int(cur.lastrowid)
        entity_text = " ".join(sorted(set(entities)))
        self.db.execute(
            "INSERT INTO events_fts(rowid,content,actor,entities) VALUES(?,?,?,?)",
            (event_id, content, actor, entity_text),
        )
        self.db.executemany(
            "INSERT OR IGNORE INTO entities VALUES('event',?,?)",
            ((str(event_id), entity.lower()) for entity in entities),
        )
        if commit:
            self.db.commit()
        return self.event(event_id)

    def event(self, event_id: int) -> Event:
        row = self.db.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        if row is None:
            raise KeyError(event_id)
        return self._event(row)

    def events(self, conversation_id: str | None = None) -> list[Event]:
        if conversation_id:
            rows = self.db.execute(
                "SELECT * FROM events WHERE conversation_id=? ORDER BY seq", (conversation_id,)
            )
        else:
            rows = self.db.execute("SELECT * FROM events ORDER BY occurred_at,id")
        return [self._event(row) for row in rows]

    def events_in_range(self, conversation_id: str, start: int, end: int) -> list[Event]:
        rows = self.db.execute(
            "SELECT * FROM events WHERE conversation_id=? AND seq BETWEEN ? AND ? ORDER BY seq",
            (conversation_id, start, end),
        )
        return [self._event(row) for row in rows]

    def latest_fact_event_ids(self) -> set[int]:
        rows = self.db.execute(
            """SELECT e.id FROM events e
               WHERE e.fact_key IS NULL OR NOT EXISTS(
                 SELECT 1 FROM events newer
                 WHERE newer.conversation_id=e.conversation_id AND newer.fact_key=e.fact_key
                   AND (newer.occurred_at>e.occurred_at OR
                       (newer.occurred_at=e.occurred_at AND newer.id>e.id)))"""
        )
        return {int(row[0]) for row in rows}

    def verify(self, event: Event) -> bool:
        if event.source_uri and event.source_record:
            row = self.db.execute("SELECT raw_record_json FROM events WHERE id=?", (event.id,)).fetchone()
            return bool(row and row[0]) and hashlib.sha256(row[0].encode()).hexdigest() == event.source_hash
        return event.source_hash == event_digest(
            event.conversation_id, event.seq, event.occurred_at, event.actor, event.content
        )

    def clear_indexes(self, conversations: Iterable[str] | None = None, *, commit: bool = True) -> None:
        selected = list(conversations or [])
        if not selected:
            for statement in (
                "DELETE FROM summary_children", "DELETE FROM summaries_fts",
                "DELETE FROM summary_nodes", "DELETE FROM embeddings",
                "DELETE FROM embedding_postings", "DELETE FROM event_postings",
                "DELETE FROM summary_postings", "DELETE FROM index_coverage",
                "DELETE FROM entities WHERE target_kind='summary'",
            ):
                self.db.execute(statement)
            if commit:
                self.db.commit()
            return
        for conversation in selected:
            self.db.execute(
                """DELETE FROM summary_children WHERE parent_node_id IN
                   (SELECT node_id FROM summary_nodes WHERE conversation_id=?) OR child_node_id IN
                   (SELECT node_id FROM summary_nodes WHERE conversation_id=?)""",
                (conversation, conversation),
            )
            self.db.execute(
                """DELETE FROM embeddings WHERE target_kind='summary' AND target_id IN
                   (SELECT node_id FROM summary_nodes WHERE conversation_id=?)""", (conversation,)
            )
            self.db.execute(
                """DELETE FROM embedding_postings WHERE target_kind='summary' AND target_id IN
                   (SELECT node_id FROM summary_nodes WHERE conversation_id=?)""", (conversation,)
            )
            self.db.execute(
                "DELETE FROM summaries_fts WHERE rowid IN (SELECT id FROM summary_nodes WHERE conversation_id=?)",
                (conversation,),
            )
            self.db.execute(
                """DELETE FROM summary_postings WHERE target_id IN
                   (SELECT id FROM summary_nodes WHERE conversation_id=?)""", (conversation,)
            )
            self.db.execute(
                """DELETE FROM embeddings WHERE target_kind='event' AND target_id IN
                   (SELECT CAST(id AS TEXT) FROM events WHERE conversation_id=?)""", (conversation,)
            )
            self.db.execute(
                """DELETE FROM embedding_postings WHERE target_kind='event' AND target_id IN
                   (SELECT CAST(id AS TEXT) FROM events WHERE conversation_id=?)""", (conversation,)
            )
            self.db.execute(
                "DELETE FROM event_postings WHERE target_id IN (SELECT id FROM events WHERE conversation_id=?)",
                (conversation,),
            )
            self.db.execute(
                "DELETE FROM index_coverage WHERE event_id IN (SELECT id FROM events WHERE conversation_id=?)",
                (conversation,),
            )
            self.db.execute("DELETE FROM summary_nodes WHERE conversation_id=?", (conversation,))
        if commit:
            self.db.commit()

    @staticmethod
    def _event(row: sqlite3.Row) -> Event:
        return Event(
            id=row["id"], conversation_id=row["conversation_id"], seq=row["seq"],
            occurred_at=row["occurred_at"], actor=row["actor"], content=row["content"],
            source_hash=row["source_hash"], source_type=row["source_type"],
            source_uri=row["source_uri"], source_record=row["source_record"],
            fact_key=row["fact_key"],
            supersedes_id=row["supersedes_id"],
        )

    def close(self) -> None:
        self.db.close()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def event_digest(conversation_id: str, seq: int, occurred_at: str, actor: str, content: str) -> str:
    return hashlib.sha256(
        f"{conversation_id}\0{seq}\0{occurred_at}\0{actor}\0{content}".encode()
    ).hexdigest()
