"""MCP boundary tests: synthetic HTTP peers, real receiver, real SDK stdio."""
from __future__ import annotations

import contextlib
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HAS_MCP = importlib.util.find_spec("mcp") is not None
if HAS_MCP:
    import anyio
    from mcp import Client, StdioServerParameters
    from mcp.shared.exceptions import MCPError
    from tools import mcp_adapter as adapter
    from tools.mcp_server import create_server
from tools import sentinel

CFG = {"version": "1.1.0", "project_id": "fixture", "title": "Fixture", "namespace": "fixture",
       "ttl_seconds": 90, "bindings": {}, "roster": [{"seat": "dev.lead", "team": "dev", "runtime": "codex"}]}


@contextlib.contextmanager
def peer(respond):
    """Task-owned HTTP fixture with bounded cleanup and captured GET paths."""
    paths = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            respond(self, self.path, len(paths))

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
    thread.start()
    try:
        yield adapter.Receiver.from_url(f"http://127.0.0.1:{server.server_port}", "fixture", "fixture"), paths
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def reply(handler, data, *, status=200, headers=None):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    handler.send_response(status)
    for key, value in (headers or {"Content-Type": "application/json", "Content-Length": str(len(raw))}).items():
        handler.send_header(key, value)
    handler.end_headers()
    try:
        handler.wfile.write(raw)
    except (BrokenPipeError, ConnectionResetError):
        pass


@unittest.skipUnless(HAS_MCP, "Install the optional [mcp] extra to run MCP protocol tests")
class MCPTests(unittest.TestCase):
    def test_each_advertised_tool_contract_is_shipped_and_valid(self):
        from jsonschema import Draft202012Validator
        for name,tool in adapter.TOOLS.items():
            with self.subTest(tool=name):Draft202012Validator.check_schema(adapter.contract_schema(tool.contract))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.store = sentinel.Store(self.folder / "fixture.sqlite", CFG)
        self.coverage = self.store.coverage("fixture-epoch", json.loads((ROOT / "module.json").read_text())["version"])

    def tearDown(self):
        self.temp.cleanup()

    def response(self, handler, path, _count):
        payloads = {
            "/api/v3/coverage": self.coverage,
            "/api/v1/status": self.store.status(),
            "/api/v1/roster": CFG["roster"],
            "/api/v2/snapshot": self.store.snapshot_v2(),
            "/api/v1/history": self.store.history(0, 100),
            "/api/v2/intake": {"schema_version": "1.0.0", "epoch": "fixture-epoch", "since_ns": "1", "outcomes": []},
        }
        key = path.split("?", 1)[0]
        reply(handler, payloads.get(key, {"error": "fixture unavailable"}), status=200 if key in payloads else 404)

    def assert_code(self, code, callable_, *args):
        with self.assertRaises(adapter.AdapterError) as error:
            callable_(*args)
        self.assertEqual(error.exception.code, code)
        return error.exception

    def test_only_explicit_numeric_loopback_and_valid_identity(self):
        for url in ("http://localhost:8766", "https://127.0.0.1:8766", "http://127.1:8766",
                    "http://127.0.0.1:8766/x", "http://u:p@127.0.0.1:8766", "http://127.0.0.1:8766?x=1",
                    "http://[::1]:8766", "http://127.0.0.1:0", "http://127.0.0.1:65536", "http://example.com:80",
                    "http://127.0.0.1:8766\n"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                adapter.Receiver.from_url(url, "fixture", "fixture")
        for project, namespace in (("../x", "fixture"), ("Fixture", "fixture"), ("fixture", ""), ("fixture", "x\n")):
            with self.assertRaises(ValueError):
                adapter.Receiver.from_url("http://127.0.0.1:8766", project, namespace)

    def test_unknown_and_invalid_inputs_never_reach_http(self):
        with peer(self.response) as (receiver, paths):
            self.assert_code("unknown_tool", adapter.read_tool, receiver, "run_command", {})
            for name, arguments in (("sentinel_status", {"url": "http://other"}), ("sentinel_status", []),
                                    ("sentinel_history", {"after": True}), ("sentinel_history", {"limit": 0}),
                                    ("sentinel_history", {"limit": 501}), ("sentinel_snapshot", {"at": -1}),
                                    ("sentinel_evidence", {"at": "1"}), ("sentinel_evidence", {"at": 1.0}),
                                    ("sentinel_snapshot", {"at": 9007199254740992})):
                with self.subTest(name=name, arguments=arguments):
                    self.assert_code("invalid_arguments", adapter.read_tool, receiver, name, arguments)
            self.assertEqual(paths, [])

    def test_all_read_routes_preserve_payload_and_explicit_limits(self):
        with peer(self.response) as (receiver, paths):
            for name in adapter.TOOLS.keys() - {"sentinel_evidence", "sentinel_hooks", "sentinel_tasks", "sentinel_recovery", "sentinel_fleet"}:
                data = adapter.read_tool(receiver, name, {})
                self.assertEqual(data["receiver"]["epoch"], "fixture-epoch")
                self.assertEqual(data["schema_version"], "1.0.0")
            self.assertIn("/api/v1/history?after=0&limit=100", paths)
            paths.clear()
            adapter.read_tool(receiver, "sentinel_snapshot", {"at": 0})
            self.assertEqual(paths, ["/api/v3/coverage", "/api/v2/snapshot?at=0", "/api/v3/coverage"])
            self.assert_code("endpoint_unavailable", adapter.read_tool, receiver, "sentinel_evidence", {"at": 0})
            self.assertIn("/api/v3/evidence?at=0", paths)

    def test_wrong_identity_rejected_before_data_request(self):
        for field in ("project_id", "namespace"):
            with self.subTest(field=field):
                self.coverage[field] = "other"
                with peer(self.response) as (receiver, paths):
                    self.assert_code("identity_mismatch", adapter.read_tool, receiver, "sentinel_status", {})
                    self.assertEqual(paths, ["/api/v3/coverage"])
                self.coverage[field] = "fixture"

    def test_receiver_restart_retarget_and_version_change_fail_closed(self):
        for field, code in (("receiver_epoch", "receiver_changed"), ("namespace", "identity_mismatch"),
                            ("module_version", "receiver_changed")):
            original = self.coverage[field]

            def changing(handler, path, count):
                if count == 3:
                    self.coverage[field] = "other"
                self.response(handler, path, count)

            with self.subTest(field=field), peer(changing) as (receiver, _):
                self.assert_code(code, adapter.read_tool, receiver, "sentinel_status", {})
            self.coverage[field] = original

    def test_payload_identity_and_intake_epoch_checked(self):
        for name, path, payload, code in (
            ("sentinel_status", "/api/v1/status", {**self.store.status(), "project_id": "other"}, "identity_mismatch"),
            ("sentinel_intake", "/api/v2/intake", {"schema_version": "1.0.0", "epoch": "other", "since_ns": "1", "outcomes": []}, "receiver_changed"),
        ):
            def wrong(handler, route, count):
                if route == path:
                    reply(handler, payload)
                else:
                    self.response(handler, route, count)
            with self.subTest(name=name), peer(wrong) as (receiver, _):
                self.assert_code(code, adapter.read_tool, receiver, name, {})

    def test_json_schema_and_encoding_reject_malformed_responses(self):
        cases = [b'{"x":1,"x":2}', b'{"x":NaN}', b'\xff', b'{', b'[]',
                 json.dumps({**self.coverage, "secret": "DO_NOT_ECHO"}).encode(),
                 json.dumps({**self.coverage, "captured_ns": 1}).encode()]
        for raw in cases:
            with self.subTest(raw=raw[:30]), peer(lambda h, _p, _n: reply(h, raw)) as (receiver, _):
                error = self.assert_code("invalid_response", adapter.read_tool, receiver, "sentinel_status", {})
                self.assertNotIn("DO_NOT_ECHO", str(error.payload()))

    def test_content_types_lengths_compression_and_redirects(self):
        cases = [({"Content-Type": "text/html"}, 200, "invalid_response"),
                 ({"Content-Type": "application/json", "Content-Encoding": "gzip"}, 200, "invalid_response"),
                 ({"Content-Type": "application/json", "Content-Length": "-1"}, 200, "invalid_response"),
                 ({"Content-Type": "application/json", "Content-Length": "3000000"}, 200, "response_too_large"),
                 ({"Location": "http://example.com/private"}, 302, "receiver_rejected"),
                 ({}, 403, "receiver_rejected"), ({}, 404, "endpoint_unavailable"),
                 ({}, 503, "receiver_unavailable"), ({}, 429, "receiver_unavailable")]
        for headers, status, code in cases:
            with self.subTest(headers=headers, status=status), peer(lambda h, _p, _n: reply(h, b'{}', status=status, headers=headers)) as (receiver, paths):
                self.assert_code(code, adapter.read_tool, receiver, "sentinel_status", {})
                self.assertEqual(len(paths), 1)

    def test_body_byte_bound_without_content_length(self):
        raw = b' ' * (adapter.MAX_RESPONSE_BYTES + 1)
        with peer(lambda h, _p, _n: reply(h, raw, headers={"Content-Type": "application/json"})) as (receiver, _):
            self.assert_code("response_too_large", adapter.read_tool, receiver, "sentinel_status", {})

    def test_deadline_covers_slow_headers_not_just_socket_inactivity(self):
        def slow(handler, _path, _count):
            try:
                for value in b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n':
                    handler.wfile.write(bytes([value]))
                    handler.wfile.flush()
                    time.sleep(.03)
            except OSError:
                pass
        start = time.monotonic()
        with peer(slow) as (receiver, _), patch.object(adapter, "CALL_TIMEOUT_SECONDS", .15):
            self.assert_code("deadline_exceeded", adapter.read_tool, receiver, "sentinel_status", {})
        self.assertLess(time.monotonic() - start, 1)

    def test_proxy_environment_ignored(self):
        with peer(self.response) as (receiver, _), patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:1", "ALL_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}):
            self.assertEqual(adapter.read_tool(receiver, "sentinel_status", {})["data"], self.store.status())

    def test_deadline_also_interrupts_slow_response_body(self):
        def slow(handler, _path, _count):
            handler.send_response(200)
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Content-Length", "10000")
            handler.end_headers()
            try:
                for _ in range(30):
                    handler.wfile.write(b' ')
                    handler.wfile.flush()
                    time.sleep(.03)
            except OSError:
                pass
        start = time.monotonic()
        with peer(slow) as (receiver, _), patch.object(adapter, "CALL_TIMEOUT_SECONDS", .15):
            self.assert_code("deadline_exceeded", adapter.read_tool, receiver, "sentinel_status", {})
        self.assertLess(time.monotonic() - start, 1)

    def test_transient_failure_recovers_only_on_another_explicit_call(self):
        def transient(handler, path, count):
            if count == 1:
                reply(handler, {"error": "journal unavailable"}, status=503)
            else:
                self.response(handler, path, count)
        with peer(transient) as (receiver, paths):
            error = self.assert_code("receiver_unavailable", adapter.read_tool, receiver, "sentinel_status", {})
            self.assertTrue(error.payload()["retryable"])
            self.assertEqual(len(paths), 1)
            self.assertEqual(adapter.read_tool(receiver, "sentinel_status", {})["data"], self.store.status())
            self.assertEqual(len(paths), 4)

    def test_fresh_stale_replay_and_pagination_remain_distinct(self):
        from tools.build_api_explorer import synthetic_examples
        examples = synthetic_examples(self.coverage["module_version"])
        for state in ("fresh", "stale", "replay"):
            snapshot = examples["replays"]["0"]["/api/v2/snapshot"] if state == "replay" else examples[state]["/api/v2/snapshot"]

            def projections(handler, path, count):
                if path.startswith("/api/v2/snapshot"):
                    reply(handler, snapshot)
                else:
                    self.response(handler, path, count)

            with self.subTest(state=state), peer(projections) as (receiver, _):
                result = adapter.read_tool(receiver, "sentinel_snapshot", {"at": 0} if state == "replay" else {})
                self.assertEqual(result["data"], snapshot)
                self.assertEqual(result["data"]["observation"]["history_completeness"], "unknown")
                self.assertFalse(result["data"]["observation"]["communication_available"])
        self.assertEqual(examples["fresh"]["/api/v2/snapshot"]["native"]["state"], "fresh")
        self.assertEqual(examples["stale"]["/api/v2/snapshot"]["native"]["state"], "stale")

    def test_optional_source_evidence_and_independent_replay_preserved(self):
        from tools.evidence_sources import EvidenceStore
        from test_evidence_sources import CONFIG, github_payload
        config = copy.deepcopy(CONFIG)
        config["project_id"] = "fixture"
        config["sources"]["github"]["config"]["project_id"] = "fixture"
        clock = [1_000_000_000_000]
        evidence = EvidenceStore(self.folder / "fixture.sqlite", config, "fixture", now_ns=lambda: clock[0])
        sample = github_payload(clock[0], cfg=config["sources"]["github"]["config"])
        evidence.record("github", evidence.selections["github"], sample)
        self.store.evidence = evidence
        self.coverage = self.store.coverage("fixture-epoch", self.coverage["module_version"])
        revision = evidence.snapshot()["cursor"]
        self.assertNotEqual(revision, self.store.status()["cursor"])
        from urllib.parse import parse_qs, urlsplit

        def projections(handler, path, count):
            if path.startswith("/api/v3/evidence"):
                query = parse_qs(urlsplit(path).query)
                reply(handler, evidence.snapshot(int(query["at"][0]) if "at" in query else None))
            else:
                self.response(handler, path, count)

        with peer(projections) as (receiver, paths):
            for args in ({}, {"at": 0}, {"at": revision}):
                result = adapter.read_tool(receiver, "sentinel_evidence", args)
                self.assertEqual(result["data"], evidence.snapshot(args.get("at")))
                self.assertEqual(result["data"]["mode"], "replay" if args else "current")
            clock[0] += 181 * 10**9
            result = adapter.read_tool(receiver, "sentinel_evidence", {})
            self.assertEqual(result["data"]["sources"]["github"]["state"], "stale")
            self.assertIsNone(result["data"]["sources"]["desktop"])
            self.assertIn(f"/api/v3/evidence?at={revision}", paths)

    def test_sdk_tools_resources_and_fixed_errors(self):
        async def check(receiver):
            async with Client(create_server(receiver)) as client:
                listing = await client.list_tools()
                self.assertEqual({t.name for t in listing.tools}, set(adapter.TOOLS))
                self.assertTrue(all(t.annotations.read_only_hint and not t.annotations.destructive_hint for t in listing.tools))
                result = await client.call_tool("sentinel_status", {})
                self.assertFalse(result.is_error)
                self.assertEqual(result.structured_content["data"], self.store.status())
                for name, args, code in (("sentinel_status", {"extra": True}, "invalid_arguments"), ("no-such-tool", {}, "unknown_tool")):
                    result = await client.call_tool(name, args)
                    self.assertTrue(result.is_error)
                    self.assertEqual(result.structured_content["code"], code)
                resources = await client.list_resources()
                self.assertIn("sentinel://semantics", [str(r.uri) for r in resources.resources])
                semantics = await client.read_resource("sentinel://semantics")
                self.assertIn("untrusted data", semantics.contents[0].text)
                contract = await client.read_resource("sentinel://contracts/coverage-v3.schema.json")
                self.assertEqual(json.loads(contract.contents[0].text), adapter.contract_schema("coverage-v3.schema.json"))
                with self.assertRaises(MCPError) as missing:
                    await client.read_resource("file:///etc/passwd")
                self.assertEqual(missing.exception.code, -32002)
                self.assertEqual(missing.exception.message, "Resource not found")
        with peer(self.response) as (receiver, _):
            anyio.run(check, receiver)

    def test_concurrency_rejects_excess_without_waiting_queue(self):
        entered = threading.Event()
        release = threading.Event()
        counter = [0]
        lock = threading.Lock()

        def blocked(*_args):
            with lock:
                counter[0] += 1
                if counter[0] == 4:
                    entered.set()
            release.wait(2)
            return {"schema_version": "1.0.0", "receiver": {"project_id": "fixture", "namespace": "fixture",
                    "epoch": "fixture-epoch", "module_version": self.coverage["module_version"]}, "data": self.store.status()}

        async def check(receiver):
            async with Client(create_server(receiver)) as client:
                async with anyio.create_task_group() as tasks:
                    for _ in range(4):
                        tasks.start_soon(client.call_tool, "sentinel_status", {})
                    await anyio.to_thread.run_sync(entered.wait, 1)
                    self.assertTrue(entered.is_set())
                    try:
                        result = await client.call_tool("sentinel_status", {})
                        self.assertEqual(result.structured_content["code"], "busy")
                        self.assertEqual(counter[0], 4)
                    finally:
                        release.set()
        with peer(self.response) as (receiver, _), patch.object(adapter, "read_tool", blocked):
            anyio.run(check, receiver)

    def test_real_stdio_current_and_legacy_negotiation(self):
        async def check(receiver):
            params = StdioServerParameters(command=sys.executable, args=["-m", "tools.mcp_server", "--url",
                f"http://127.0.0.1:{receiver.port}", "--project", "fixture", "--namespace", "fixture"], cwd=str(ROOT))
            for mode in ("auto", "legacy"):
                async with Client(params, mode=mode, read_timeout_seconds=10) as client:
                    self.assertEqual(len((await client.list_tools()).tools), len(adapter.TOOLS))
                    result = await client.call_tool("sentinel_coverage", {})
                    self.assertFalse(result.is_error)
                    self.assertEqual(result.structured_content["data"], self.coverage)
                    self.assertIn("untrusted data", (await client.read_resource("sentinel://semantics")).contents[0].text)
        with peer(self.response) as (receiver, _):
            anyio.run(check, receiver)

    def test_real_receiver_projects_and_optional_absence(self):
        config = self.folder / "receiver.json"
        config.write_text(json.dumps(CFG))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with (self.folder / "receiver.log").open("w") as log:
            process = subprocess.Popen([sys.executable, str(ROOT / "tools/sentinel.py"), "serve", "--config", str(config),
                "--db", str(self.folder / "real.sqlite"), "--port", str(port)], stdout=log, stderr=log)
            receiver = adapter.Receiver.from_url(f"http://127.0.0.1:{port}", "fixture", "fixture")
            try:
                until = time.monotonic() + 8
                while True:
                    try:
                        adapter.read_tool(receiver, "sentinel_coverage", {})
                        break
                    except adapter.AdapterError:
                        if time.monotonic() >= until or process.poll() is not None:
                            self.fail("Isolated receiver did not become ready")
                        time.sleep(.02)
                for name in adapter.TOOLS.keys() - {"sentinel_evidence", "sentinel_hooks", "sentinel_tasks", "sentinel_recovery", "sentinel_fleet"}:
                    result = adapter.read_tool(receiver, name, {})
                    self.assertEqual(result["receiver"]["project_id"], "fixture")
                self.assert_code("endpoint_unavailable", adapter.read_tool, receiver, "sentinel_evidence", {})
                other = adapter.Receiver.from_url(f"http://127.0.0.1:{port}", "other", "fixture")
                self.assert_code("identity_mismatch", adapter.read_tool, other, "sentinel_roster", {})
            finally:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
