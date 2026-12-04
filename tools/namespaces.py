"""Explicit, local-only multi-namespace Sentinel receiver.

This is the 0.8.0a0 vertical slice.  A registry is supplied by the operator;
there is no discovery, default namespace, or project selection inferred from a
request.  Each registered namespace owns a separate Sentinel journal.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from . import native_evidence, sentinel
except ImportError:  # pragma: no cover - direct script execution
    import native_evidence, sentinel

ROOT = Path(__file__).resolve().parents[1]

REGISTRY_VERSION = "1.0.0"
IDENTIFIER = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
READ_RESOURCES = {
    "v1": {name: name for name in ("status", "roster", "snapshot", "history", "events")},
    "v2": {"snapshot": "snapshot-v2"},
    "v3": {"coverage": "coverage", "binding-state": "binding-state"},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def validate_registry(value):
    """Validate a closed registry before opening any journals or socket."""
    if not isinstance(value, dict) or set(value) != {"version", "namespaces"}:
        raise ValueError("invalid namespace registry")
    if value["version"] != REGISTRY_VERSION or not isinstance(value["namespaces"], list):
        raise ValueError("unsupported namespace registry")
    if not 2 <= len(value["namespaces"]) <= 8:
        raise ValueError("registry requires 2–8 explicit namespaces")
    seen_ids, seen_projects = set(), set()
    result = []
    for item in value["namespaces"]:
        if not isinstance(item, dict) or set(item) != {"id", "display_name", "config"}:
            raise ValueError("invalid namespace entry")
        namespace = item["id"]
        if not isinstance(namespace, str) or not IDENTIFIER.fullmatch(namespace):
            raise ValueError("invalid namespace identifier")
        display = item["display_name"]
        if not isinstance(display, str) or not 1 <= len(display.strip()) <= 80:
            raise ValueError("invalid namespace display name")
        config = sentinel.validate_config(item["config"])
        if namespace != config["namespace"]:
            raise ValueError("namespace identifier must equal the configured exporter namespace")
        if namespace in seen_ids or config["project_id"] in seen_projects:
            raise ValueError("duplicate namespace or project binding")
        seen_ids.add(namespace)
        seen_projects.add(config["project_id"])
        result.append({"id": namespace, "display_name": display.strip(), "config": config})
    return {"version": REGISTRY_VERSION, "namespaces": result}


def load_registry(path: Path):
    return validate_registry(json.loads(path.read_text(), object_pairs_hook=native_evidence.strict_object))


class Registry:
    """Stable namespace metadata plus independently durable per-namespace stores."""
    def __init__(self, directory: Path, registry):
        self.directory = directory
        self.registry = validate_registry(registry)
        directory.mkdir(parents=True, exist_ok=True)
        self.stores = {}
        self.entries = {}
        for entry in self.registry["namespaces"]:
            namespace = entry["id"]
            journal = directory / "journals" / f"{namespace}.sqlite"
            journal.parent.mkdir(parents=True, exist_ok=True)
            self.stores[namespace] = sentinel.Store(journal, entry["config"])
            self.entries[namespace] = {
                "id": namespace,
                "display_name": entry["display_name"],
                "project_id": entry["config"]["project_id"],
                "config_digest": digest(entry["config"]),
            }

    def describe(self):
        for store in self.stores.values():
            store.check_generation()
        return {"schema_version": REGISTRY_VERSION, "namespaces": [self.entries[key] for key in sorted(self.entries)]}

    def store(self, namespace):
        if not isinstance(namespace, str) or namespace not in self.stores:
            raise KeyError("unknown namespace")
        return self.stores[namespace]


def _route(path):
    """Return (namespace, resource), rejecting encoded separators and extra paths."""
    parsed = urlsplit(path)
    raw = parsed.path.split("/")
    if (len(raw) != 6 or raw[:2] != ["", "api"] or raw[3] != "namespaces"
            or raw[2] not in READ_RESOURCES):
        return None
    encoded_namespace = raw[4]
    namespace = unquote(encoded_namespace)
    if encoded_namespace != namespace or not IDENTIFIER.fullmatch(namespace):
        return None
    resource = READ_RESOURCES[raw[2]].get(raw[5])
    if resource is None:
        return None
    return namespace, resource


def _ingest_route(path):
    """Keep OTLP's /v1/<signal> suffix while accepting the original slice route."""
    parsed = urlsplit(path)
    parts = parsed.path.split("/")
    if parsed.query or parsed.fragment or len(parts) != 5:
        return None
    if parts[:2] == ["", "namespaces"] and parts[3] == "v1":
        encoded_namespace = parts[2]
    elif parts[:3] == ["", "v1", "namespaces"]:
        encoded_namespace = parts[3]
    else:
        return None
    namespace = unquote(encoded_namespace)
    if encoded_namespace != namespace or not IDENTIFIER.fullmatch(namespace) or parts[4] not in {"logs", "metrics"}:
        return None
    return namespace, parts[4]


def _int_query(query, key, default, minimum, maximum):
    values = query.get(key, [str(default)])
    if len(values) != 1 or not re.fullmatch(r"0|[1-9][0-9]{0,15}", values[0]):
        raise ValueError("invalid query")
    value = int(values[0])
    if not minimum <= value <= maximum:
        raise ValueError("invalid query")
    return value


def serve(registry: Registry, port: int):
    """Serve only loopback namespace-specific routes and one bounded SSE snapshot."""
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("invalid port")
    epoch = secrets.token_hex(8)
    module_version = json.loads((ROOT / "module.json").read_text())["version"]
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    web = {
        "/": (ROOT / "web/namespaces.html", "text/html; charset=utf-8"),
        "/assets/namespaces.js": (ROOT / "web/assets/namespaces.js", "text/javascript; charset=utf-8"),
        "/assets/namespaces.css": (ROOT / "web/assets/namespaces.css", "text/css; charset=utf-8"),
        "/assets/sentinel.css": (ROOT / "web/assets/sentinel.css", "text/css; charset=utf-8"),
        "/assets/sentinel-elements.js": (ROOT / "web/assets/sentinel-elements.js", "text/javascript; charset=utf-8"),
        "/assets/live-adapter.js": (ROOT / "web/assets/live-adapter.js", "text/javascript; charset=utf-8"),
    }
    assets = {route: (path.read_bytes(), ctype) for route, (path, ctype) in web.items()}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def local(self):
            return (self.headers.get("Host") in hosts and self.headers.get("Origin") in {None, f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
                    and self.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"})

        def send_json(self, status, value):
            body = canonical(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'")
            self.end_headers()
            self.wfile.write(body)

        def send_asset(self, route):
            body, ctype = assets[route]
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            # Shared components use style attributes for data-dependent widths
            # and colors; stylesheet blocks and scripts remain self-only.
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            if not self.local():
                return self.send_json(403, {"error": "local requests only"})
            parsed = urlsplit(self.path)
            if parsed.path in assets and not parsed.query:
                return self.send_asset(parsed.path)
            if parsed.path == "/api/v1/namespaces" and not parsed.query:
                try:
                    return self.send_json(200, registry.describe())
                except sqlite3.Error:
                    return self.send_json(503, {"error": "journal unavailable"})
            routed = _route(self.path)
            if routed is None:
                return self.send_json(404, {"error": "not found"})
            namespace, resource = routed
            try:
                store = registry.store(namespace)
                query = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=bool(parsed.query), max_num_fields=2)
                if resource == "status":
                    if query: raise ValueError()
                    return self.send_json(200, store.status())
                if resource == "roster":
                    if query: raise ValueError()
                    return self.send_json(200, store.roster())
                if resource in {"snapshot", "snapshot-v2"}:
                    if set(query) - {"at"}: raise ValueError()
                    at = _int_query(query, "at", 0, 0, 9007199254740991) if "at" in query else None
                    projection = store.snapshot_v2 if resource == "snapshot-v2" else store.snapshot
                    return self.send_json(200, projection(at))
                if resource == "coverage":
                    if query: raise ValueError()
                    return self.send_json(200, store.coverage(epoch, module_version))
                if resource == "binding-state":
                    if '?' in self.path: raise ValueError()
                    return self.send_json(200, store.binding_state(epoch, module_version))
                if resource == "history":
                    if set(query) - {"after", "limit"}: raise ValueError()
                    return self.send_json(200, store.history(_int_query(query, "after", 0, 0, 9007199254740991), _int_query(query, "limit", 100, 1, 500)))
                if query: raise ValueError()
                counters = store.counters()
                payload = canonical({"schema_version": "1.0.0", "epoch": epoch, "namespace": namespace, **counters})
                body = f"event: snapshot\nid: {epoch}.{namespace}.{counters['observation_cursor']}\ndata: {payload}\n\n".encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers(); self.wfile.write(body)
            except KeyError:
                self.send_json(404, {"error": "unknown namespace"})
            except (ValueError, OverflowError):
                self.send_json(400, {"error": "invalid query"})
            except sqlite3.Error:
                self.send_json(503, {"error": "journal unavailable"})

        def do_POST(self):
            if not self.local() or self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None:
                return self.send_json(403, {"error": "local exporter only"})
            routed = _ingest_route(self.path)
            if routed is None:
                return self.send_json(404, {"error": "not found"})
            namespace, signal = routed
            try:
                store = registry.store(namespace)
                if self.headers.get_content_type() != "application/json" or self.headers.get("Content-Encoding", "identity") != "identity" or self.headers.get("Transfer-Encoding"):
                    return self.send_json(415, {"error": "OTLP JSON only"})
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= sentinel.MAX_BODY:
                    return self.send_json(413, {"error": "invalid batch length"})
                try:
                    payload = json.loads(self.rfile.read(size))
                except (ValueError, RecursionError):
                    return self.send_json(400, {"error": "malformed telemetry batch"})
                store.ingest(sentinel.norm(signal, payload, namespace))
                self.send_json(200, {})
            except KeyError:
                self.send_json(404, {"error": "unknown namespace"})
            except native_evidence.Reject as error:
                self.send_json(400, {"error": "unsupported or malformed telemetry batch", "code": error.code})
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                self.send_json(400, {"error": "unsupported or malformed telemetry batch"})
            except sqlite3.Error:
                self.send_json(503, {"error": "journal unavailable"})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Sentinel namespace receiver http://127.0.0.1:{port}/", flush=True)
    server.serve_forever()
