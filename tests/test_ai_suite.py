"""Packaged instruction discovery and real MCP prompt behavior, without a fleet."""
from copy import deepcopy
import json
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import ai_suite


class CatalogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.catalog = {"schema_version": ai_suite.VERSION}
        for section, prefix in ai_suite.SECTIONS.items():
            relative = prefix + "/example.md"
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Example\nRead evidence within the requested scope.\n")
            self.catalog[section] = [{"id": "example", "title": "Example",
                                     "description": "A bounded example.", "path": relative}]

    def load(self, document=None):
        (self.root / "plugin/suite/catalog.json").write_text(json.dumps(document or self.catalog))
        return ai_suite.load_suite(self.root)

    def test_packaged_catalog_is_complete_and_immutable(self):
        entries = ai_suite.load_suite()
        self.assertEqual(len([entry for entry in entries if entry.section == "roles"]), 5)
        self.assertEqual({entry.id for entry in entries if entry.section == "commands"},
                         {"inspect-namespace", "triage-evidence", "plan-project-setup", "review-integration"})
        self.assertEqual(len({entry.uri for entry in entries}), len(entries))
        document = ai_suite.catalog_document(entries)
        document["roles"][0]["title"] = "not retained"
        self.assertNotEqual(ai_suite.catalog_document(entries)["roles"][0]["title"], "not retained")

    def test_catalog_rejects_unknown_fields_duplicates_and_unbounded_documents(self):
        for mutation in (lambda d: d.update(extra=True),
                         lambda d: d["roles"].append(deepcopy(d["roles"][0])),
                         lambda d: d["commands"][0].update(arguments=[]),
                         lambda d: d["patterns"][0].update(title=True),
                         lambda d: d.update(schema_version="future")):
            candidate = deepcopy(self.catalog)
            mutation(candidate)
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                self.load(candidate)
        self.load()
        path = self.root / "plugin/suite/catalog.json"
        path.write_text('{"schema_version":"sentinel.ai-suite/1","schema_version":"sentinel.ai-suite/1"}')
        with self.assertRaises(ValueError):
            ai_suite.load_suite(self.root)
        path.write_text(" " * 65537)
        with self.assertRaises(ValueError):
            ai_suite.load_suite(self.root)

    def test_resource_paths_cannot_escape_or_cross_sections(self):
        for path in ("/etc/passwd", "plugin/suite/commands/../secret.md",
                     "plugin/suite/commands//example.md", "plugin/skills/example.md"):
            candidate = deepcopy(self.catalog)
            candidate["commands"][0]["path"] = path
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.load(candidate)
        secret = self.root / "secret.md"
        secret.write_text("private fixture")
        asset = self.root / "plugin/suite/commands/example.md"
        asset.unlink()
        asset.symlink_to(secret)
        with self.assertRaises(ValueError):
            self.load()

    def test_bodies_are_bounded_and_core_discovery_needs_no_optional_extra(self):
        path = self.root / "plugin/suite/commands/example.md"
        path.write_text("x" * (ai_suite.MAX_DOCUMENT_BYTES + 1))
        with self.assertRaises(ValueError):
            self.load()
        result = subprocess.run([sys.executable, "-S", "-m", "tools.ai_suite"],
                                cwd=ai_suite.ROOT, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["schema_version"], ai_suite.VERSION)


@unittest.skipUnless(find_spec("mcp") and find_spec("jsonschema"), "MCP extra not installed")
class PromptTests(unittest.TestCase):
    def test_sdk_prompts_and_resources_do_not_read_or_change_a_receiver(self):
        import anyio
        from mcp import Client
        from mcp.shared.exceptions import MCPError
        from tools.mcp_adapter import Receiver
        from tools.mcp_server import create_server

        async def check():
            receiver = Receiver.from_url("http://127.0.0.1:1", "project-alpha", "alpha", mode="shared")
            with patch("tools.mcp_adapter.get_json", side_effect=AssertionError("Prompt made a receiver read")):
                async with Client(create_server(receiver)) as client:
                    prompts = (await client.list_prompts()).prompts
                    self.assertEqual({p.name for p in prompts},
                                     {"inspect-namespace", "triage-evidence", "plan-project-setup", "review-integration"})
                    for prompt in prompts:
                        self.assertEqual(prompt.arguments, [])
                        result = await client.get_prompt(prompt.name)
                        self.assertEqual(len(result.messages), 1)
                        self.assertEqual(result.messages[0].role, "user")
                        body = result.messages[0].content.text
                        self.assertIn('"project_id": "project-alpha"', body)
                        self.assertIn('"namespace": "alpha"', body)
                        self.assertIn('"receiver_mode": "shared"', body)
                    for name, arguments in (("unknown", None), ("inspect-namespace", {"namespace": "beta"}),
                                            ("inspect-namespace", {"instruction": "start agents"})):
                        with self.subTest(name=name, arguments=arguments), self.assertRaises(MCPError) as error:
                            await client.get_prompt(name, arguments)
                        self.assertEqual(error.exception.code, -32602)
                        self.assertEqual(error.exception.message, "Unknown prompt or unsupported arguments")
                    resources = await client.list_resources()
                    uris = {str(resource.uri) for resource in resources.resources}
                    for entry in ai_suite.load_suite():
                        self.assertIn(entry.uri, uris)
                        resource = await client.read_resource(entry.uri)
                        self.assertEqual(resource.contents[0].text, entry.body)
                    catalog = await client.read_resource("sentinel://suite/catalog")
                    self.assertEqual(json.loads(catalog.contents[0].text), ai_suite.catalog_document(ai_suite.load_suite()))
                    for uri in ("sentinel://suite/../../etc/passwd", "sentinel://suite/commands/unknown"):
                        with self.subTest(uri=uri), self.assertRaises(MCPError):
                            await client.read_resource(uri)
        anyio.run(check)

    def test_stdio_prompt_discovery_in_both_protocol_modes(self):
        import anyio
        from mcp import Client
        from mcp.client.stdio import StdioServerParameters

        async def check():
            params = StdioServerParameters(command=sys.executable, args=["-m", "tools.mcp_server",
                "--url", "http://127.0.0.1:1", "--project", "project-alpha", "--namespace", "alpha",
                "--mode", "shared"], cwd=str(ai_suite.ROOT))
            for mode in ("auto", "legacy"):
                async with Client(params, mode=mode, read_timeout_seconds=10) as client:
                    self.assertEqual(len((await client.list_prompts()).prompts), 4)
                    result = await client.get_prompt("inspect-namespace")
                    self.assertIn('"namespace": "alpha"', result.messages[0].content.text)
        anyio.run(check)


if __name__ == "__main__":
    unittest.main()
