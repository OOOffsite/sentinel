"""Bounded, explicitly scoped OpenRig work and finite-history evidence.

This independent journal never reinterprets legacy observation rows. Queue
membership is an operator's exact root allowlist plus source handedOffFrom
links, not a rig-name, tag, message graph, or claim of task acceptance.
"""
from __future__ import annotations

import hashlib
from contextlib import contextmanager, nullcontext
import json
import math
from pathlib import Path
import re
import sqlite3
import time

CONFIG_VERSION = "sentinel.task-evidence-config/1"
PAYLOAD_VERSION = "sentinel.task-evidence/1"
SNAPSHOT_VERSION = "sentinel.task-evidence-snapshot/1"
SOURCE_VERSION = "0.7.21"
MAX_BYTES = 512 * 1024
MAX_FINITE_ROWS = 1536
TOKEN = re.compile(r"^[A-Za-z0-9._:-]{1,256}$")
SLUG = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
HASH = re.compile(r"^[a-f0-9]{64}$")
ADDRESS = re.compile(r"^[a-f0-9]{32}$")
DECIMAL = re.compile(r"^(0|[1-9][0-9]{0,19})$")
STATES = {"pending", "in-progress", "done", "blocked", "failed", "denied", "canceled", "handed-off"}
REASONS = {"bounded_source_window", "root_missing", "unproven_membership", "cycle", "depth_limit", "row_limit",
           "source_unavailable", "source_invalid", "source_boot_changed", "unsupported_source_version",
           "rig_scope_mismatch", "deadline", "not_configured", "source_partial", "history_unknown"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _object(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields.split()):
        raise ValueError("invalid task evidence fields")


def _token(value, pattern=TOKEN):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError("invalid task evidence identity")
    return value


def _count(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid task evidence bound")
    return value


def _ns(value, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or not DECIMAL.fullmatch(value) or int(value) > 18446744073709551615:
        raise ValueError("invalid task evidence timestamp")
    return value


def _list(value, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError("invalid task evidence list")
    return value


def _nullable_token(value, pattern=TOKEN):
    return None if value is None else _token(value, pattern)


def validate_config(value, project_id=None):
    _object(value, "schema_version project_id namespace instance_id rig_id rig_name root_ids max_nodes max_depth max_pages ttl_seconds collect_events collect_tenures")
    if value["schema_version"] != CONFIG_VERSION:
        raise ValueError("unsupported task evidence config")
    for key in ("project_id", "namespace"):
        _token(value[key], SLUG)
    if project_id is not None and value["project_id"] != project_id:
        raise ValueError("task evidence project mismatch")
    for key in ("instance_id", "rig_id", "rig_name"):
        _token(value[key])
    roots = _list(value["root_ids"], 32)
    if not roots or len(set(_token(x) for x in roots)) != len(roots):
        raise ValueError("invalid task root allowlist")
    _count(value["max_nodes"], len(roots), 256)
    _count(value["max_depth"], 1, 32)
    _count(value["max_pages"], 1, 4)
    _count(value["ttl_seconds"], 5, 600)
    if type(value["collect_events"]) is not bool or type(value["collect_tenures"]) is not bool:
        raise ValueError("invalid task collection selection")
    result = json.loads(canonical(value))
    result["root_ids"] = sorted(roots)
    return result


def _membership(rows, roots, max_depth):
    """Return admitted root/depth pairs; no guessed path through absent parents."""
    index = {row["id"]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError("duplicate task identity")
    admitted = {}
    for identity in index:
        seen, current, depth = set(), identity, 0
        while current is not None:
            if current in seen:
                raise ValueError("cyclic task membership")
            seen.add(current)
            if current not in index:
                break
            if current in roots:
                admitted[identity] = (current, depth)
                break
            depth += 1
            if depth > max_depth:
                break
            current = index[current]["handed_off_from"]
    return admitted


def validate_payload(value, config):
    config = validate_config(config)
    if len(canonical(value).encode()) > MAX_BYTES:
        raise ValueError("task evidence too large")
    _object(value, "schema_version project_id namespace instance_id scope_revision source_version source_boot observed_ns state reasons roots tasks events tenures transitions")
    if value["schema_version"] != PAYLOAD_VERSION:
        raise ValueError("unsupported task evidence")
    for key in ("project_id", "namespace", "instance_id"):
        if value[key] != config[key]:
            raise ValueError("task source binding mismatch")
    if value["scope_revision"] != digest(config) or value["roots"] != config["root_ids"]:
        raise ValueError("task scope revision mismatch")
    _token(value["source_version"])
    _nullable_token(value["source_boot"])
    _ns(value["observed_ns"])
    if value["state"] not in {"available", "partial", "unavailable", "unsupported"}:
        raise ValueError("invalid task source state")
    reasons = _list(value["reasons"], len(REASONS))
    if len(set(reasons)) != len(reasons) or any(x not in REASONS for x in reasons):
        raise ValueError("invalid task evidence reason")
    rows = _list(value["tasks"], config["max_nodes"])
    for row in rows:
        _object(row, "id root_id handed_off_from owner_address state created_ns updated_ns claimed_ns proof_status")
        for key in ("id", "root_id"):
            _token(row[key])
        _nullable_token(row["handed_off_from"])
        _nullable_token(row["owner_address"], ADDRESS)
        if row["state"] not in STATES or row["proof_status"] != "unsupported_by_compact_source":
            raise ValueError("invalid task outcome")
        for key in ("created_ns", "updated_ns", "claimed_ns"):
            _ns(row[key], True)
        if row["id"] in config["root_ids"] and row["handed_off_from"] is not None:
            raise ValueError("root must not disclose an out-of-scope parent")
    admitted = _membership(rows, set(config["root_ids"]), config["max_depth"])
    if len(admitted) != len(rows) or any(admitted[row["id"]][0] != row["root_id"] for row in rows):
        raise ValueError("unproven task membership")
    if value["state"] in {"unavailable", "unsupported"} and rows:
        raise ValueError("unavailable task source has rows")
    finite_count = 0
    for stream in ("events", "tenures", "transitions"):
        domain = value[stream]
        _object(domain, "state reason pages has_more rows")
        if domain["state"] not in {"available", "partial", "unavailable", "unsupported"} or domain["reason"] not in REASONS:
            raise ValueError("invalid finite history state")
        _count(domain["pages"], 0, config["max_pages"])
        if type(domain["has_more"]) is not bool:
            raise ValueError("invalid finite history bound")
        ids = set()
        for row in _list(domain["rows"], MAX_FINITE_ROWS):
            fields = ("id node_id type recorded_ns" if stream == "events" else "id node_id generation_id kind recorded_ns" if stream == "tenures"
                      else "id qitem_id state actor_address identity_provenance closure_reason closure_target_id recorded_ns")
            _object(row, fields)
            _token(row["id"])
            if stream == "events":
                _nullable_token(row["node_id"], ADDRESS)
                _nullable_token(row["type"])
            elif stream == "tenures":
                _nullable_token(row["node_id"], ADDRESS)
                _nullable_token(row["generation_id"], ADDRESS)
                _nullable_token(row["kind"])
            else:
                if row["qitem_id"] not in admitted or row["state"] not in STATES:
                    raise ValueError("unscoped task transition")
                _nullable_token(row["actor_address"], ADDRESS)
                if row["identity_provenance"] not in {None, "transport:v1", "relay:v1", "claimed:v1", "origin-unknown:v1", "principal:v1"}:
                    raise ValueError("invalid transition provenance")
                if row["closure_reason"] not in {None, "handed_off_to", "blocked_on", "denied", "canceled", "no-follow-on", "escalation", "superseded"}:
                    raise ValueError("invalid transition closure")
                if row["closure_target_id"] is not None and row["closure_target_id"] not in admitted:
                    raise ValueError("unscoped closure target")
            _ns(row["recorded_ns"], True)
            key = (row.get("node_id", row.get("qitem_id")), row["id"])
            if key in ids:
                raise ValueError("duplicate finite history row")
            ids.add(key)
        finite_count += len(domain["rows"])
        if ((stream != "transitions" and not config["collect_" + stream]) or domain["state"] in {"unavailable", "unsupported"}) and domain["rows"]:
            raise ValueError("unavailable finite source has rows")
    if finite_count > MAX_FINITE_ROWS:
        raise ValueError("finite history row limit")
    if (value["source_boot"] is None or value["source_version"] != SOURCE_VERSION) and (rows or finite_count):
        raise ValueError("unqualified source cannot supply task evidence")
    return value


def split_task_logs(envelope, config):
    """Return (ordinary OTLP envelope, validated task payloads) before ingest.

    Validation is complete before either caller-owned journal is mutated.
    Receivers must reject task scopes entirely when no task binding is configured.
    """
    config = validate_config(config)
    if len(canonical(envelope).encode()) > 2 * MAX_BYTES:
        raise ValueError("task envelope too large")
    _object(envelope, "resourceLogs")
    ordinary, tasks = [], []
    for resource in _list(envelope["resourceLogs"], 64):
        _object(resource, "resource scopeLogs")
        scopes = []
        for scope in _list(resource["scopeLogs"], 16):
            if scope.get("scope", {}).get("name") != "sentinel.openrig.tasks":
                scopes.append(scope)
                continue
            _object(scope, "scope logRecords")
            if scope["scope"] != {"name": "sentinel.openrig.tasks", "version": "1"}:
                raise ValueError("unsupported task scope")
            attrs = {}
            for item in _list(resource["resource"].get("attributes"), 16):
                _object(item, "key value")
                if item["key"] in attrs:
                    raise ValueError("duplicate task source identity")
                attrs[item["key"]] = item["value"].get("stringValue")
            if (attrs.get("service.name") != "openrig-telemetry-exporter" or attrs.get("openrig.source.namespace") != config["namespace"]
                    or attrs.get("service.instance.id") != config["instance_id"]):
                raise ValueError("task envelope source mismatch")
            for log in _list(scope["logRecords"], 1):
                _object(log, "body observedTimeUnixNano attributes")
                if log["body"] != {"stringValue": "sentinel.task.snapshot"}:
                    raise ValueError("invalid task log body")
                if not isinstance(log["attributes"], list) or len(log["attributes"]) != 1:
                    raise ValueError("invalid task log attributes")
                attr = log["attributes"][0]
                _object(attr, "key value")
                _object(attr["value"], "stringValue")
                if attr["key"] != "sentinel.task.payload":
                    raise ValueError("invalid task log payload")
                def unique(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError("duplicate task field")
                        result[key] = value
                    return result
                raw = attr["value"]["stringValue"]
                if not isinstance(raw, str) or len(raw.encode()) > MAX_BYTES:
                    raise ValueError("task log too large")
                value = validate_payload(json.loads(raw, object_pairs_hook=unique), config)
                if log["observedTimeUnixNano"] != value["observed_ns"]:
                    raise ValueError("task log clock mismatch")
                tasks.append(value)
                if len(tasks) > 1:
                    raise ValueError("one task sample per batch")
        if scopes:
            ordinary.append({**resource, "scopeLogs": scopes})
    return {"resourceLogs": ordinary}, tasks


class TaskStore:
    """Independent revisions and replay. A newer failure never revives old data."""
    def __init__(self, path, config, *, now_ns=time.time_ns):
        self.path = Path(path)
        self.config = validate_config(config)
        self.now_ns = now_ns
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS task_meta (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL)")
            old = c.execute("SELECT config FROM task_meta WHERE id=1").fetchone()
            if old and old[0] != canonical(self.config):
                raise ValueError("task scope changed: create a new explicitly bound journal")
            c.execute("INSERT OR IGNORE INTO task_meta VALUES(1,?)", (canonical(self.config),))
            c.execute("CREATE TABLE IF NOT EXISTS task_samples (revision INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL, received_ns TEXT NOT NULL, observed_ns TEXT NOT NULL, boot TEXT, admission TEXT NOT NULL, payload TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS task_boots (boot TEXT PRIMARY KEY, highwater TEXT NOT NULL)")

    @contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=2)
        c.execute("PRAGMA busy_timeout=2000")
        try:
            with c:
                yield c
        finally:
            c.close()

    def ingest(self, payload, *, _connection=None, _received_ns=None):
        """Ingest alone, or join the caller's already-open atomic transaction.

        The caller owns commit/rollback and connection lifetime when supplied.
        No successful return from this method by itself acknowledges that batch.
        """
        validate_payload(payload, self.config)
        identity = digest(payload)
        received = _ns(str(self.now_ns() if _received_ns is None else _received_ns))
        if _connection is not None and not _connection.in_transaction:
            raise ValueError("shared task ingestion requires an active transaction")
        with (self.db() if _connection is None else nullcontext(_connection)) as c:
            if _connection is None:
                c.execute("BEGIN IMMEDIATE")
            bound = c.execute("SELECT config FROM task_meta WHERE id=1").fetchone()
            if not bound or bound[0] != canonical(self.config):
                raise ValueError("task database scope mismatch")
            old = c.execute("SELECT revision FROM task_samples WHERE identity=?", (identity,)).fetchone()
            if old:
                return old[0]
            latest = c.execute("SELECT boot FROM task_samples WHERE admission IN ('current','boot_changed') ORDER BY revision DESC LIMIT 1").fetchone()
            boot = payload["source_boot"]
            high = c.execute("SELECT highwater FROM task_boots WHERE boot=?", (boot,)).fetchone() if boot else None
            observed = int(payload["observed_ns"])
            admission = "current"
            if boot is None:
                admission = "unknown_boot"
            elif payload["source_version"] != SOURCE_VERSION:
                admission = "unsupported_source_version"
            elif high and latest and latest[0] != boot:
                admission = "retired_boot"
            elif observed > int(received):
                admission = "future_clock"
            elif high and observed < int(high[0]):
                admission = "clock_regression"
            else:
                if latest and latest[0] != boot:
                    admission = "boot_changed"
                c.execute("INSERT OR REPLACE INTO task_boots VALUES(?,?)", (boot, payload["observed_ns"]))
            c.execute("INSERT INTO task_samples(identity,received_ns,observed_ns,boot,admission,payload) VALUES(?,?,?,?,?,?)",
                      (identity, received, payload["observed_ns"], boot, admission, canonical(payload)))
            return c.execute("SELECT last_insert_rowid()").fetchone()[0]

    def counters(self):
        with self.db() as c:
            revision = c.execute("SELECT COALESCE(MAX(revision),0) FROM task_samples").fetchone()[0]
        return {"task_revision": revision, "scope_revision": digest(self.config)}

    def snapshot(self, revision=None):
        if revision is not None:
            _count(revision, 0, 9007199254740991)
        with self.db() as c:
            row = c.execute("SELECT revision,received_ns,observed_ns,admission,payload FROM task_samples " +
                            ("WHERE revision<=? " if revision is not None else "") + "ORDER BY revision DESC LIMIT 1",
                            (revision,) if revision is not None else ()).fetchone()
        result = {"schema_version": SNAPSHOT_VERSION, "project_id": self.config["project_id"],
                  "namespace": self.config["namespace"], "scope_revision": digest(self.config),
                  "revision": 0, "received_ns": None, "admission": None, "state": "waiting", "payload": None}
        if row is None:
            return result
        seq, received, observed, admission, raw = row
        # Replay is receipt-time qualification; it must not become stale solely
        # because the operator reads that historical revision much later.
        now = int(received) if revision is not None else self.now_ns()
        fresh = admission in {"current", "boot_changed"} and 0 <= now-int(observed) <= self.config["ttl_seconds"]*10**9
        payload = json.loads(raw)
        result.update(revision=seq, received_ns=received, admission=admission,
                      state=payload["state"] if fresh else "stale", payload=payload)
        return result

    def history(self, after=0, limit=100):
        _count(after, 0, 9007199254740991)
        _count(limit, 1, 100)
        with self.db() as c:
            found = c.execute("SELECT revision,received_ns,admission,payload FROM task_samples WHERE revision>? ORDER BY revision LIMIT ?", (after, limit+1)).fetchall()
        # Bound bytes as well as row count. One admitted sample always fits.
        rows, used = [], 0
        for seq, received, admission, raw in found[:limit]:
            if rows and used + len(raw.encode()) > MAX_BYTES:
                break
            rows.append({"revision": seq, "received_ns": received, "admission": admission, "payload": json.loads(raw)})
            used += len(raw.encode())
        return {"schema_version": "sentinel.task-evidence-history/1", "project_id": self.config["project_id"],
                "namespace": self.config["namespace"], "scope_revision": digest(self.config), "rows": rows,
                "next_after": rows[-1]["revision"] if rows else after, "has_more": len(found) > len(rows)}


def metric_details(signal, payload, namespace, instance_id):
    """Preserve the pinned histogram/category dimensions in a NEW read model.

    These are explicitly daemon-wide metrics. Callers must never expose them to
    a project-only principal; task membership cannot retrospectively scope an
    aggregate. Legacy norm/history and their schemas are untouched.
    """
    if signal != "metrics":
        return []
    _token(namespace, SLUG)
    _token(instance_id)
    if len(canonical(payload).encode()) > MAX_BYTES:
        raise ValueError("metric detail batch too large")
    rows = []
    for resource in _list(payload.get("resourceMetrics", []), 64):
        attrs = {item["key"]: item["value"].get("stringValue") for item in resource.get("resource", {}).get("attributes", [])}
        if (attrs.get("service.name") != "openrig-telemetry-exporter" or attrs.get("openrig.source.namespace") != namespace
                or attrs.get("service.instance.id") != instance_id):
            raise ValueError("metric detail source binding mismatch")
        for scope in _list(resource.get("scopeMetrics", []), 16):
            if scope.get("scope", {}).get("name") != "openrig.telemetry.metrics":
                continue
            for metric in _list(scope.get("metrics", []), 64):
                name = metric.get("name")
                if name not in {"openrig.queue.state.duration", "openrig.telemetry.failure"}:
                    continue
                histogram = name == "openrig.queue.state.duration"
                body = metric.get("histogram" if histogram else "sum", {})
                if body.get("aggregationTemporality") != 2:
                    raise ValueError("unsupported metric detail temporality")
                expected_unit = "s" if histogram else "{failure}"
                if metric.get("unit") != expected_unit:
                    raise ValueError("invalid metric detail unit")
                for point in _list(body.get("dataPoints", []), 512):
                    pairs = point.get("attributes", [])
                    if len(pairs) > 8:
                        raise ValueError("invalid metric dimensions")
                    dimensions = {}
                    allowed = {"openrig.queue.state", "openrig.queue.departure_state"} if histogram else {"openrig.failure.stage", "openrig.failure.category"}
                    for pair in pairs:
                        if pair.get("key") not in allowed or pair["key"] in dimensions:
                            raise ValueError("invalid metric dimensions")
                        dimensions[pair["key"]] = _token(pair.get("value", {}).get("stringValue"))
                    if set(dimensions) != allowed:
                        raise ValueError("missing metric dimension")
                    start, observed = _ns(point.get("startTimeUnixNano")), _ns(point.get("timeUnixNano"))
                    if int(start) > int(observed):
                        raise ValueError("invalid metric time order")
                    row = {"schema_version": "sentinel.metric-detail/1", "namespace": namespace, "instance_id": instance_id,
                           "scope": "source_global", "name": name, "unit": expected_unit, "temporality": "cumulative",
                           "start_ns": start, "observed_ns": observed, "dimensions": dimensions}
                    if histogram:
                        count = _ns(point.get("count"))
                        buckets = [_ns(x) for x in _list(point.get("bucketCounts"), 33)]
                        bounds = _list(point.get("explicitBounds"), 32)
                        if (not buckets or len(buckets) != len(bounds)+1 or sum(map(int, buckets)) != int(count)
                                or any(type(x) not in {int, float} or not math.isfinite(x) or x < 0 for x in bounds)
                                or any(a >= b for a, b in zip(bounds, bounds[1:]))):
                            raise ValueError("invalid histogram bounds")
                        total = point.get("sum")
                        if type(total) not in {int, float} or not math.isfinite(total) or total < 0:
                            raise ValueError("invalid histogram sum")
                        row.update(count=count, sum=total, bucket_counts=buckets, explicit_bounds=bounds)
                    else:
                        if body.get("isMonotonic") is not True:
                            raise ValueError("invalid failure counter")
                        row["count"] = _ns(point.get("asInt"))
                    rows.append(row)
                    if len(rows) > 512:
                        raise ValueError("metric detail row limit")
    return rows
