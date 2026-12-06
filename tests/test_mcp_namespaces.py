"""Startup-bound MCP routing and the shared receiver's current contract limits.

Real shared-server checks cover five supported projections and fixed refusals
for unconfigured evidence/hooks. A contract peer exercises restart and malformed responses.
"""
from contextlib import contextmanager
from dataclasses import FrozenInstanceError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None
if HAS_JSONSCHEMA:
    from tools import mcp_adapter as adapter
from tools import namespaces
from test_namespaces import fetch, metric_payload, post, receiver as shared_server, registry


def reply(handler, payload, status=200):
    raw = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    try:
        handler.wfile.write(raw)
    except (BrokenPipeError, ConnectionResetError):
        pass


@contextmanager
def contract_peer(respond):
    """Synthetic namespace contract peer; never substitutes for real-server tests."""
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
        yield f"http://127.0.0.1:{server.server_port}", paths
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@unittest.skipUnless(HAS_JSONSCHEMA, "Install the optional [mcp] extra for MCP adapter tests")
class NamespaceMCPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sentinel-mcp-namespaces-")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.registry = namespaces.Registry(self.folder / "journals", registry())
        self.version = json.loads((ROOT / "module.json").read_text())["version"]
        self.epoch = "namespace-fixture-epoch"

    def bound(self, url, namespace="alpha", project=None, mode="shared"):
        return adapter.Receiver.from_url(url, project or f"project-{namespace}", namespace, mode=mode)

    def assert_code(self, code, receiver, name="sentinel_status", arguments=None):
        with self.assertRaises(adapter.AdapterError) as error:
            adapter.read_tool(receiver, name, arguments or {})
        self.assertEqual(error.exception.code, code)
        self.assertEqual(error.exception.payload(), {
            "code": code, "message": adapter.ERRORS[code][0], "retryable": adapter.ERRORS[code][1]})

    def response(self, handler, path, _count):
        parsed = urlsplit(path)
        parts = parsed.path.split("/")
        if len(parts) != 6 or parts[1] != "api" or parts[3] != "namespaces":
            return reply(handler, {"error": "unavailable"}, 404)
        _, _, version, _, namespace, resource = parts
        if namespace not in self.registry.stores:
            return reply(handler, {"error": "unavailable"}, 404)
        store = self.registry.store(namespace)
        query = parse_qs(parsed.query)
        if (version, resource) == ("v3", "coverage"):
            payload = store.coverage(self.epoch, self.version)
        elif (version, resource) == ("v1", "status"):
            payload = store.status()
        elif (version, resource) == ("v1", "roster"):
            payload = store.config["roster"]
        elif (version, resource) == ("v1", "history"):
            payload = store.history(int(query["after"][0]), int(query["limit"][0]))
        elif (version, resource) == ("v2", "snapshot"):
            payload = store.snapshot_v2(int(query["at"][0]) if "at" in query else None)
        elif (version, resource) == ("v2", "intake"):
            payload = {"schema_version": "1.0.0", "epoch": self.epoch, "since_ns": "1", "outcomes": []}
        else:
            return reply(handler, {"error": "unavailable"}, 404)
        reply(handler, payload)

    def ingest(self, namespace, observed_ns):
        self.registry.store(namespace).ingest([{
            "kind": "metric", "namespace": namespace, "instance": "shared-exporter",
            "observed_ns": str(observed_ns), "name": "openrig.seat.presence", "value": "1",
            "data": {"node_id": "same-node", "label": "running", "runtime": "codex"}}])

    def test_legacy_constructor_and_paths_are_preserved(self):
        receiver = adapter.Receiver.from_url("http://127.0.0.1:8766", "project-alpha", "Mixed.Case:legacy_1")
        self.assertEqual(receiver, adapter.Receiver(8766, "project-alpha", "Mixed.Case:legacy_1"))
        self.assertEqual(receiver.mode, "legacy")
        for tool in adapter.TOOLS.values():
            self.assertEqual(tool.receiver_path(receiver), tool.path)

    def test_shared_mode_requires_exact_safe_id_and_immutable_binding(self):
        for namespace in ("", "Alpha", "alpha_beta", "alpha.beta", "alpha:beta", "../alpha", ".", "..",
                          "alpha/beta", "alpha%2fbeta", "%61lpha", "alpha%252fbeta", "alpha?x=1",
                          "alpha#fragment", "alpha\\beta", "alpha\n", "alpha ", "a" * 64, "αlpha"):
            with self.subTest(namespace=namespace), self.assertRaises(ValueError):
                self.bound("http://127.0.0.1:8766", namespace, project="project-alpha")
        for mode in ("auto", "SHARED", "namespace", "", None):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.bound("http://127.0.0.1:8766", mode=mode)
        receiver = self.bound("http://127.0.0.1:8766", "a" * 63, project="project-alpha")
        for field, value in (("namespace", "beta"), ("project_id", "project-beta"), ("mode", "legacy"), ("port", 1)):
            with self.subTest(field=field), self.assertRaises(FrozenInstanceError):
                setattr(receiver, field, value)
        with self.assertRaises(ValueError):
            adapter.Receiver(8766, "project-alpha", "../beta", "shared")

    def test_call_arguments_cannot_override_startup_binding_or_mode(self):
        with contract_peer(self.response) as (url, paths):
            receiver = self.bound(url)
            for name in adapter.TOOLS:
                for field, value in (("namespace", "beta"), ("project_id", "project-beta"),
                                     ("url", url), ("mode", "legacy"), ("path", "/api/v1/status")):
                    with self.subTest(name=name, field=field):
                        self.assert_code("invalid_arguments", receiver, name, {field: value})
            self.assertEqual(paths, [])

    def test_shared_paths_keep_contract_versions(self):
        expected = {"sentinel_status": "v1/status", "sentinel_roster": "v1/roster",
                    "sentinel_snapshot": "v2/snapshot", "sentinel_history": "v1/history",
                    "sentinel_intake": "v2/intake", "sentinel_coverage": "v3/coverage",
                    "sentinel_evidence": "v3/evidence", "sentinel_hooks": "v3/hooks", "sentinel_tasks": "v4/tasks", "sentinel_recovery":"v4/recovery", "sentinel_fleet":"v4/fleet"}
        with contract_peer(self.response) as (url, paths):
            receiver = self.bound(url)
            for name, suffix in expected.items():
                version, resource = suffix.split("/")
                path = f"/api/{version}/namespaces/alpha/{resource}"
                self.assertEqual(adapter.TOOLS[name].receiver_path(receiver), path)
                if name in {"sentinel_evidence", "sentinel_hooks", "sentinel_tasks", "sentinel_recovery", "sentinel_fleet"}:
                    arguments = {"at": 7} if name in {"sentinel_evidence","sentinel_tasks","sentinel_recovery","sentinel_fleet"} else {"limit": 7}
                    self.assert_code("endpoint_unavailable", receiver, name, arguments)
                    self.assertEqual(paths[-1], path + ("?at=7" if name in {"sentinel_evidence","sentinel_tasks","sentinel_recovery","sentinel_fleet"} else "?limit=7"))
                else:
                    result = adapter.read_tool(receiver, name, {"at": 0} if name == "sentinel_snapshot" else {})
                    self.assertEqual(result["receiver"], {"project_id": "project-alpha", "namespace": "alpha",
                                                        "epoch": self.epoch, "module_version": self.version})
            self.assertIn("/api/v2/namespaces/alpha/snapshot?at=0", paths)
            self.assertNotIn("/api/v1/namespaces/alpha/snapshot?at=0", paths)
            self.assertIn("/api/v1/namespaces/alpha/history?after=0&limit=100", paths)
            self.assertTrue(all("/namespaces/alpha/" in path for path in paths))

    def test_synthetic_contract_histories_and_cursors_remain_independent(self):
        self.ingest("alpha", 1)
        self.ingest("alpha", 2)
        self.ingest("beta", 1)
        with contract_peer(self.response) as (url, _paths):
            alpha, beta = self.bound(url), self.bound(url, "beta")
            first = adapter.read_tool(alpha, "sentinel_history", {"after": 0, "limit": 1})["data"]
            self.assertTrue(first["has_more"])
            self.assertEqual(first["next_cursor"], 1)
            self.assertEqual([row["namespace"] for row in first["rows"]], ["alpha"])
            other = adapter.read_tool(beta, "sentinel_history", {})["data"]
            self.assertFalse(other["has_more"])
            self.assertEqual(other["next_cursor"], 1)
            self.assertEqual([row["namespace"] for row in other["rows"]], ["beta"])
            second = adapter.read_tool(alpha, "sentinel_history", {"after": first["next_cursor"], "limit": 1})["data"]
            self.assertEqual(second["next_cursor"], 2)
            self.assertEqual([row["namespace"] for row in second["rows"]], ["alpha"])
            self.assertEqual(adapter.read_tool(beta, "sentinel_history", {"after": 1})["data"]["rows"], [])

    def test_wrong_project_fails_before_any_data_read(self):
        with contract_peer(self.response) as (url, paths):
            self.assert_code("identity_mismatch", self.bound(url, project="project-beta"))
            self.assertEqual(paths, ["/api/v3/namespaces/alpha/coverage"])

    def test_wrong_namespace_payload_is_not_accepted(self):
        def wrong(handler, path, count):
            if path.endswith("/history?after=0&limit=100"):
                reply(handler, self.registry.store("beta").history(0, 100))
            else:
                self.response(handler, path, count)
        self.ingest("beta", 1)
        with contract_peer(wrong) as (url, _paths):
            self.assert_code("identity_mismatch", self.bound(url), "sentinel_history")

    def test_postflight_still_detects_restart_retarget_and_version_change(self):
        for field, value, code in (("receiver_epoch", "changed", "receiver_changed"),
                                   ("module_version", "changed", "receiver_changed"),
                                   ("namespace", "beta", "identity_mismatch"),
                                   ("project_id", "project-beta", "identity_mismatch")):
            def changed(handler, path, count):
                if count == 3:
                    payload = self.registry.store("alpha").coverage(self.epoch, self.version)
                    payload[field] = value
                    reply(handler, payload)
                else:
                    self.response(handler, path, count)
            with self.subTest(field=field), contract_peer(changed) as (url, paths):
                self.assert_code(code, self.bound(url))
                self.assertEqual(len(paths), 3)

    def test_malformed_coverage_and_deadline_remain_fail_closed(self):
        with contract_peer(lambda h, _p, _c: reply(h, {"namespace": "alpha"})) as (url, _paths):
            self.assert_code("invalid_response", self.bound(url))
        payload = self.registry.store("alpha").coverage(self.epoch, self.version)
        def slow(handler, _path, _count):
            time.sleep(.15)
            reply(handler, payload)
        with contract_peer(slow) as (url, paths), patch.object(adapter, "CALL_TIMEOUT_SECONDS", .03):
            self.assert_code("deadline_exceeded", self.bound(url))
            self.assertEqual(paths, ["/api/v3/namespaces/alpha/coverage"])

    def test_wrong_mode_never_discovers_or_falls_back(self):
        with contract_peer(self.response) as (url, paths):
            self.assert_code("endpoint_unavailable", self.bound(url, mode="legacy"))
            self.assertEqual(paths, ["/api/v3/coverage"])
        def legacy_only(handler, path, count):
            if path == "/api/v3/coverage":
                reply(handler, self.registry.store("alpha").coverage(self.epoch, self.version))
            else:
                reply(handler, {"error": "unavailable"}, 404)
        with contract_peer(legacy_only) as (url, paths):
            self.assert_code("endpoint_unavailable", self.bound(url))
            self.assertEqual(paths, ["/api/v3/namespaces/alpha/coverage"])

    def test_real_shared_server_supported_projections_keep_identity_and_versions(self):
        with shared_server(self.folder) as url:
            for namespace in ("alpha", "beta"):
                receiver = self.bound(url, namespace)
                coverage = adapter.read_tool(receiver, "sentinel_coverage", {})
                self.assertEqual(coverage["receiver"], {
                    "project_id": f"project-{namespace}", "namespace": namespace,
                    "epoch": coverage["data"]["receiver_epoch"], "module_version": self.version})
                for name in ("sentinel_status", "sentinel_roster", "sentinel_snapshot", "sentinel_history", "sentinel_intake"):
                    with self.subTest(namespace=namespace, name=name):
                        result = adapter.read_tool(receiver, name, {})
                        self.assertEqual(result["receiver"], coverage["receiver"])
                        adapter.validate_payload("mcp-read.schema.json", result)
                status = adapter.read_tool(receiver, "sentinel_status", {})["data"]
                self.assertEqual((status["project_id"], status["namespace"]), (f"project-{namespace}", namespace))
                snapshot = adapter.read_tool(receiver, "sentinel_snapshot", {"at": 0})["data"]
                self.assertEqual(snapshot["schema_version"], "2.0.0")
                self.assertEqual(snapshot["observation"]["mode"], "replay")
                self.assertEqual(snapshot["observation"]["cursor"], 0)

    def test_real_shared_server_wrong_binding_mode_and_unknown_namespace_fail_closed(self):
        with shared_server(self.folder) as url:
            for namespace in ("alpha", "beta"):
                receiver = self.bound(url, namespace, mode="legacy")
                for name in adapter.TOOLS:
                    with self.subTest(namespace=namespace, name=name), patch.object(
                            adapter, "get_json", wraps=adapter.get_json) as get:
                        self.assert_code("endpoint_unavailable", receiver, name)
                        self.assertEqual(get.call_count, 1)
                        self.assertEqual(get.call_args.args[1], "/api/v3/coverage")
            with patch.object(adapter, "get_json", wraps=adapter.get_json) as get:
                self.assert_code("identity_mismatch", self.bound(url, project="project-beta"))
                self.assertEqual(get.call_count, 1)
            self.assert_code("endpoint_unavailable", self.bound(url, "missing"))

    def test_real_shared_server_unsupported_endpoints_are_not_fabricated(self):
        with shared_server(self.folder) as url:
            for namespace in ("alpha", "beta"):
                receiver = self.bound(url, namespace)
                for name, path in (("sentinel_hooks", "v3/hooks"), ("sentinel_evidence", "v3/evidence")):
                    with self.subTest(namespace=namespace, name=name), patch.object(
                            adapter, "get_json", wraps=adapter.get_json) as get:
                        self.assert_code("endpoint_unavailable", receiver, name)
                        version, resource = path.split("/")
                        self.assertEqual([call.args[1] for call in get.call_args_list], [
                            f"/api/v3/namespaces/{namespace}/coverage",
                            f"/api/{version}/namespaces/{namespace}/{resource}"])

    def test_real_shared_server_history_cursors_and_namespaces_are_independent(self):
        with shared_server(self.folder) as url:
            for namespace, stamp in (("alpha", "1"), ("alpha", "2"), ("beta", "1")):
                payload = metric_payload(namespace)
                payload["resourceMetrics"][0]["scopeMetrics"][0]["metrics"][0]["gauge"]["dataPoints"][0]["timeUnixNano"] = stamp
                self.assertEqual(post(url + f"/v1/namespaces/{namespace}/metrics", payload)[0], 200)
            def history(namespace, after=0, limit=100):
                status, _, raw = fetch(url + f"/api/v1/namespaces/{namespace}/history?after={after}&limit={limit}")
                self.assertEqual(status, 200)
                result = json.loads(raw)
                adapter.validate_payload("history.schema.json", result)
                mcp = adapter.read_tool(self.bound(url, namespace), "sentinel_history", {"after": after, "limit": limit})
                self.assertEqual(mcp["data"], result)
                return result
            first = history("alpha", limit=1)
            self.assertEqual((first["next_cursor"], first["has_more"]), (1, True))
            self.assertEqual([row["namespace"] for row in first["rows"]], ["alpha"])
            second = history("alpha", after=first["next_cursor"])
            self.assertEqual((second["next_cursor"], second["has_more"]), (2, False))
            self.assertEqual([row["namespace"] for row in second["rows"]], ["alpha"])
            other = history("beta")
            self.assertEqual((other["next_cursor"], other["has_more"]), (1, False))
            self.assertEqual([row["namespace"] for row in other["rows"]], ["beta"])
            self.assertEqual(history("beta", after=1)["rows"], [])
            for namespace in ("alpha%2fbeta", "%61lpha", "alpha%252fbeta", "..", "../alpha"):
                self.assertEqual(fetch(url + f"/api/v1/namespaces/{namespace}/history")[0], 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
