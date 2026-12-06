"""Fleet admission, schema parity, independent replay and shared transactions."""
import copy
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import fleet_evidence as fleet
import jsonschema

ROOT = Path(__file__).resolve().parents[1]


def config():
    return {"schema_version": fleet.CONFIG_VERSION, "project_id": "project-a", "namespace": "alpha",
            "instance_id": "d2e4088e-8dad-4b38-80ce-4e314ae70953", "rig_id": "rig-a", "rig_name": "alpha-rig",
            "native_origin": "http://127.0.0.1:43100", "skill_ids": ["openrig-managed:core/openrig-user"], "plugin_ids": ["openrig-core"],
            "ttl_seconds": 5, "max_nodes": 128, "max_edges": 512, "max_catalog": 256}


def payload():
    cfg = config()
    row = {"id": "node-a", "type": "rigNode", "parent_id": None, "logical_id": "team.lead", "pod_id": None, "pod_namespace": None,
           "role": "orchestrator", "runtime": "codex", "model": "gpt-6", "effort": "high", "resolved_spec_name": "lead", "profile": "default",
           "status": "running", "startup_status": "ready", "restore_outcome": "n-a", "oriented": "verified", "context_used_percentage": 24.5,
           "context_fresh": True, "context_availability": "available", "context_total_input_tokens": 10, "context_total_output_tokens": 11,
           "context_source_ns": None, "needs_attention": False}
    return {"schema_version": fleet.PAYLOAD_VERSION, **{key: cfg[key] for key in ("project_id", "namespace", "instance_id", "rig_id", "rig_name", "native_origin")},
            "scope_revision": fleet.digest(fleet.validate_config(cfg)), "source_version": "0.7.21", "source_boot": "boot-a", "observed_ns": "100000000000",
            "state": "available", "reasons": [], "graph": {"state": "available", "reason": "sample", "nodes": [row], "edges": [], "edge_semantics": "declared_topology"},
            "skills": {"state": "available", "reason": "sample", "rows": [{"id": cfg["skill_ids"][0], "name": "OpenRig user", "source": "openrig-managed", "file_count": 2}], "missing_ids": []},
            "plugins": {"state": "available", "reason": "sample", "rows": [{"id": "openrig-core", "name": "OpenRig core", "source": "vendored", "version": "0.7.21",
                "runtimes": ["claude", "codex"], "skill_count": 8, "manifest_mtime_ns": None}], "missing_ids": []}}


def unavailable(value, reason="source_unavailable"):
    value = copy.deepcopy(value); value["state"] = "unavailable"; value["reasons"] = [reason]
    value["graph"] = {"state": "unavailable", "reason": reason, "nodes": [], "edges": [], "edge_semantics": "declared_topology"}
    for key in ("skills", "plugins"): value[key] = {"state": "unavailable", "reason": reason, "rows": [], "missing_ids": []}
    return value


def envelope(value):
    cfg = config()
    attrs = [{"key": key, "value": {"stringValue": val}} for key, val in (("service.name", "openrig-telemetry-exporter"), ("service.instance.id", cfg["instance_id"]), ("openrig.source.namespace", cfg["namespace"]))]
    return {"resourceLogs": [{"resource": {"attributes": attrs}, "scopeLogs": [{"scope": {"name": fleet.SCOPE, "version": "1"}, "logRecords": [
        {"body": {"stringValue": "sentinel.fleet.snapshot"}, "observedTimeUnixNano": value["observed_ns"], "attributes": [{"key": "sentinel.fleet.payload", "value": {"stringValue": json.dumps(value)}}]}]}]}]}


class FleetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.path = Path(self.tmp.name) / "evidence.db"
        self.now = 101000000000
        self.store = fleet.FleetStore(self.path, config(), now_ns=lambda: self.now)

    def tearDown(self): self.tmp.cleanup()

    def schema(self, name, value):
        jsonschema.validate(value, json.loads((ROOT / "contracts" / (name + ".schema.json")).read_text()))

    def test_closed_contracts_and_snapshot_replay(self):
        self.schema("fleet-config", fleet.validate_config(config()))
        self.schema("fleet-evidence", fleet.validate_payload(payload(), config()))
        self.assertEqual(self.store.snapshot()["state"], "waiting")
        self.store.ingest(payload()); first = self.store.snapshot()
        self.assertEqual(first["state"], "available"); self.assertFalse(first["replay"])
        self.assertEqual(first["ttl_seconds"], 5); self.schema("fleet-snapshot", first)
        self.schema("fleet-history", self.store.history())
        self.now += 10 * 10**9
        self.assertEqual(self.store.snapshot()["state"], "stale")
        replay = self.store.snapshot(revision=1)
        self.assertTrue(replay["replay"]); self.assertEqual(replay["state"], "available")
        self.assertIsNone(replay["payload"]["graph"]["nodes"][0]["context_source_ns"])

    def test_config_scope_origin_and_catalog_admission(self):
        for change in ({"max_nodes": 129}, {"max_edges": 513}, {"max_catalog": 257}, {"native_origin": "https://user:secret@example.com"},
                       {"native_origin": "http://lan.example"}, {"native_origin": "https://example.com/path"}, {"native_origin": "https://example.com:443"},
                       {"native_origin": "https://example.com\\path"}, {"skill_ids": ["../path"]}, {"plugin_ids": ["rig-cwd:/private/plugin"]}, {"extra": True}):
            with self.subTest(change=change), self.assertRaises(ValueError): fleet.validate_config({**config(), **change})
        with self.assertRaises(ValueError): fleet.validate_config(config(), project_id="other")
        changed = config(); changed["skill_ids"] = []
        with self.assertRaises(ValueError): fleet.FleetStore(self.path, changed)

    def test_source_envelope_is_bound_and_separately_versioned(self):
        original = envelope(payload())
        legacy = {"scope": {"name": "openrig.telemetry", "version": "1"}, "logRecords": []}
        original["resourceLogs"][0]["scopeLogs"].insert(0, legacy)
        ordinary, values = fleet.split_fleet_logs(original, config())
        self.assertEqual(values, [payload()]); self.assertEqual(ordinary["resourceLogs"][0]["scopeLogs"], [legacy])
        for mutate in (lambda x: x["resourceLogs"][0]["resource"]["attributes"][1]["value"].update(stringValue="other"),
                       lambda x: x["resourceLogs"][0]["scopeLogs"][0]["scope"].update(version="2"),
                       lambda x: x["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0].update(observedTimeUnixNano="1")):
            value = envelope(payload()); mutate(value)
            with self.assertRaises(ValueError): fleet.split_fleet_logs(value, config())
        duplicate = envelope(payload()); raw = duplicate["resourceLogs"][0]["scopeLogs"][0]["logRecords"][0]["attributes"][0]["value"]
        raw["stringValue"] = raw["stringValue"].replace('"state": "available"', '"state": "available", "state": "available"', 1)
        with self.assertRaises(ValueError): fleet.split_fleet_logs(duplicate, config())

    def test_graph_membership_bounds_and_private_fields_rejected(self):
        cases = [lambda p: p["graph"]["nodes"][0].update(resumeToken="secret"),
                 lambda p: p["graph"]["nodes"][0].update(parent_id="missing"),
                 lambda p: p["graph"]["nodes"].append(copy.deepcopy(p["graph"]["nodes"][0])),
                 lambda p: p["graph"].update(edges=[{"id": "e", "source": "node-a", "target": "foreign", "kind": "delegates_to"}]),
                 lambda p: p["graph"]["nodes"][0].update(context_source_ns="99"),
                 lambda p: p["graph"]["nodes"][0].update(context_used_percentage=float("inf")),
                 lambda p: p["graph"]["nodes"][0].update(context_total_input_tokens=True),
                 lambda p: p["graph"].update(edge_semantics="message"),
                 lambda p: p.update(rig_id="other")]
        for mutate in cases:
            value = payload(); mutate(value)
            with self.assertRaises(ValueError): fleet.validate_payload(value, config())

    def test_catalog_private_fields_unadmitted_ids_and_false_completeness_rejected(self):
        for mutate in (lambda p: p["skills"]["rows"][0].update(absolutePath="/private"),
                       lambda p: p["plugins"]["rows"][0].update(description="private"),
                       lambda p: p["skills"]["rows"][0].update(id="other"),
                       lambda p: p["plugins"]["rows"][0].update(source="rig-cwd"),
                       lambda p: p["skills"].update(missing_ids=["other"]),
                       lambda p: p["plugins"]["rows"][0].update(manifest_mtime_ns="future")):
            value = payload(); mutate(value)
            with self.assertRaises(ValueError): fleet.validate_payload(value, config())
        partial = payload(); partial["skills"].update(rows=[], missing_ids=config()["skill_ids"], state="partial", reason="approved_resource_missing")
        partial.update(state="partial", reasons=["approved_resource_missing"])
        self.assertEqual(fleet.validate_payload(partial, config())["state"], "partial")

    def test_unavailable_sample_supersedes_old_success_without_fabricating_freshness(self):
        self.store.ingest(payload())
        value = unavailable(payload()); value["observed_ns"] = str(self.now)
        self.store.ingest(value)
        snap = self.store.snapshot(); self.assertEqual(snap["revision"], 2); self.assertEqual(snap["state"], "unavailable")
        self.assertEqual(snap["payload"]["graph"]["nodes"], [])
        self.assertEqual(self.store.snapshot(1)["payload"]["graph"]["nodes"][0]["id"], "node-a")

    def test_dedupe_boot_retirement_clock_regression_and_independent_revision(self):
        value = payload(); self.assertEqual(self.store.ingest(value), 1); self.assertEqual(self.store.ingest(value), 1)
        self.assertEqual(self.store.counters()["fleet_revision"], 1)
        value = payload(); value["observed_ns"] = "99000000000"
        self.store.ingest(value); self.assertEqual(self.store.snapshot()["admission"], "clock_regression")
        value = payload(); value["source_boot"] = "boot-b"; self.store.ingest(value)
        self.assertEqual(self.store.snapshot()["admission"], "boot_changed")
        value = payload(); value["observed_ns"] = "100500000000"; self.store.ingest(value)
        self.assertEqual(self.store.snapshot()["admission"], "retired_boot")
        value = payload(); value["source_boot"] = "boot-c"; value["observed_ns"] = "999999999999"; self.store.ingest(value)
        self.assertEqual(self.store.snapshot()["admission"], "future_clock")

    def test_shared_transaction_is_atomic_and_connection_owned_by_caller(self):
        connection = sqlite3.connect(self.path)
        try:
            with self.assertRaises(ValueError): self.store.ingest(payload(), _connection=connection)
            connection.execute("CREATE TABLE legacy (id INTEGER PRIMARY KEY)"); connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT INTO legacy VALUES(1)")
            self.store.ingest(payload(), _connection=connection, _received_ns=self.now)
            connection.rollback()
            self.assertEqual(self.store.counters()["fleet_revision"], 0)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM legacy").fetchone()[0], 0)
            connection.execute("BEGIN IMMEDIATE")
            self.store.ingest(payload(), _connection=connection, _received_ns=self.now); connection.commit()
            self.assertEqual(self.store.counters()["fleet_revision"], 1)
        finally: connection.close()

    def test_history_pagination_bounds_and_unsupported_source(self):
        for i in range(3):
            value = payload(); value["observed_ns"] = str(100000000000 + i); self.store.ingest(value)
        page = self.store.history(0, 2); self.assertEqual(page["next_after"], 2); self.assertTrue(page["has_more"])
        self.assertEqual(len(self.store.history(page["next_after"], 2)["rows"]), 1)
        for args in ((-1, 1), (0, 101), (True, 1)):
            with self.assertRaises(ValueError): self.store.history(*args)
        value = payload(); value["source_version"] = "0.7.22"
        with self.assertRaises(ValueError): fleet.validate_payload(value, config())
        value = unavailable(value)
        self.store.ingest(value); self.assertEqual(self.store.snapshot()["admission"], "unsupported_source_version")

    def test_javascript_python_config_digest_and_graph_contract_parity(self):
        node = shutil.which("node")
        if Path("/opt/homebrew/opt/node@24/bin/node").is_file(): node = "/opt/homebrew/opt/node@24/bin/node"
        if not node: self.skipTest("Node required for exporter parity")
        script = "import {fleetConfig,projectGraph} from './exporter/fleet-evidence.mjs';import {readFileSync} from 'node:fs';const x=JSON.parse(readFileSync(0,'utf8'));const c=fleetConfig(x.config);process.stdout.write(JSON.stringify({config:c.value,digest:c.digest,graph:projectGraph(x.graph,c.value)}));"
        row = payload()["graph"]["nodes"][0]
        mapping = {"rigId": "rig_id", "logicalId": "logical_id", "podId": "pod_id", "podNamespace": "pod_namespace", "resolvedSpecName": "resolved_spec_name",
                   "startupStatus": "startup_status", "restoreOutcome": "restore_outcome", "contextUsedPercentage": "context_used_percentage", "contextFresh": "context_fresh",
                   "contextAvailability": "context_availability", "contextTotalInputTokens": "context_total_input_tokens", "contextTotalOutputTokens": "context_total_output_tokens", "needsAttention": "needs_attention"}
        raw = {key: row[key] for key in ("role", "runtime", "model", "effort", "profile", "status", "oriented")}
        raw.update({key: config()[field] if field == "rig_id" else row[field] for key, field in mapping.items()})
        raw.update(resumeToken="PRIVATE", currentQitems=[{"bodyExcerpt": "PRIVATE"}])
        result = subprocess.run([node, "--input-type=module", "-e", script], cwd=ROOT, input=json.dumps({"config": config(), "graph": {"nodes": [{"id": "node-a", "type": "rigNode", "data": raw}], "edges": []}}), text=True, capture_output=True, check=True)
        output = json.loads(result.stdout); self.assertEqual(output["digest"], fleet.digest(fleet.validate_config(config())))
        self.assertEqual(output["graph"], payload()["graph"])
        self.assertNotIn("PRIVATE", result.stdout)


if __name__ == "__main__": unittest.main()
