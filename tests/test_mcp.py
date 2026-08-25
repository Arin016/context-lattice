import tempfile
import unittest
from pathlib import Path

from mcp import Client

import context_lattice.mcp_server as server
from context_lattice.service import MemoryService, ServiceSettings


class MCPContractTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        fixture = Path(__file__).parent / "fixtures" / "codex.jsonl"
        self.source = root / "codex.jsonl"
        self.source.write_bytes(fixture.read_bytes())
        self.original_service = server.service
        server.service = MemoryService(ServiceSettings(root / "memory.db", (root,)))

    async def asyncTearDown(self):
        server.service = self.original_service
        self.temporary.cleanup()

    async def test_official_client_discovers_and_calls_tools(self):
        async with Client(server.mcp) as client:
            listed = await client.list_tools()
            self.assertEqual(
                {tool.name for tool in listed.tools},
                {"memory_search", "memory_get", "memory_explain", "memory_sync", "memory_status"},
            )
            synced = await client.call_tool("memory_sync", {"paths": [str(self.source)]})
            self.assertFalse(synced.is_error)
            self.assertEqual(synced.structured_content["imported"], 2)
            searched = await client.call_tool(
                "memory_search", {"query": "What payment reference is PAY-441-Z?"}
            )
            self.assertFalse(searched.is_error)
            self.assertEqual(searched.structured_content["status"], "ok")
            self.assertTrue(searched.structured_content["evidence"][0]["citation"])


if __name__ == "__main__":
    unittest.main()
