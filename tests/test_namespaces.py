"""Adversarial two-project checks for the explicit shared namespace receiver."""
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import namespaces


def config(namespace, project, title):
    return {"version": "1.1.0", "project_id": project, "title": title,
            "namespace": namespace, "ttl_seconds": 90, "bindings": {},
            "roster": [{"seat": "team.lead", "team": "team", "runtime": "codex"}]}


def registry(display_a="Alpha", display_b="Beta"):
    return {"version": "1.0.0", "namespaces": [
        {"id": "alpha", "display_name": display_a, "config": config("alpha", "project-alpha", "Alpha")},
        {"id": "beta", "display_name": display_b, "config": config("beta", "project-beta", "Beta")},
    ]}


def fetch(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    try:
        response = urllib.request.urlopen(request, timeout=3)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read()
        return response.status, response.headers, raw


def post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                  headers={"Content-Type": "application/json"})
    try:
        response = urllib.request.urlopen(request, timeout=3)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.read()


def metric_payload(namespace):
    attrs = lambda values: [{"key": key, "value": {"stringValue": value}} for key, value in values.items()]
    return {"resourceMetrics": [{"resource": {"attributes": attrs({
        "service.name": "openrig-telemetry-exporter", "openrig.source.namespace": namespace,
        "service.instance.id": "shared-exporter"})}, "scopeMetrics": [{
        "scope": {"name": "openrig.telemetry.metrics", "version": "1"}, "metrics": [{
            "name": "openrig.seat.presence", "gauge": {"dataPoints": [{"timeUnixNano": "1", "asInt": "1",
                "attributes": attrs({"openrig.seat.node_id": "same-node", "openrig.seat.status": "running",
                                      "openrig.seat.runtime": "codex"})}]}}]}]}]}


@contextmanager
def receiver(folder):
    source = folder / "registry.json"
    source.write_text(json.dumps(registry()))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-B", str(ROOT / "tools/sentinel.py"), "serve-namespaces",
               "--registry", str(source), "--data-dir", str(folder / "state"), "--port", str(port)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(process.communicate()[1].decode())
            try:
                if fetch(base + "/api/v1/namespaces")[0] == 200:
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(0.02)
        else:
            raise AssertionError("namespace fixture receiver startup timed out")
        yield base
    finally:
        process.terminate()
        process.communicate(timeout=5)


class NamespaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sentinel-namespaces-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_registry_requires_two_unique_explicit_project_bindings(self):
        value = namespaces.validate_registry(registry())
        self.assertEqual([x["id"] for x in value["namespaces"]], ["alpha", "beta"])
        for changed in (
            {"version": "1.0.0", "namespaces": registry()["namespaces"][:1]},
            {"version": "1.0.0", "namespaces": [registry()["namespaces"][0], registry()["namespaces"][0]]},
            {"version": "1.0.0", "namespaces": [registry()["namespaces"][0],
             {"id": "beta", "display_name": "Beta", "config": config("beta", "project-alpha", "Beta")}]}):
            with self.subTest(changed=changed):
                with self.assertRaises(ValueError): namespaces.validate_registry(changed)

    def test_display_rename_restart_keeps_journal_identity(self):
        first = namespaces.Registry(self.root / "state", registry())
        alpha = first.store("alpha")
        alpha.ingest([{ "kind": "metric", "namespace": "alpha", "instance": "same-exporter",
                        "observed_ns": "1", "name": "openrig.seat.presence", "value": "1",
                        "data": {"node_id": "same-node", "label": "running", "runtime": "codex"}}])
        second = namespaces.Registry(self.root / "state", registry("Renamed Alpha", "Beta"))
        self.assertEqual(second.describe()["namespaces"][0]["display_name"], "Renamed Alpha")
        self.assertEqual(second.store("alpha").history(0, 10)["rows"][0]["namespace"], "alpha")
        self.assertEqual(second.store("alpha").status()["project_id"], "project-alpha")

    def test_overlapping_upstream_ids_are_physically_and_logically_isolated(self):
        value = namespaces.Registry(self.root / "state", registry())
        for namespace in ("alpha", "beta"):
            value.store(namespace).ingest([{ "kind": "metric", "namespace": namespace, "instance": "same-exporter",
                "observed_ns": "1", "name": "openrig.seat.presence", "value": "1",
                "data": {"node_id": "same-node", "label": "running", "runtime": "codex"}}])
        alpha, beta = value.store("alpha"), value.store("beta")
        self.assertNotEqual(alpha.path, beta.path)
        self.assertEqual([row["namespace"] for row in alpha.history(0, 10)["rows"]], ["alpha"])
        self.assertEqual([row["namespace"] for row in beta.history(0, 10)["rows"]], ["beta"])
        self.assertEqual(alpha.snapshot()["seats"][0]["node_id"], beta.snapshot()["seats"][0]["node_id"])

    def test_strict_http_namespace_selection_and_sse_identity(self):
        with receiver(self.root) as base:
            status, _, raw = fetch(base + "/api/v1/namespaces")
            self.assertEqual(status, 200)
            self.assertEqual([row["id"] for row in json.loads(raw)["namespaces"]], ["alpha", "beta"])
            self.assertEqual(json.loads(fetch(base + "/api/v1/namespaces/alpha/status")[2])["namespace"], "alpha")
            self.assertEqual(json.loads(fetch(base + "/api/v1/namespaces/beta/status")[2])["namespace"], "beta")
            for path in ("/api/v1/status", "/api/v1/namespaces/unknown/status",
                         "/api/v1/namespaces/alpha%2fbeta/status", "/api/v1/namespaces/alpha/status/extra",
                         "/api/v1/namespaces/alpha/history?namespace=beta"):
                with self.subTest(path=path):
                    self.assertIn(fetch(base + path)[0], {400, 404})
            status, headers, raw = fetch(base + "/api/v1/namespaces/alpha/events")
            self.assertEqual((status, headers.get_content_type()), (200, "text/event-stream"))
            self.assertIn(b'"namespace":"alpha"', raw)
            self.assertNotIn(b'"namespace":"beta"', raw)
            self.assertEqual(fetch(base + "/api/v1/namespaces/alpha/status", {"Origin": "https://foreign.example"})[0], 403)

    def test_shared_ui_allows_component_style_attributes_but_not_inline_code(self):
        with receiver(self.root) as base:
            for path in ("/", "/assets/sentinel-elements.js", "/assets/sentinel.css", "/assets/task-view.js", "/assets/fleet-view.js"):
                with self.subTest(path=path):
                    status, headers, _ = fetch(base + path)
                    self.assertEqual(status, 200)
                    directives = {}
                    for directive in headers["Content-Security-Policy"].split(";"):
                        name, *sources = directive.split()
                        self.assertNotIn(name, directives)
                        directives[name] = sources
                    # Components set activity widths, roster colors and opacity
                    # through style attributes; inline blocks/scripts stay blocked.
                    self.assertEqual(directives.get("style-src-attr"), ["'unsafe-inline'"])
                    for directive in ("default-src", "script-src", "style-src", "connect-src"):
                        self.assertEqual(directives[directive], ["'self'"])
                    for directive, fallback in (("script-src-elem", "script-src"),
                                                ("script-src-attr", "script-src"),
                                                ("style-src-elem", "style-src")):
                        self.assertEqual(directives.get(directive, directives[fallback]), ["'self'"])
                    self.assertEqual(directives["img-src"], ["'self'", "data:"])
                    self.assertEqual(directives["frame-ancestors"], ["'none'"])
                    self.assertEqual(headers["X-Frame-Options"], "DENY")
                    self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
            _, headers, _ = fetch(base + "/api/v1/namespaces")
            self.assertEqual(headers["Content-Security-Policy"], "default-src 'none'")

    def test_ingest_requires_the_target_namespace_identity(self):
        with receiver(self.root) as base:
            for prefix in ("/namespaces/alpha/v1", "/v1/namespaces/alpha"):
                self.assertEqual(post(base + prefix + "/metrics", metric_payload("alpha"))[0], 200)
            self.assertEqual(json.loads(fetch(base + "/api/v1/namespaces/alpha/status")[2])["record_count"], 1)
            self.assertEqual(json.loads(fetch(base + "/api/v1/namespaces/beta/status")[2])["record_count"], 0)
            for prefix in ("/namespaces/beta/v1", "/v1/namespaces/beta"):
                self.assertEqual(post(base + prefix + "/metrics", metric_payload("alpha"))[0], 400)
            self.assertEqual(json.loads(fetch(base + "/api/v1/namespaces/beta/status")[2])["record_count"], 0)

    def test_exporter_signal_routes_reject_ambiguous_paths(self):
        for namespace in ("alpha", "beta"):
            for signal in ("logs", "metrics"):
                self.assertEqual(namespaces._ingest_route(f"/namespaces/{namespace}/v1/{signal}"), (namespace, signal))
                self.assertEqual(namespaces._ingest_route(f"/v1/namespaces/{namespace}/{signal}"), (namespace, signal))
        for path in ("/v1/logs", "/namespaces/alpha/v1/traces", "/namespaces/alpha/v1/logs/extra",
                     "/namespaces/alpha%2fbeta/v1/logs", "/namespaces/%61lpha/v1/logs",
                     "/namespaces/alpha/v1/logs?namespace=beta", "/namespaces/alpha/v1/logs#beta",
                     "/namespaces//v1/logs", "/namespaces/../v1/logs"):
            with self.subTest(path=path):
                self.assertIsNone(namespaces._ingest_route(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
