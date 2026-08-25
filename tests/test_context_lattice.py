import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from context_lattice.benchmark import build_fixture
from context_lattice.engine import MemoryEngine
from context_lattice.importers import ImportLimits, import_file, import_path, verify_source_event
from context_lattice.index import TreeIndexer, merkle_hash
from context_lattice.locking import DatabaseMaintenanceLock
from context_lattice.store import MemoryStore


class ContextLatticeTest(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()

    def tearDown(self):
        self.store.close()

    def test_append_only_correction_chain(self):
        old = self.store.append("c", "2025-01-01T00:00:00Z", "A", "Room is Amber", fact_key="room")
        new = self.store.append("c", "2025-01-02T00:00:00Z", "A", "Room is Cobalt", fact_key="room")
        self.assertEqual(new.supersedes_id, old.id)
        self.assertEqual(len(self.store.events()), 2)
        self.assertIn(new.id, self.store.latest_fact_event_ids())
        self.assertNotIn(old.id, self.store.latest_fact_event_ids())
        self.assertTrue(self.store.verify(old))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.db.execute("UPDATE events SET content='tampered' WHERE id=?", (old.id,))

        other = self.store.append("other", "2025-01-03T00:00:00Z", "B", "Room is Jade", fact_key="room")
        self.assertIsNone(other.supersedes_id)
        self.assertIn(other.id, self.store.latest_fact_event_ids())

    def test_source_hash_is_stable_and_summary_resolves_to_range(self):
        events = [self.store.append("c", f"2025-01-0{i}T00:00:00Z", "A", f"message {i}") for i in range(1, 5)]
        TreeIndexer(self.store, fanout=2).rebuild()
        root = self.store.db.execute("SELECT * FROM summary_nodes ORDER BY level DESC LIMIT 1").fetchone()
        self.assertEqual(root["source_hash"], merkle_hash([
            row[0] for row in self.store.db.execute("SELECT source_hash FROM summary_nodes WHERE level=0 ORDER BY start_seq")
        ]))
        self.assertEqual([e.id for e in self.store.events_in_range("c", root["start_seq"], root["end_seq"])], [e.id for e in events])

    def test_exact_identifier_and_current_fact(self):
        cases = build_fixture(self.store)
        TreeIndexer(self.store).rebuild()
        engine = MemoryEngine(self.store)
        exact = next(c for c in cases if c.category == "exact_identifier")
        result = engine.retrieve(exact.query)
        self.assertIn(exact.expected_ids[0], [e.event.id for e in result.evidence])
        corrected = next(c for c in cases if c.category == "correction")
        result = engine.retrieve(corrected.query)
        ids = [e.event.id for e in result.evidence]
        self.assertIn(corrected.expected_ids[0], ids)
        self.assertNotIn(corrected.stale_ids[0], ids)

    def test_unknown_question_abstains(self):
        self.store.append("c", "2025-01-01T00:00:00Z", "A", "Launch code is ORBIT-1")
        TreeIndexer(self.store).rebuild()
        result = MemoryEngine(self.store).retrieve("What is Priya's private salary?")
        self.assertEqual(result.status, "abstain")
        self.assertEqual(result.evidence, [])

    def test_index_and_retrieval_are_deterministic(self):
        build_fixture(self.store)
        indexer = TreeIndexer(self.store)
        indexer.rebuild()
        first_nodes = [tuple(row) for row in self.store.db.execute(
            "SELECT node_id,summary,source_hash FROM summary_nodes ORDER BY node_id"
        )]
        first_vectors = [tuple(row) for row in self.store.db.execute(
            "SELECT target_kind,target_id,vector_json FROM embeddings ORDER BY target_kind,target_id"
        )]
        engine = MemoryEngine(self.store)
        first = engine.retrieve("What is archive codename ORBIT-4102?")
        second = engine.retrieve("What is archive codename ORBIT-4102?")
        self.assertEqual(
            [(item.event.id, item.methods, item.score) for item in first.evidence],
            [(item.event.id, item.methods, item.score) for item in second.evidence],
        )
        self.assertEqual((first.status, first.confidence, first.tokens_used, first.trace),
                         (second.status, second.confidence, second.tokens_used, second.trace))
        indexer.rebuild()
        self.assertEqual(first_nodes, [tuple(row) for row in self.store.db.execute(
            "SELECT node_id,summary,source_hash FROM summary_nodes ORDER BY node_id"
        )])
        self.assertEqual(first_vectors, [tuple(row) for row in self.store.db.execute(
            "SELECT target_kind,target_id,vector_json FROM embeddings ORDER BY target_kind,target_id"
        )])

    def test_semantic_search_uses_postings_not_event_vector_scan(self):
        build_fixture(self.store)
        TreeIndexer(self.store).rebuild()
        statements = []
        self.store.db.set_trace_callback(statements.append)
        MemoryEngine(self.store)._semantic("archive codename ORBIT-4102", "event", 8)
        self.store.db.set_trace_callback(None)
        sql = "\n".join(statements).lower()
        self.assertIn("event_postings", sql)
        self.assertNotIn("from embeddings", sql)

    def test_partial_rebuild_preserves_other_conversation_index(self):
        self.store.append("a", "2025-01-01T00:00:00Z", "A", "alpha ORBIT-1")
        self.store.append("b", "2025-01-01T00:00:00Z", "B", "beta COBALT-2")
        indexer = TreeIndexer(self.store, fanout=2)
        indexer.rebuild()
        before = [tuple(row) for row in self.store.db.execute(
            "SELECT node_id,summary,source_hash,created_at FROM summary_nodes WHERE conversation_id='b'"
        )]
        self.store.append("a", "2025-01-02T00:00:00Z", "A", "alpha changed to ORBIT-3")
        indexer.rebuild(["a"])
        after = [tuple(row) for row in self.store.db.execute(
            "SELECT node_id,summary,source_hash,created_at FROM summary_nodes WHERE conversation_id='b'"
        )]
        self.assertEqual(before, after)
        result = MemoryEngine(self.store).retrieve("COBALT-2")
        self.assertTrue(any(item.event.conversation_id == "b" for item in result.evidence))

    def test_provider_adapters_are_detected_and_idempotent(self):
        fixtures = Path(__file__).parent / "fixtures"
        expected = {
            "codex.jsonl": "codex", "cursor.json": "cursor",
            "kiro.jsonl": "kiro", "claude.jsonl": "claude",
        }
        for filename, adapter in expected.items():
            result = import_file(self.store, fixtures / filename)
            self.assertEqual(result.adapter, adapter)
            self.assertEqual(result.imported, 2)
            repeated = import_file(self.store, fixtures / filename)
            self.assertEqual(repeated.imported, 0)
            self.assertEqual(repeated.duplicates, 2)
        self.assertEqual(len(self.store.events()), 8)
        self.assertTrue(all(self.store.verify(event) for event in self.store.events()))
        self.assertTrue(all(verify_source_event(event) for event in self.store.events()))

    def test_input_limits_reject_oversized_files_without_importing(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "large.jsonl"
            source.write_text('{"role":"user","content":"too large"}\n', encoding="utf-8")
            result = import_path(
                self.store, source,
                limits=ImportLimits(max_files=10, max_file_bytes=8, max_record_bytes=8, max_content_chars=8),
            )
            self.assertEqual(result.imported, 0)
            self.assertTrue(result.errors)

    def test_malformed_jsonl_is_audited_without_leaking_content(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "broken.jsonl"
            source.write_text(
                '{"role":"user","content":"valid"}\n{"SECRET_MARKER":"unterminated"\n', encoding="utf-8"
            )
            result = import_path(self.store, source)
            self.assertEqual(result.imported, 1)
            self.assertEqual(result.skipped, 1)
            self.assertEqual(len(result.errors), 1)
            self.assertNotIn("SECRET_MARKER", result.errors[0])

    def test_allowed_root_rejects_nested_symlink_escape(self):
        if os.name == "nt":
            self.skipTest("Windows symlink creation requires optional developer privileges")
        with tempfile.TemporaryDirectory() as allowed, tempfile.TemporaryDirectory() as outside:
            outside_file = Path(outside) / "secret.jsonl"
            outside_file.write_text('{"role":"user","content":"secret"}\n', encoding="utf-8")
            (Path(allowed) / "escaped.jsonl").symlink_to(outside_file)
            with self.assertRaises(PermissionError):
                import_path(self.store, allowed, allowed_roots=(Path(allowed),))

    def test_future_schema_is_rejected_and_integrity_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "future.db"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE schema_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            connection.execute("INSERT INTO schema_metadata VALUES('schema_version','999')")
            connection.commit()
            connection.close()
            with self.assertRaises(RuntimeError):
                MemoryStore(database)

        self.store.append("health", "2026-01-01T00:00:00Z", "user", "Health check event")
        TreeIndexer(self.store).rebuild()
        self.assertTrue(self.store.integrity_report()["healthy"])

    def test_schema_four_import_audit_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "old.db"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE schema_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            connection.execute("INSERT INTO schema_metadata VALUES('schema_version','4')")
            connection.execute(
                """CREATE TABLE import_runs(
                   id INTEGER PRIMARY KEY,source_uri TEXT NOT NULL,adapter TEXT NOT NULL,
                   imported INTEGER NOT NULL,skipped INTEGER NOT NULL,errors_json TEXT NOT NULL,
                   created_at TEXT NOT NULL)"""
            )
            connection.commit()
            connection.close()
            migrated = MemoryStore(database)
            columns = {row[1] for row in migrated.db.execute("PRAGMA table_info(import_runs)")}
            version = migrated.db.execute(
                "SELECT value FROM schema_metadata WHERE key='schema_version'"
            ).fetchone()[0]
            migrated.close()
            self.assertIn("adapter_version", columns)
            self.assertEqual(version, "5")

    def test_events_without_sparse_features_are_still_covered(self):
        event = self.store.append("empty-vector", "2026-01-01T00:00:00Z", "user", "the and is")
        TreeIndexer(self.store).rebuild()
        self.assertEqual(
            self.store.db.execute("SELECT event_id FROM index_coverage").fetchone()[0], event.id
        )
        self.assertTrue(self.store.integrity_report()["healthy"])

    def test_cross_process_maintenance_lock_is_non_reentrant(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "locked.db"
            with DatabaseMaintenanceLock(database):
                with self.assertRaises(RuntimeError):
                    with DatabaseMaintenanceLock(database):
                        pass


if __name__ == "__main__":
    unittest.main()
