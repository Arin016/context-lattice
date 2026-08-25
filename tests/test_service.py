import os
import tempfile
import unittest
from pathlib import Path
from stat import S_IMODE

from context_lattice.service import MemoryService, ServiceSettings, parse_citation


class MemoryServiceTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        fixture = Path(__file__).parent / "fixtures" / "codex.jsonl"
        self.source = self.root / "codex.jsonl"
        self.source.write_bytes(fixture.read_bytes())
        self.service = MemoryService(ServiceSettings(self.root / "memory.db", (self.root,)))

    def tearDown(self):
        self.temporary.cleanup()

    def test_sync_search_and_resolve_verified_citation(self):
        synced = self.service.sync([str(self.source)])
        self.assertEqual(synced["imported"], 2)
        result = self.service.search("What payment reference is PAY-441-Z?", debug=True)
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["untrusted_evidence"])
        citation = result["evidence"][0]["citation"]
        resolved = self.service.get(citation)
        self.assertTrue(resolved["source_verified"])
        self.assertNotIn("raw_record_json", resolved)
        with self.assertRaises(PermissionError):
            self.service.get(citation, include_raw=True)
        self.assertIn("trace", result)

    def test_sync_rejects_paths_outside_allowlist(self):
        with self.assertRaises(PermissionError):
            self.service.sync([str(Path(__file__).resolve())])

    def test_stale_database_is_reindexed_even_when_import_is_duplicate(self):
        self.service.sync([str(self.source)])
        from context_lattice.store import MemoryStore

        store = MemoryStore(self.root / "memory.db")
        store.clear_indexes()
        store.close()
        synced = self.service.sync([str(self.source)])
        self.assertEqual(synced["imported"], 0)
        self.assertGreater(self.service.status()["postings"], 0)

    def test_citation_parser_rejects_ambiguous_values(self):
        with self.assertRaises(ValueError):
            parse_citation("not-a-citation")
        with self.assertRaises(ValueError):
            parse_citation("codex:/tmp/x#1@short")

    def test_new_database_is_owner_only(self):
        if os.name == "nt":
            self.skipTest("POSIX mode bits are not the Windows ACL model")
        self.service.status()
        self.assertEqual(S_IMODE(self.service.settings.database.stat().st_mode), 0o600)

    def test_query_size_is_bounded(self):
        with self.assertRaises(ValueError):
            self.service.search("x" * 8193)


if __name__ == "__main__":
    unittest.main()
