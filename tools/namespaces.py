"""Explicit, local-only multi-namespace Sentinel receiver.

The registry is supplied by the operator;
there is no discovery, default namespace, or project selection inferred from a
request.  Each registered namespace owns a separate Sentinel journal.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import selectors
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from . import evidence_sources, hook_capture, native_evidence, sentinel
except ImportError:  # pragma: no cover - direct script execution
    import evidence_sources, hook_capture, native_evidence, sentinel

ROOT = Path(__file__).resolve().parents[1]

REGISTRY_VERSION = "1.0.0"
SOURCE_REGISTRY_VERSION = "1.1.0"
MAX_REQUESTS = 32
MAX_NAMESPACE_STREAMS = 8
MAX_STREAMS = 16
REQUEST_TIMEOUT = 10
IDENTIFIER = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
READ_RESOURCES = {
    "v1": {name: name for name in ("status", "roster", "snapshot", "history", "events")},
    "v2": {"snapshot": "snapshot-v2", "intake": "intake", "events": "events-v2"},
    "v3": {"coverage": "coverage", "binding-state": "binding-state", "evidence": "evidence", "hooks": "hooks", "events": "events-v3"},
    "v4": {name:name for name in ('tasks','task-history','metric-details','recovery','recovery-history','fleet','fleet-history','archive')},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def validate_registry(value):
    """Validate a closed registry before opening any journals or socket."""
    if not isinstance(value, dict) or set(value) != {"version", "namespaces"}:
        raise ValueError("invalid namespace registry")
    if value["version"] not in {REGISTRY_VERSION, SOURCE_REGISTRY_VERSION} or not isinstance(value["namespaces"], list):
        raise ValueError("unsupported namespace registry")
    if not 2 <= len(value["namespaces"]) <= 8:
        raise ValueError("registry requires 2–8 explicit namespaces")
    seen_ids, seen_projects = set(), set()
    result = []
    for item in value["namespaces"]:
        required = {"id", "display_name", "config"}
        optional = {"evidence_config", "hook_directory", "task_config", "metric_details", "recovery_config", "recovery_interval", "fleet_config", "archive_directory", "archive_interval"} if value["version"] == SOURCE_REGISTRY_VERSION else set()
        if not isinstance(item, dict) or not required <= set(item) or set(item) - required - optional:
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
        normalized = {"id": namespace, "display_name": display.strip(), "config": config}
        if "evidence_config" in item:
            if item["evidence_config"] is None:
                raise ValueError("evidence_config must be explicit or omitted")
            normalized["evidence_config"] = evidence_sources.validate_config(item["evidence_config"], config["project_id"])
        if "hook_directory" in item:
            path = item["hook_directory"]
            if not isinstance(path, str) or not path.startswith("/") or len(path) > 4096 or "\x00" in path or ".." in path.split("/"):
                raise ValueError("hook_directory must be an explicit absolute path")
            normalized["hook_directory"] = path
        if 'fleet_config' in item:
            fleet=sentinel.fleet_evidence.validate_config(item['fleet_config'],config['project_id'])
            if fleet['namespace']!=namespace:raise ValueError('fleet scope differs from namespace')
            normalized['fleet_config']=fleet
        if 'archive_directory' in item:
            directory=item['archive_directory']
            if not isinstance(directory,str) or not Path(directory).is_absolute() or len(directory)>4096:raise ValueError('explicit absolute archive directory required')
            normalized['archive_directory']=directory
        if 'archive_interval' in item:
            if 'archive_directory' not in item or type(item['archive_interval']) is not int or not 5<=item['archive_interval']<=600:raise ValueError('invalid archive interval')
            normalized['archive_interval']=item['archive_interval']
        if "task_config" in item:
            task=sentinel.task_evidence.validate_config(item['task_config'])
            if task['project_id']!=config['project_id'] or task['namespace']!=namespace:
                raise ValueError('task namespace binding mismatch')
            normalized['task_config']=task
        if "metric_details" in item:
            if type(item['metric_details']) is not bool:raise ValueError('invalid metric detail selection')
            normalized['metric_details']=item['metric_details']
        if 'recovery_config' in item:
            normalized['recovery_config']=sentinel.recovery_store.source.validate_config(item['recovery_config'],config['project_id'])
        if 'recovery_interval' in item:
            if 'recovery_config' not in item or type(item['recovery_interval']) is not int or not 5<=item['recovery_interval']<=600:raise ValueError('invalid recovery interval')
            normalized['recovery_interval']=item['recovery_interval']
        result.append(normalized)
    return {"version": value["version"], "namespaces": result}


def load_registry(path: Path):
    return validate_registry(json.loads(path.read_text(), object_pairs_hook=native_evidence.strict_object))


class Registry:
    """Stable namespace metadata plus independently durable per-namespace stores."""
    def __init__(self, directory: Path, registry):
        self.directory = directory
        self.registry = validate_registry(registry)
        # Validate every private source binding before creating any journal.
        # Reads neither install hooks nor capture new events.
        for entry in self.registry["namespaces"]:
            sentinel.validate_hook_directory(Path(entry["hook_directory"]) if "hook_directory" in entry else None, entry["config"])
        directory.mkdir(parents=True, exist_ok=True)
        self.stores = {}
        self.entries = {}
        self.hook_directories = {}
        self.coordinators = {}
        for entry in self.registry["namespaces"]:
            namespace = entry["id"]
            journal = directory / "journals" / f"{namespace}.sqlite"
            journal.parent.mkdir(parents=True, exist_ok=True)
            archive=entry.get('archive_directory')
            if archive:journal=Path(archive)/'journal.sqlite3'
            self.stores[namespace] = sentinel.make_store(journal,entry['config'],entry.get('evidence_config'),task_config=entry.get('task_config'),metric_details=entry.get('metric_details',False),recovery_config=entry.get('recovery_config'),recovery_interval=entry.get('recovery_interval',30),fleet_config=entry.get('fleet_config'),archive_directory=archive,archive_interval=entry.get('archive_interval'))
            self.hook_directories[namespace] = Path(entry["hook_directory"]) if "hook_directory" in entry else None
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

    def start(self, coordinator_factory=evidence_sources.Coordinator):
        """One existing serial coordinator per explicitly configured store."""
        for namespace, store in self.stores.items():
            if (store.evidence.enabled or store.collection_jobs()) and namespace not in self.coordinators:
                jobs=store.collection_jobs()
                coordinator = coordinator_factory(store.evidence,extra_jobs=jobs) if jobs else coordinator_factory(store.evidence)
                self.coordinators[namespace] = coordinator
                coordinator.start()

    def close(self):
        for coordinator in self.coordinators.values():
            coordinator.close()
        self.coordinators.clear()


class NamespaceHTTPServer(ThreadingHTTPServer):
    request_queue_size = 64
    """Bound connections before starting threads; slow peers cannot grow a fleet."""
    daemon_threads = True
    block_on_close = False

    def __init__(self, address, handler, *, max_requests=MAX_REQUESTS):
        self.requests = threading.BoundedSemaphore(max_requests)
        self.stop_event = threading.Event()
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.requests.acquire(blocking=False):
            try:
                request.settimeout(0.1)
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\nRetry-After: 1\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.requests.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.requests.release()

    def server_close(self):
        self.stop_event.set()
        super().server_close()


def _route(path):
    """Return (namespace, resource), rejecting encoded separators and extra paths."""
    parsed = urlsplit(path)
    if parsed.fragment:
        return None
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


def make_server(registry: Registry, port: int, *, max_requests=MAX_REQUESTS,
                max_streams=MAX_STREAMS, namespace_streams=MAX_NAMESPACE_STREAMS,
                stream_seconds=sentinel.STREAM_SECONDS, ping_seconds=sentinel.PING_SECONDS):
    """Construct an explicit loopback server. Port zero is useful for isolated tests.

    Construction never starts collection or serving; the caller owns both lifecycles.
    SSE is bounded invalidation, not a retained event-delivery protocol.
    """
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("invalid port")
    if any(type(n) is not int or n < 1 for n in (max_requests, max_streams, namespace_streams)):
        raise ValueError("invalid request capacity")
    if not 0 < stream_seconds <= sentinel.STREAM_SECONDS or not 0 < ping_seconds <= sentinel.PING_SECONDS:
        raise ValueError("invalid stream duration")
    epoch = secrets.token_hex(8)
    module_version = json.loads((ROOT / "module.json").read_text())["version"]
    tallies = {namespace: sentinel.IntakeCounts() for namespace in registry.stores}
    streams = threading.BoundedSemaphore(max_streams)
    stream_slots = {namespace: threading.BoundedSemaphore(namespace_streams) for namespace in registry.stores}
    web = {
        "/": (ROOT / "web/namespaces.html", "text/html; charset=utf-8"),
        "/assets/namespaces.js": (ROOT / "web/assets/namespaces.js", "text/javascript; charset=utf-8"),
        "/assets/namespaces.css": (ROOT / "web/assets/namespaces.css", "text/css; charset=utf-8"),
        "/assets/sentinel.css": (ROOT / "web/assets/sentinel.css", "text/css; charset=utf-8"),
        "/assets/sentinel-elements.js": (ROOT / "web/assets/sentinel-elements.js", "text/javascript; charset=utf-8"),
        "/assets/live-adapter.js": (ROOT / "web/assets/live-adapter.js", "text/javascript; charset=utf-8"),
        "/assets/fleet-view.js": (ROOT / "web/assets/fleet-view.js", "text/javascript; charset=utf-8"),
        "/assets/task-view.js": (ROOT / "web/assets/task-view.js", "text/javascript; charset=utf-8"),
    }
    assets = {route: (path.read_bytes(), ctype) for route, (path, ctype) in web.items()}

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(REQUEST_TIMEOUT)

        def log_message(self, *_):
            pass

        def local(self):
            port = self.server.server_port
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            return (len(self.headers.get_all("Host", [])) == 1 and self.headers.get("Host") in hosts and self.headers.get("Origin") in {None, f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
                    and self.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"})

        def events(self, namespace, store, v3=False):
            slot = stream_slots[namespace]
            if not slot.acquire(blocking=False):
                return self.send_json(503, {"error": "stream capacity reached", "code": "stream_capacity"})
            acquired = streams.acquire(blocking=False)
            if not acquired:
                slot.release()
                return self.send_json(503, {"error": "stream capacity reached", "code": "stream_capacity"})
            closed = None
            headers_sent = False
            try:
                current = store.counters(v3)
                self.send_response(200)
                for name, value in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-store"),
                                    ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                                    ("X-Accel-Buffering", "no")):
                    self.send_header(name, value)
                self.end_headers()
                headers_sent = True
                closed = selectors.DefaultSelector()
                closed.register(self.connection, selectors.EVENT_READ)
                sent = None
                deadline = time.monotonic() + stream_seconds
                ping_at = time.monotonic() + ping_seconds
                while not self.server.stop_event.is_set() and time.monotonic() < deadline:
                    if current != sent:
                        payload = {"schema_version": "3.0.0" if v3 else "1.0.0", "epoch": epoch,
                                   "namespace": namespace, **current}
                        event_id = f"{epoch}.{namespace}.{current['observation_cursor']}.{current['native_sample_id']}"
                        if v3:
                            event_id += f".{current['evidence_revision']}"
                        self.wfile.write(f"event: snapshot\nid: {event_id}\ndata: {canonical(payload)}\n\n".encode())
                        self.wfile.flush()
                        sent = current
                    if time.monotonic() >= ping_at:
                        self.wfile.write(b"event: ping\ndata: {}\n\n")
                        self.wfile.flush()
                        ping_at = time.monotonic() + ping_seconds
                    # There is no inbound stream protocol. Readability means the
                    # peer closed or sent unexpected bytes; terminate in either case.
                    wait = max(0, min(1, deadline - time.monotonic(), ping_at - time.monotonic()))
                    if closed.select(wait):
                        return
                    current = store.counters(v3)
            except (OSError, sqlite3.Error):
                # Once headers are sent, closing makes clients re-read safely.
                if not headers_sent:
                    return self.send_json(503, {"error": "journal unavailable"})
                return
            finally:
                if closed is not None:
                    closed.close()
                streams.release()
                slot.release()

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
                if resource in {'tasks','task-history','metric-details','recovery','recovery-history','fleet','fleet-history'}:
                    store.check_generation()
                    selected=store.recovery if resource.startswith('recovery') else store.fleet if resource.startswith('fleet') else store.tasks
                    if (resource=='metric-details' and not store.capture_metric_details) or (resource!='metric-details' and selected is None):
                        return self.send_json(404,{'error':'not configured'})
                    if resource in {'tasks','recovery','fleet'}:
                        if set(query)-{'at'}:raise ValueError()
                        return self.send_json(200,selected.snapshot(_int_query(query,'at',0,0,sentinel.MAX_SAFE) if 'at' in query else None))
                    if set(query)-{'after','limit'}:raise ValueError()
                    reader=store.metric_details if resource=='metric-details' else selected.history
                    return self.send_json(200,reader(_int_query(query,'after',0,0,sentinel.MAX_SAFE),_int_query(query,'limit',100,1,100)))
                if resource in {"snapshot", "snapshot-v2"}:
                    if set(query) - {"at"}: raise ValueError()
                    at = _int_query(query, "at", 0, 0, 9007199254740991) if "at" in query else None
                    projection = store.snapshot_v2 if resource == "snapshot-v2" else store.snapshot
                    return self.send_json(200, projection(at))
                if resource == 'archive':
                    if query:raise ValueError()
                    if not hasattr(store,'archive_status'):return self.send_json(404,{'error':'not configured'})
                    store.check_generation()
                    return self.send_json(200,store.archive_status())
                if resource == "coverage":
                    if query: raise ValueError()
                    return self.send_json(200, store.coverage(epoch, module_version))
                if resource == "intake":
                    if query: raise ValueError()
                    tally = tallies[namespace]
                    return self.send_json(200, {"schema_version": "1.0.0", "epoch": epoch,
                                               "since_ns": tally.since, "outcomes": tally.view()})
                if resource == "evidence":
                    if not store.evidence.enabled:
                        return self.send_json(404, {"error": "not found"})
                    if set(query) - {"at"}: raise ValueError()
                    at = _int_query(query, "at", 0, 0, sentinel.MAX_SAFE) if "at" in query else None
                    return self.send_json(200, store.evidence.snapshot(at))
                if resource == "hooks":
                    directory = registry.hook_directories[namespace]
                    if directory is None:
                        return self.send_json(404, {"error": "not found"})
                    if set(query) - {"limit"}: raise ValueError()
                    value = hook_capture.snapshot(directory, store.config["project_id"], namespace,
                                                  limit=_int_query(query, "limit", 100, 1, 250))
                    return self.send_json(503 if value["state"] == "invalid" or value["reason"] == "not_initialized" else 200, value)
                if resource in {"events-v2", "events-v3"}:
                    if query: raise ValueError()
                    if resource == "events-v3" and not store.evidence.enabled:
                        return self.send_json(404, {"error": "not found"})
                    return self.events(namespace, store, resource == "events-v3")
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
            tally = tallies.get(namespace)

            def refuse(status, error, code, stage):
                self.send_json(status, {"error": error, "code": code, "stage": stage,
                                        "status": status, "retryable": status in sentinel.RETRYABLE})
                if tally is not None:
                    tally.add(code, stage, status)

            try:
                store = registry.store(namespace)
                if self.headers.get_content_type() != "application/json" or self.headers.get("Content-Encoding", "identity") != "identity" or self.headers.get("Transfer-Encoding"):
                    return refuse(415, "OTLP JSON only", "unsupported_media", "headers")
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1 or not re.fullmatch(r"[1-9][0-9]{0,8}", lengths[0]):
                    return refuse(413, "invalid batch length", "invalid_length", "headers")
                size = int(lengths[0])
                if size > sentinel.MAX_BODY:
                    return refuse(413, "invalid batch length", "invalid_length", "headers")
                try:
                    raw = self.rfile.read(size)
                    if len(raw) != size:
                        raise ValueError("incomplete batch")
                    payload = json.loads(raw, object_pairs_hook=native_evidence.strict_object,
                                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
                except (ValueError, RecursionError):
                    return refuse(400, "malformed telemetry batch", "malformed_json", "parse")
                changed = store.ingest_payload(signal, payload)
                self.send_json(200, {})
                tally.add(*(("records_received", "commit") if changed else ("no_record", "validate")), 200)
            except KeyError:
                self.send_json(404, {"error": "unknown namespace"})
            except native_evidence.Reject as error:
                refuse(400, "unsupported or malformed telemetry batch", error.code, error.stage)
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                refuse(400, "unsupported or malformed telemetry batch", "invalid_batch", "validate")
            except sqlite3.Error:
                refuse(503, "journal unavailable", "journal_unavailable", "commit")
            except OSError:
                # A timed-out/closed peer has no completed response to count.
                return

    return NamespaceHTTPServer(("127.0.0.1", port), Handler, max_requests=max_requests)


def serve(registry: Registry, port: int):
    """Run the explicitly configured receiver and its existing source coordinators."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid port")
    server = make_server(registry, port)
    print(f"Sentinel namespace receiver http://127.0.0.1:{port}/", flush=True)
    try:
        registry.start()
        server.serve_forever()
    finally:
        registry.close()
        server.server_close()
