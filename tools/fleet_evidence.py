"""Independent rig-scoped graph and admitted resource-catalog observations.

Namespace routing does not make a rig project-exclusive. Remote reads require a
daemon grant. Declared topology is not message flow or accepted work custody;
context freshness has no source timestamp, and discovery does not prove use.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlsplit

CONFIG_VERSION = "sentinel.fleet-config/1"
PAYLOAD_VERSION = "sentinel.fleet-evidence/1"
SNAPSHOT_VERSION = "sentinel.fleet-snapshot/1"
SCOPE = "sentinel.openrig.fleet"
SOURCE_VERSION = "0.7.21"
MAX_BYTES = 512 * 1024
TOKEN = re.compile(r"^[A-Za-z0-9._:-]{1,256}$")
SLUG = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
CATALOG_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,255}$")
DECIMAL = re.compile(r"^(0|[1-9][0-9]{0,19})$")
STATES = {"available", "partial", "unavailable", "unsupported"}
REASONS = {"sample", "not_configured", "approved_resource_missing", "source_unavailable", "source_invalid",
           "source_boot_changed", "source_host_changed", "unsupported_source_version", "rig_scope_mismatch",
           "deadline", "response_too_large", "checkpoint_changed", "checkpoint_unavailable"}
NODE_FIELDS = "id type parent_id logical_id pod_id pod_namespace role runtime model effort resolved_spec_name profile status startup_status restore_outcome oriented context_used_percentage context_fresh context_availability context_total_input_tokens context_total_output_tokens context_source_ns needs_attention"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _object(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields.split()):
        raise ValueError("invalid fleet fields")


def _token(value, pattern=TOKEN):
    if not isinstance(value, str) or not pattern.fullmatch(value): raise ValueError("invalid fleet identity")
    return value


def _catalog_id(value):
    _token(value, CATALOG_ID)
    if any(part in {".", ".."} for part in value.split("/")) or "://" in value or value.startswith("rig-cwd:"):
        raise ValueError("invalid admitted resource identity")
    return value


def _text(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("invalid fleet metadata")
    return value


def _list(value, maximum):
    if not isinstance(value, list) or len(value) > maximum: raise ValueError("invalid fleet list")
    return value


def _count(value, low, high):
    if type(value) is not int or not low <= value <= high: raise ValueError("invalid fleet count")
    return value


def _ns(value):
    if not isinstance(value, str) or not DECIMAL.fullmatch(value) or int(value) > 18446744073709551615:
        raise ValueError("invalid fleet timestamp")
    return value


def _nullable(value, validator=_token):
    return None if value is None else validator(value)


def _origin(value):
    if value is None: return None
    if not isinstance(value, str) or len(value) > 2048 or not value.isascii() or re.search(r"[\s%\\]", value): raise ValueError("invalid native origin")
    url = urlsplit(value)
    if (not url.hostname or url.path or url.query or url.fragment or url.username or url.password
            or url.netloc != url.netloc.lower() or value != url.geturl()
            or url.scheme not in {"http", "https"}
            or url.scheme == "http" and url.hostname not in {"127.0.0.1", "::1", "localhost"}
            or url.port in {0, 443 if url.scheme == "https" else 80}):
        raise ValueError("invalid native origin")
    return value


def _validate_config(value, project_id=None):
    _object(value, "schema_version project_id namespace instance_id rig_id rig_name native_origin skill_ids plugin_ids ttl_seconds max_nodes max_edges max_catalog")
    if value["schema_version"] != CONFIG_VERSION: raise ValueError("unsupported fleet config")
    for key in ("project_id", "namespace"): _token(value[key], SLUG)
    if project_id is not None and value["project_id"] != project_id: raise ValueError("fleet project mismatch")
    for key in ("instance_id", "rig_id", "rig_name"): _token(value[key])
    _origin(value["native_origin"])
    for key, lower, upper in (("ttl_seconds", 5, 600), ("max_nodes", 1, 128), ("max_edges", 0, 512), ("max_catalog", 1, 256)):
        _count(value[key], lower, upper)
    result = json.loads(canonical(value))
    for key in ("skill_ids", "plugin_ids"):
        values = _list(value[key], value["max_catalog"])
        if len(set(_catalog_id(item) for item in values)) != len(values): raise ValueError("duplicate resource admission")
        result[key] = sorted(values)
    return result


def validate_config(value, project_id=None):
    try: return _validate_config(value, project_id)
    except (TypeError, KeyError, AttributeError, OverflowError): raise ValueError("invalid fleet configuration") from None


def _domain(value):
    if value["state"] not in STATES or value["reason"] not in REASONS: raise ValueError("invalid fleet domain state")
    if (value["state"] == "available" and value["reason"] != "sample"
            or value["state"] == "partial" and value["reason"] != "approved_resource_missing"
            or value["state"] == "unsupported" and value["reason"] != "unsupported_source_version"
            or value["state"] == "unavailable" and value["reason"] in {"sample", "approved_resource_missing", "unsupported_source_version"}):
        raise ValueError("contradictory fleet domain state")


def _validate_payload(value, config):
    config = validate_config(config)
    if len(canonical(value).encode()) > MAX_BYTES: raise ValueError("fleet sample too large")
    _object(value, "schema_version project_id namespace instance_id rig_id rig_name native_origin scope_revision source_version source_boot observed_ns state reasons graph skills plugins")
    if value["schema_version"] != PAYLOAD_VERSION: raise ValueError("unsupported fleet sample")
    for key in ("project_id", "namespace", "instance_id", "rig_id", "rig_name", "native_origin"):
        if value[key] != config[key]: raise ValueError("fleet source binding mismatch")
    if value["scope_revision"] != digest(config): raise ValueError("fleet scope revision mismatch")
    _token(value["source_version"]); _nullable(value["source_boot"]); _ns(value["observed_ns"])
    if value["state"] not in STATES: raise ValueError("invalid fleet state")
    reasons = _list(value["reasons"], len(REASONS))
    if len(set(reasons)) != len(reasons) or any(reason not in REASONS for reason in reasons): raise ValueError("invalid fleet reason")
    graph = value["graph"]
    _object(graph, "state reason nodes edges edge_semantics"); _domain(graph)
    if graph["state"] == "partial" or graph["reason"] == "not_configured": raise ValueError("invalid graph coverage")
    if graph["edge_semantics"] != "declared_topology": raise ValueError("invalid topology semantics")
    nodes = _list(graph["nodes"], config["max_nodes"])
    index, seats, pods = {}, set(), set()
    for row in nodes:
        _object(row, NODE_FIELDS)
        for key in ("id", "logical_id", "restore_outcome", "oriented", "context_availability"): _token(row[key])
        for key in ("parent_id", "pod_id", "pod_namespace", "runtime", "effort", "status", "startup_status"): _nullable(row[key])
        for key in ("role", "model", "resolved_spec_name", "profile"): _nullable(row[key], _text)
        if (row["type"] not in {"rigNode", "podGroup"} or row["id"] in index
                or row["startup_status"] not in {None, "pending", "ready", "attention_required", "failed"}
                or row["restore_outcome"] not in {"resumed", "rebuilt", "fresh", "fresh-primed", "awaiting-decision", "failed", "attention_required", "operator_recovered", "n-a"}
                or row["oriented"] not in {"verified", "missing", "rejected", "n-a"}):
            raise ValueError("invalid fleet node")
        index[row["id"]] = row
        percentage = row["context_used_percentage"]
        if percentage is not None and (type(percentage) not in {float, int} or not math.isfinite(percentage) or not 0 <= percentage <= 100):
            raise ValueError("invalid context percentage")
        if type(row["context_fresh"]) is not bool or row["needs_attention"] is not None and type(row["needs_attention"]) is not bool:
            raise ValueError("invalid context flags")
        for key in ("context_total_input_tokens", "context_total_output_tokens"):
            _nullable(row[key], lambda x: _count(x, 0, 9007199254740991))
        if row["context_source_ns"] is not None: raise ValueError("source context timestamp unavailable")
    for row in nodes:
        if row["type"] == "podGroup":
            if row["parent_id"] is not None or not row["pod_id"] or not row["pod_namespace"] or row["pod_namespace"] in pods:
                raise ValueError("invalid fleet pod")
            pods.add(row["pod_namespace"])
        else:
            if row["logical_id"] in seats: raise ValueError("duplicate logical seat")
            seats.add(row["logical_id"])
            parent = index.get(row["parent_id"])
            if (row["parent_id"] is not None and (not parent or parent["type"] != "podGroup" or parent["pod_id"] != row["pod_id"] or parent["pod_namespace"] != row["pod_namespace"])
                    or row["parent_id"] is None and (row["pod_id"] is not None or row["pod_namespace"] is not None)):
                raise ValueError("unproven fleet parent")
    edges, seen = _list(graph["edges"], config["max_edges"]), set()
    for row in edges:
        _object(row, "id source target kind")
        for item in row.values(): _token(item)
        if row["id"] in seen or index.get(row["source"], {}).get("type") != "rigNode" or index.get(row["target"], {}).get("type") != "rigNode":
            raise ValueError("unproven topology edge")
        seen.add(row["id"])
    if graph["state"] in {"unavailable", "unsupported"} and (nodes or edges): raise ValueError("unavailable graph has rows")
    for domain, admission in (("skills", "skill_ids"), ("plugins", "plugin_ids")):
        catalog = value[domain]
        _object(catalog, "state reason rows missing_ids"); _domain(catalog)
        seen, allowed = set(), set(config[admission])
        for row in _list(catalog["rows"], config["max_catalog"]):
            _object(row, "id name source file_count" if domain == "skills" else "id name source version runtimes skill_count manifest_mtime_ns")
            if row["id"] not in allowed or row["id"] in seen: raise ValueError("unadmitted catalog resource")
            seen.add(row["id"]); _text(row["name"])
            if domain == "skills":
                if row["source"] not in {"workspace", "openrig-managed"}: raise ValueError("invalid skill source")
                _count(row["file_count"], 0, 4096)
            else:
                if row["source"] not in {"vendored", "claude-cache", "codex-cache"}: raise ValueError("invalid plugin source")
                _text(row["version"]); _count(row["skill_count"], 0, 4096); _nullable(row["manifest_mtime_ns"], _ns)
                runtimes = _list(row["runtimes"], 2)
                if len(set(runtimes)) != len(runtimes) or any(runtime not in {"claude", "codex"} for runtime in runtimes): raise ValueError("invalid plugin runtime")
        missing = _list(catalog["missing_ids"], config["max_catalog"])
        if not allowed and (catalog["state"] != "unavailable" or catalog["reason"] != "not_configured"):
            raise ValueError("unconfigured catalog")
        if catalog["state"] in {"available", "partial"}:
            if sorted(missing) != sorted(allowed - seen) or catalog["state"] != ("partial" if missing else "available") or catalog["reason"] != ("approved_resource_missing" if missing else "sample"):
                raise ValueError("invalid catalog completeness")
        elif catalog["rows"] or missing:
            raise ValueError("unavailable catalog has rows")
    selected = [value[domain] for domain in ("graph", "skills", "plugins") if domain == "graph" or config["skill_ids" if domain == "skills" else "plugin_ids"]]
    expected_reasons = sorted({domain["reason"] for domain in selected if domain["reason"] != "sample"})
    available = [domain for domain in selected if domain["state"] in {"available", "partial"}]
    expected_state = "available" if len(available) == len(selected) and not expected_reasons else "partial" if available else "unsupported" if all(domain["state"] == "unsupported" for domain in selected) else "unavailable"
    if reasons != expected_reasons or value["state"] != expected_state: raise ValueError("fleet summary contradicts domains")
    if (value["source_version"] != SOURCE_VERSION or value["source_boot"] is None) and available:
        raise ValueError("unqualified fleet source")
    return value


def validate_payload(value, config):
    try: return _validate_payload(value, config)
    except (TypeError, KeyError, AttributeError, OverflowError): raise ValueError("invalid fleet payload") from None


def _split_fleet_logs(envelope, config):
    """Validate all fleet records before caller starts atomic journal writes."""
    config = validate_config(config)
    if len(canonical(envelope).encode()) > 2 * MAX_BYTES: raise ValueError("fleet envelope too large")
    _object(envelope, "resourceLogs")
    ordinary, samples = [], []
    for resource in _list(envelope["resourceLogs"], 64):
        _object(resource, "resource scopeLogs")
        scopes = []
        for scope in _list(resource["scopeLogs"], 16):
            if scope.get("scope", {}).get("name") != SCOPE:
                scopes.append(scope); continue
            _object(scope, "scope logRecords")
            if scope["scope"] != {"name": SCOPE, "version": "1"}: raise ValueError("unsupported fleet scope")
            attrs = {}
            for item in _list(resource["resource"].get("attributes"), 16):
                _object(item, "key value")
                if item["key"] in attrs: raise ValueError("duplicate fleet resource identity")
                attrs[item["key"]] = item["value"].get("stringValue")
            if (attrs.get("service.name") != "openrig-telemetry-exporter" or attrs.get("openrig.source.namespace") != config["namespace"]
                    or attrs.get("service.instance.id") != config["instance_id"]): raise ValueError("fleet envelope binding mismatch")
            for log in _list(scope["logRecords"], 1):
                _object(log, "body observedTimeUnixNano attributes")
                if log["body"] != {"stringValue": "sentinel.fleet.snapshot"} or len(_list(log["attributes"], 1)) != 1: raise ValueError("invalid fleet log")
                attr = log["attributes"][0]; _object(attr, "key value"); _object(attr["value"], "stringValue")
                raw = attr["value"]["stringValue"]
                if attr["key"] != "sentinel.fleet.payload" or not isinstance(raw, str) or len(raw.encode()) > MAX_BYTES: raise ValueError("invalid fleet payload field")
                def unique(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result: raise ValueError("duplicate fleet key")
                        result[key] = value
                    return result
                value = validate_payload(json.loads(raw, object_pairs_hook=unique), config)
                if log["observedTimeUnixNano"] != value["observed_ns"]: raise ValueError("fleet log clock mismatch")
                samples.append(value)
                if len(samples) > 1: raise ValueError("one fleet sample per batch")
        if scopes: ordinary.append({**resource, "scopeLogs": scopes})
    return {"resourceLogs": ordinary}, samples


def split_fleet_logs(envelope, config):
    try: return _split_fleet_logs(envelope, config)
    except (TypeError, KeyError, AttributeError, OverflowError): raise ValueError("invalid fleet envelope") from None


class FleetStore:
    """Independent append-only revisions; unavailable samples supersede old data."""
    def __init__(self, path, config, *, now_ns=time.time_ns):
        self.path = Path(path); self.config = validate_config(config); self.now_ns = now_ns
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS fleet_meta (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL)")
            old = c.execute("SELECT config FROM fleet_meta WHERE id=1").fetchone()
            if old and old[0] != canonical(self.config): raise ValueError("fleet scope changed: create a newly bound journal")
            c.execute("INSERT OR IGNORE INTO fleet_meta VALUES(1,?)", (canonical(self.config),))
            c.execute("CREATE TABLE IF NOT EXISTS fleet_samples (revision INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL, received_ns TEXT NOT NULL, observed_ns TEXT NOT NULL, boot TEXT, admission TEXT NOT NULL, payload TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS fleet_boots (boot TEXT PRIMARY KEY, highwater TEXT NOT NULL)")

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=2)
        connection.execute("PRAGMA busy_timeout=2000")
        try:
            with connection: yield connection
        finally: connection.close()

    def ingest(self, payload, *, _connection=None, _received_ns=None):
        validate_payload(payload, self.config)
        identity = digest(payload); received = _ns(str(self.now_ns() if _received_ns is None else _received_ns))
        if _connection is not None and not _connection.in_transaction: raise ValueError("shared fleet ingestion requires an active transaction")
        with (self.db() if _connection is None else nullcontext(_connection)) as c:
            if _connection is None: c.execute("BEGIN IMMEDIATE")
            bound = c.execute("SELECT config FROM fleet_meta WHERE id=1").fetchone()
            if not bound or bound[0] != canonical(self.config): raise ValueError("fleet database scope mismatch")
            old = c.execute("SELECT revision FROM fleet_samples WHERE identity=?", (identity,)).fetchone()
            if old: return old[0]
            latest = c.execute("SELECT boot FROM fleet_samples WHERE admission IN ('current','boot_changed') ORDER BY revision DESC LIMIT 1").fetchone()
            boot, observed = payload["source_boot"], int(payload["observed_ns"])
            high = c.execute("SELECT highwater FROM fleet_boots WHERE boot=?", (boot,)).fetchone() if boot else None
            admission = "current"
            if boot is None: admission = "unknown_boot"
            elif payload["source_version"] != SOURCE_VERSION: admission = "unsupported_source_version"
            elif high and latest and latest[0] != boot: admission = "retired_boot"
            elif observed > int(received): admission = "future_clock"
            elif high and observed < int(high[0]): admission = "clock_regression"
            else:
                if latest and latest[0] != boot: admission = "boot_changed"
                c.execute("INSERT OR REPLACE INTO fleet_boots VALUES(?,?)", (boot, payload["observed_ns"]))
            c.execute("INSERT INTO fleet_samples(identity,received_ns,observed_ns,boot,admission,payload) VALUES(?,?,?,?,?,?)",
                      (identity, received, payload["observed_ns"], boot, admission, canonical(payload)))
            return c.execute("SELECT last_insert_rowid()").fetchone()[0]

    def counters(self):
        with self.db() as c: revision = c.execute("SELECT COALESCE(MAX(revision),0) FROM fleet_samples").fetchone()[0]
        return {"fleet_revision": revision, "scope_revision": digest(self.config)}

    def snapshot(self, revision=None):
        if revision is not None: _count(revision, 0, 9007199254740991)
        with self.db() as c:
            row = c.execute("SELECT revision,received_ns,observed_ns,admission,payload FROM fleet_samples " +
                ("WHERE revision<=? " if revision is not None else "") + "ORDER BY revision DESC LIMIT 1", (revision,) if revision is not None else ()).fetchone()
        result = {"schema_version": SNAPSHOT_VERSION, "project_id": self.config["project_id"], "namespace": self.config["namespace"],
            "scope_revision": digest(self.config), "revision": 0, "received_ns": None, "admission": None, "state": "waiting", "payload": None,
            "replay": revision is not None, "ttl_seconds": self.config["ttl_seconds"]}
        if row is None: return result
        seq, received, observed, admission, raw = row
        now = int(received) if revision is not None else self.now_ns()
        fresh = admission in {"current", "boot_changed"} and 0 <= now - int(observed) <= self.config["ttl_seconds"] * 10**9
        payload = json.loads(raw)
        result.update(revision=seq, received_ns=received, admission=admission, state=payload["state"] if fresh else "stale", payload=payload)
        return result

    def history(self, after=0, limit=100):
        _count(after, 0, 9007199254740991); _count(limit, 1, 100)
        with self.db() as c:
            found = c.execute("SELECT revision,received_ns,admission,payload FROM fleet_samples WHERE revision>? ORDER BY revision LIMIT ?", (after, limit + 1)).fetchall()
        rows, used = [], 0
        for seq, received, admission, raw in found[:limit]:
            if rows and used + len(raw.encode()) > MAX_BYTES: break
            rows.append({"revision": seq, "received_ns": received, "admission": admission, "payload": json.loads(raw)})
            used += len(raw.encode())
        return {"schema_version": "sentinel.fleet-history/1", "project_id": self.config["project_id"], "namespace": self.config["namespace"],
            "scope_revision": digest(self.config), "rows": rows, "next_after": rows[-1]["revision"] if rows else after, "has_more": len(found) > len(rows)}
