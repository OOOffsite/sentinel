"""Offline binding migrations preserve telemetry and historical interpretation.

All journals, configurations and collectors in this module are disposable
fixtures. No receiver, provider or live project is contacted.
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import uuid

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import config_epochs as epochs
import evidence_sources as evidence
import namespaces
import sentinel as s
import test_github_build_evidence as github
import test_native_evidence as native


CONFIG = {
    "version": "1.1.0", "project_id": "sentinel", "title": "Epoch fixture",
    "namespace": "fixture", "ttl_seconds": 90, "bindings": {},
    "roster": [
        {"seat": "core.alpha", "team": "core", "runtime": "codex"},
        {"seat": "core.beta", "team": "core", "runtime": "codex"},
    ],
}
SOURCES = {
    "schema_version": "1.0.0", "project_id": "sentinel",
    "sources": {"github": {"interval_seconds": 180, "ttl_seconds": 180,
                           "config": github.CFG}},
}


class ConfigEpochs(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(
            prefix="sentinel-epochs-", dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "journal.sqlite3"
        self.config_path = self.folder / "source.json"
        self.config_path.write_text(json.dumps(CONFIG, indent=2) + "\n")
        self.source_bytes = self.config_path.read_bytes()
        self.clock = 1_000 * 10**9
        clock_patch = patch.object(s.time, "time_ns", side_effect=lambda: self.clock)
        clock_patch.start()
        self.addCleanup(clock_patch.stop)
        self.store = s.Store(self.path, CONFIG)
        self.operation_number = 0

    def plan(self, bindings, config_path=None):
        self.operation_number += 1
        return epochs.preview(
            self.path, config_path or self.config_path, bindings,
            self.folder / f"operation-{self.operation_number}")

    def activate(self, bindings):
        plan = self.plan(bindings)
        receipt = epochs.commit(plan, offline=True)
        self.config_path = Path(receipt["config_path"])
        self.store = s.Store(self.path, s.load_config(self.config_path))
        return plan, receipt

    def point(self, node="node-a", value="1", runtime="codex", observed=None):
        return {"kind": "metric", "namespace": "fixture",
                "instance": "fixture-instance", "observed_ns": str(
                    self.clock if observed is None else observed),
                "name": "openrig.seat.needs_input", "value": value,
                "data": {"node_id": node, "runtime": runtime}}

    def ingest(self, node="node-a", value="1", runtime="codex"):
        self.clock += 1
        self.store.ingest([self.point(node, value, runtime)])
        return self.store.status()["cursor"]

    def seat(self, at=None, node="node-a"):
        return next(row for row in self.store.snapshot(at)["seats"]
                    if row["node_id"] == node)

    def state(self):
        with sqlite3.connect(self.path) as connection:
            return epochs.read_config_state(connection)

    def retained(self, path=None):
        """Only durable observations/projections; configuration metadata is separate."""
        with sqlite3.connect(path or self.path) as connection:
            tables = [row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND "
                "(name='records' OR name LIKE 'native_%' OR name LIKE 'evidence_%' "
                "OR name LIKE 'sentinel_%') ORDER BY name")]
            return {table: connection.execute(
                'SELECT * FROM "' + table + '" ORDER BY 1').fetchall()
                    for table in tables if "config" not in table}

    def add_native(self):
        self.clock += 1
        rows = s.norm("logs", native.envelope(native.payload(self.clock)), "fixture")
        self.store.ingest(rows)

    def add_evidence(self):
        store = evidence.EvidenceStore(self.path, SOURCES, "sentinel",
                                       now_ns=lambda: self.clock)
        payload = github.g.collect(github.CFG, transport=github.fixture(),
                                   now_ns=lambda: self.clock)
        self.assertTrue(store.record("github", store.selections["github"], payload))
        return store, payload

    def test_preview_is_read_only_and_commit_writes_dedicated_immutable_artifacts(self):
        self.ingest()
        before = self.retained()
        plan = self.plan({"node-a": "core.alpha"})
        self.assertEqual(uuid.UUID(plan["operation_id"]).version, 4)
        self.assertFalse(Path(plan["operation_dir"]).exists())
        self.assertEqual(self.state()["generation"], 0)
        self.assertEqual(self.config_path.read_bytes(), self.source_bytes)
        self.assertEqual(self.retained(), before)
        receipt = epochs.commit(plan, offline=True)
        operation = Path(plan["operation_dir"])
        self.assertEqual({p.name for p in operation.iterdir()},
                         {"plan.json", "config.json", "backup.sqlite3", "receipt.json"})
        self.assertEqual(stat.S_IMODE(operation.stat().st_mode), 0o700)
        for artifact in operation.iterdir():
            self.assertEqual(stat.S_IMODE(artifact.stat().st_mode), 0o600, artifact.name)
        self.assertEqual(json.loads((operation / "plan.json").read_text()), plan)
        self.assertEqual(json.loads((operation / "receipt.json").read_text()), receipt)
        self.assertEqual(s.load_config(operation / "config.json"),
                         {**CONFIG, "bindings": {"node-a": "core.alpha"}})
        self.assertEqual(self.config_path.read_bytes(), self.source_bytes)
        self.assertEqual(self.retained(), before)
        self.assertEqual(receipt["state"], "committed")
        self.assertTrue(receipt["restart_required"])
        self.assertFalse(receipt["runtime_verified"])
        self.assertEqual(receipt["old_digest"], s.digest(CONFIG))
        self.assertEqual(receipt["new_digest"], s.digest(plan["new_config"]))
        self.assertEqual(receipt["reviewed_journal_revision"], plan["journal_revision"])

    def test_public_plan_and_receipt_schema_agree_with_real_outputs_and_integer_bounds(self):
        schema = json.loads((ROOT / "contracts/journal-config-migration.schema.json").read_text())
        module = json.loads((ROOT / "contracts/module-config.schema.json").read_text())
        registry = Registry().with_resources([
            (schema["$id"], Resource.from_contents(schema)),
            ("https://oooffsite.github.io/sentinel/contracts/module-config.schema.json",
             Resource.from_contents(module)),
        ])
        Draft202012Validator.check_schema(schema)
        plan_validator = Draft202012Validator(schema, registry=registry)
        receipt_validator = Draft202012Validator(
            {"$ref": schema["$id"] + "#/$defs/receipt"}, registry=registry)
        status_validator = Draft202012Validator(
            {"$ref": schema["$id"] + "#/$defs/reconciliation"}, registry=registry)
        plan = self.plan({"node-a": "core.alpha"})
        receipt = epochs.commit(plan, offline=True)
        plan_validator.validate(plan)
        receipt_validator.validate(receipt)
        status_validator.validate(epochs.reconcile(self.path, plan["operation_id"]))
        for field in ("expected_generation", "start_seq"):
            overflow = {**plan, field: 2**63}
            with self.subTest(field=field), self.assertRaises(ValidationError):
                plan_validator.validate(overflow)
            with self.assertRaises(epochs.MigrationError):
                epochs.commit(overflow, offline=True)
        plan_validator.validate({**plan, "expected_generation": 2**63 - 2,
                                 "start_seq": 2**63 - 1})
        with self.assertRaises(ValidationError):
            plan_validator.validate({**plan, "expected_generation": 2**63 - 1})
        for changed in ({**plan, "extra": True},
                        {**plan, "kind": "binding_rollback", "rollback_of": None}):
            with self.assertRaises(ValidationError):
                plan_validator.validate(changed)
        for changed in ({**receipt, "runtime_verified": True},
                        {**receipt, "reviewed_journal_revision": "not-a-revision"},
                        {**receipt, "generation": 2**63}):
            with self.assertRaises(ValidationError):
                receipt_validator.validate(changed)
        self.config_path = Path(receipt["config_path"])
        self.store = s.Store(self.path, s.load_config(self.config_path))
        self.activate({})
        superseded = epochs.reconcile(self.path, plan["operation_id"])
        self.assertEqual(superseded["state"], "superseded")
        status_validator.validate(superseded)
        unknown = epochs.reconcile(self.path, str(uuid.uuid4()))
        status_validator.validate(unknown)
        for stage, expected in (("after_plan", "uncommitted"),
                                ("before_transition", "prepared")):
            pending = self.plan({"node-a": "core.alpha"})

            def stop(current):
                if current == stage:
                    raise RuntimeError("schema fixture interruption")

            with patch.object(epochs, "_checkpoint", side_effect=stop):
                with self.assertRaises(RuntimeError):
                    epochs.commit(pending, offline=True)
            status = epochs.reconcile(self.path, pending["operation_id"],
                                      operation_dir=pending["operation_dir"])
            self.assertEqual(status["state"], expected)
            status_validator.validate(status)
        invalid_prepared = {**status, "artifacts": {name: "missing" for name in status["artifacts"]}}
        with self.assertRaises(ValidationError):
            status_validator.validate(invalid_prepared)

    def test_add_remap_retire_preserves_raw_history_and_replay(self):
        first = self.ingest(runtime="pi")
        original = self.store.snapshot(first)
        original_history = self.store.history(0, 100)
        sample_ns = self.seat()["sample_ns"]
        add, _ = self.activate({"node-a": "core.alpha"})
        self.assertEqual(add["start_seq"], first + 1)
        self.assertEqual(self.store.status()["cursor"], first)
        self.assertEqual(self.store.snapshot(first), original)
        self.assertEqual(self.seat()["seat"], "core.alpha")
        self.assertEqual(self.seat()["runtime"], "pi")
        self.assertEqual(self.seat()["sample_ns"], sample_ns)
        self.assertEqual(self.store.history(0, 100), original_history)
        second = self.ingest("node-b")
        add_replay = self.store.snapshot(second)
        self.assertEqual(self.seat(second)["seat"], "core.alpha")
        self.activate({"node-a": "core.beta"})
        self.assertEqual(self.store.snapshot(second), add_replay)
        third = self.ingest("node-b", "0")
        remap_replay = self.store.snapshot(third)
        self.assertEqual(self.seat(third)["seat"], "core.beta")
        self.activate({})
        self.assertEqual(self.store.snapshot(third), remap_replay)
        fourth = self.ingest("node-b")
        self.assertIsNone(self.seat(fourth)["seat"])
        self.assertEqual(self.seat(fourth)["team"], "unmapped")
        self.assertEqual(self.store.snapshot(first), {**original, "high_watermark": fourth})
        self.assertEqual(self.store.snapshot(second), {**add_replay, "high_watermark": fourth})
        self.assertEqual(self.store.history(0, 100)["rows"][:1], original_history["rows"])
        self.assertEqual(self.store.status()["record_count"], 4)

    def test_empty_journal_and_same_boundary_transitions_do_not_invent_cursor(self):
        first, _ = self.activate({"node-a": "core.alpha"})
        second, _ = self.activate({"node-a": "core.beta"})
        self.assertEqual((first["start_seq"], second["start_seq"]), (1, 1))
        self.assertEqual(self.store.status()["cursor"], 0)
        self.assertEqual(self.store.snapshot(0)["seats"], [])
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(epochs.config_at(connection, 0, self.store.config), CONFIG)
            self.assertEqual(epochs.config_at(connection, None, self.store.config)["bindings"],
                             {"node-a": "core.beta"})
        self.assertEqual(self.ingest(), 1)
        self.assertEqual(self.seat(1)["seat"], "core.beta")
        self.assertEqual(self.state()["generation"], 2)

    def test_epoch_boundary_uses_max_record_not_sqlite_allocator_or_count(self):
        self.ingest()
        self.ingest("node-b")
        self.store.ingest([self.point("node-b")])  # exact retry burns seq=3
        self.assertEqual(self.store.status()["cursor"], 2)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='records'").fetchone()[0], 3)
        plan, _ = self.activate({"node-a": "core.alpha"})
        self.assertEqual(plan["start_seq"], 3)
        self.assertEqual(self.ingest("node-b", "0"), 4)
        self.assertIsNone(self.seat(2)["seat"])
        self.assertEqual(self.seat(3)["seat"], "core.alpha")
        self.assertEqual(self.seat(3)["sample_ns"], self.seat(2)["sample_ns"])
        self.assertEqual(self.store.status()["record_count"], 3)

    def test_ttl_roster_and_current_coverage_stay_coherent_without_new_sample(self):
        cursor = self.ingest()
        before = self.store.snapshot(cursor)
        self.activate({"node-a": "core.alpha"})
        coverage = self.store.coverage("fixture-receiver", "0.8.0a0")
        self.assertEqual(coverage["configured_roster_count"], 2)
        self.assertEqual(coverage["configured_binding_count"], 1)
        self.assertEqual(coverage["bound_observed_identity_count"], 1)
        self.assertEqual(coverage["observation_cursor"], cursor)
        self.assertEqual(self.store.status()["bindings"], 1)
        self.assertEqual(self.store.roster(), CONFIG["roster"])
        self.clock += 91 * 10**9
        self.assertEqual(self.seat()["needs_input"], "unknown")
        self.assertEqual(self.store.snapshot(cursor), before)

    def test_native_and_independent_evidence_rows_and_replays_are_preserved(self):
        self.ingest()
        self.add_native()
        independent, payload = self.add_evidence()
        evidence_cursor = independent.snapshot()["cursor"]
        cursor = self.ingest("node-b")
        before_native = self.store.snapshot_v2(cursor)
        before_evidence = independent.snapshot(evidence_cursor)
        before_tables = self.retained()
        self.activate({"node-a": "core.alpha"})
        self.assertEqual(self.retained(), before_tables)
        self.assertEqual(self.store.snapshot_v2(cursor), before_native)
        reopened = evidence.EvidenceStore(self.path, SOURCES, "sentinel",
                                          now_ns=lambda: self.clock)
        self.assertEqual(reopened.snapshot(evidence_cursor), before_evidence)
        self.assertEqual(reopened.snapshot()["sources"]["github"]["payload"], payload)

    def test_noop_invalid_bindings_and_changed_identity_refuse_before_artifacts(self):
        for bindings in ({}, {"node-a": "missing.seat"},
                         {"node-a": "core.alpha", "node-b": "core.alpha"},
                         {"../node": "core.alpha"}, []):
            with self.subTest(bindings=bindings), self.assertRaises(epochs.MigrationError):
                self.plan(bindings)
        for field, value in (("project_id", "other-project"), ("namespace", "other"),
                             ("title", "Different title"), ("ttl_seconds", 30),
                             ("roster", CONFIG["roster"][:1])):
            altered = self.folder / f"changed-{field}.json"
            altered.write_text(json.dumps({**CONFIG, field: value}))
            with self.subTest(field=field), self.assertRaises(epochs.MigrationError):
                self.plan({"node-a": "core.alpha"}, altered)
        self.assertEqual(self.state()["generation"], 0)
        self.assertFalse(list(self.folder.glob("operation-*")))

    def test_offline_opt_in_and_tampered_plan_are_required(self):
        plan = self.plan({"node-a": "core.alpha"})
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(plan)
        changed = copy.deepcopy(plan)
        changed["new_config"]["ttl_seconds"] = 30
        changed["new_digest"] = s.digest(changed["new_config"])
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(changed, offline=True)
        self.assertEqual(self.state()["generation"], 0)

    def test_exact_retry_returns_recorded_receipt_and_wrong_operation_reuse_refuses(self):
        plan = self.plan({"node-a": "core.alpha"})
        receipt = epochs.commit(plan, offline=True)
        artifacts = {path.name: path.read_bytes()
                     for path in Path(plan["operation_dir"]).iterdir()}
        self.assertEqual(epochs.commit(plan, offline=True), receipt)
        self.assertEqual(self.state()["generation"], 1)
        self.assertEqual({path.name: path.read_bytes()
                          for path in Path(plan["operation_dir"]).iterdir()}, artifacts)
        altered = copy.deepcopy(plan)
        altered["new_config"]["bindings"] = {"node-a": "core.beta"}
        altered["new_digest"] = s.digest(altered["new_config"])
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(altered, offline=True)
        self.assertEqual(self.state()["active_config"]["bindings"], {"node-a": "core.alpha"})

    def test_old_marker_and_stale_handles_refuse_even_after_a_b_a(self):
        stale = self.store
        self.activate({"node-a": "core.alpha"})
        self.activate({})
        self.assertEqual(self.state()["active_digest"], s.digest(CONFIG))
        self.assertEqual(self.state()["generation"], 2)
        actions = [stale.status, stale.snapshot, lambda: stale.snapshot(0),
                   stale.snapshot_v2, stale.counters, stale.roster,
                   lambda: stale.coverage("fixture", "0.8.0a0"),
                   lambda: stale.history(0, 10), lambda: stale.ingest([self.point()])]
        for action in actions:
            with self.subTest(action=action), self.assertRaises(epochs.ConfigGenerationChanged):
                action()
        with sqlite3.connect(self.path) as connection:
            marker = connection.execute("SELECT value FROM meta WHERE key='config'").fetchone()[0]
        self.assertEqual(marker, "sentinel:config-epochs:1")
        self.assertNotEqual(marker, s.digest(CONFIG))
        self.assertEqual(s.Store(self.path, CONFIG).status()["record_count"], 0)

    def test_independent_evidence_reader_writer_refuses_old_generation(self):
        old, payload = self.add_evidence()
        self.activate({"node-a": "core.alpha"})
        self.activate({})
        with self.assertRaises(epochs.ConfigGenerationChanged):
            old.snapshot()
        with self.assertRaises(epochs.ConfigGenerationChanged):
            old.record("github", old.selections["github"], payload)
        current = evidence.EvidenceStore(self.path, SOURCES, "sentinel",
                                         now_ns=lambda: self.clock)
        self.assertEqual(current.snapshot()["sources"]["github"]["payload"], payload)

    def test_stale_plan_rejects_observation_native_and_evidence_progress(self):
        for advance in (self.ingest, self.add_native, self.add_evidence):
            with self.subTest(advance=advance):
                plan = self.plan({"node-a": "core.alpha"})
                advance()
                before = self.retained()
                with self.assertRaises(epochs.MigrationError):
                    epochs.commit(plan, offline=True)
                self.assertEqual(self.state()["generation"], 0)
                self.assertEqual(self.retained(), before)

    def test_changed_source_configuration_invalidates_preview(self):
        plan = self.plan({"node-a": "core.alpha"})
        changed = {**CONFIG, "bindings": {"node-a": "core.beta"}}
        self.config_path.write_text(json.dumps(changed))
        changed_bytes = self.config_path.read_bytes()
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(plan, offline=True)
        self.assertEqual(self.state()["generation"], 0)
        self.assertEqual(self.config_path.read_bytes(), changed_bytes)

    def test_dedupe_allocator_progress_invalidates_plan_without_new_record(self):
        row = self.point()
        self.store.ingest([row])
        plan = self.plan({"node-a": "core.alpha"})
        history = self.store.history(0, 10)
        self.store.ingest([row])
        self.assertEqual(self.store.history(0, 10), history)
        self.assertEqual(self.store.status()["cursor"], 1)
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(plan, offline=True)
        self.assertEqual(self.state()["generation"], 0)

    def test_two_competing_plans_cannot_both_commit(self):
        plans = [self.plan({"node-a": seat}) for seat in ("core.alpha", "core.beta")]
        barrier = threading.Barrier(2)

        def attempt(plan):
            barrier.wait(timeout=5)
            try:
                return epochs.commit(plan, offline=True)
            except epochs.MigrationError as error:
                return error

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, plans))
        successful = [result for result in results if isinstance(result, dict)]
        self.assertEqual(len(successful), 1, results)
        self.assertEqual(self.state()["generation"], 1)
        self.assertEqual(self.state()["active_digest"], successful[0]["new_digest"])

    def test_crash_before_transition_leaves_recoverable_prepared_operation(self):
        for stage, expected_state in (("after_plan", "uncommitted"),
                                      ("after_config", "uncommitted"),
                                      ("after_backup", "prepared"),
                                      ("before_transition", "prepared")):
            with self.subTest(stage=stage):
                bindings = {"node-a": "core.alpha"} if not self.store.config["bindings"] else {}
                plan = self.plan(bindings)

                def crash(current_stage):
                    if current_stage == stage:
                        raise RuntimeError("fixture process interruption")

                with patch.object(epochs, "_checkpoint", side_effect=crash):
                    with self.assertRaisesRegex(RuntimeError, "fixture process interruption"):
                        epochs.commit(plan, offline=True)
                self.assertEqual(self.state()["generation"], plan["expected_generation"])
                status = epochs.reconcile(self.path, plan["operation_id"],
                                          operation_dir=plan["operation_dir"])
                self.assertEqual(status["state"], expected_state)
                receipt = epochs.commit(plan, offline=True)
                self.assertEqual(receipt["state"], "committed")
                self.config_path = Path(receipt["config_path"])
                self.store = s.Store(self.path, s.load_config(self.config_path))

    def test_crash_after_transition_recovers_without_reapplying_epoch(self):
        for stage in ("after_transition", "before_receipt"):
            with self.subTest(stage=stage):
                bindings = {"node-a": "core.alpha"} if not self.store.config["bindings"] else {}
                plan = self.plan(bindings)

                def crash(current_stage):
                    if current_stage == stage:
                        raise RuntimeError("fixture committed interruption")

                with patch.object(epochs, "_checkpoint", side_effect=crash):
                    with self.assertRaisesRegex(RuntimeError, "fixture committed interruption"):
                        epochs.commit(plan, offline=True)
                generation = self.state()["generation"]
                self.assertEqual(generation, plan["expected_generation"] + 1)
                status = epochs.reconcile(self.path, plan["operation_id"])
                self.assertEqual(status["state"], "committed")
                receipt = epochs.commit(plan, offline=True)
                self.assertEqual(self.state()["generation"], generation)
                self.assertEqual(json.loads(Path(receipt["config_path"]).read_text())["bindings"], bindings)
                self.config_path = Path(receipt["config_path"])
                self.store = s.Store(self.path, s.load_config(self.config_path))

    def test_unknown_operation_never_reports_unproved_artifacts_as_prepared(self):
        status = epochs.reconcile(self.path, str(uuid.uuid4()))
        self.assertEqual(status["state"], "uncommitted")
        self.assertEqual(status["artifacts"], "unknown")
        self.assertEqual(self.state()["generation"], 0)

    def test_reconcile_without_plan_never_calls_present_unowned_files_missing(self):
        for artifact in ("config.json", "backup.sqlite3", "receipt.json"):
            with self.subTest(artifact=artifact):
                operation = self.folder / ("unowned-" + artifact)
                operation.mkdir(mode=0o700)
                existing = operation / artifact
                existing.write_bytes(b"{}\n")
                existing.chmod(0o600)
                try:
                    status = epochs.reconcile(self.path, str(uuid.uuid4()),
                                              operation_dir=operation)
                except epochs.MigrationError:
                    pass  # Refusing unowned artifacts is also a truthful result.
                else:
                    self.assertEqual(status["state"], "uncommitted")
                    self.assertEqual(status["artifacts"][artifact], "invalid")
                    self.assertEqual(status["artifacts"]["plan.json"], "missing")
                self.assertEqual(existing.read_bytes(), b"{}\n")

    def test_reconcile_rejects_relaxed_directory_permissions_and_foreign_entries(self):
        plan = self.plan({"node-a": "core.alpha"})
        epochs.commit(plan, offline=True)
        operation = Path(plan["operation_dir"])

        def assert_not_valid():
            try:
                result = epochs.reconcile(self.path, plan["operation_id"])
            except epochs.MigrationError:
                return
            self.assertFalse(all(state == "valid" for state in result["artifacts"].values()))

        operation.chmod(0o755)
        assert_not_valid()
        operation.chmod(0o700)
        foreign = operation / "unowned.txt"
        foreign.write_text("foreign content")
        assert_not_valid()
        self.assertEqual(foreign.read_text(), "foreign content")
        self.assertEqual(self.state()["generation"], 1)

    def test_inverse_rollback_keeps_later_ingestion_and_prior_epoch_replay(self):
        self.ingest()
        plan, _ = self.activate({"node-a": "core.alpha"})
        cursor = self.ingest("node-b")
        replay = self.store.snapshot(cursor)
        history = self.store.history(0, 100)
        before = self.retained()
        inverse = epochs.rollback(self.path, plan["operation_id"], self.config_path,
                                  self.folder / "inverse")
        self.assertEqual(inverse["kind"], "binding_rollback")
        self.assertEqual(inverse["rollback_of"], plan["operation_id"])
        self.assertEqual(inverse["start_seq"], cursor + 1)
        receipt = epochs.commit(inverse, offline=True)
        self.store = s.Store(self.path, s.load_config(Path(receipt["config_path"])))
        self.assertEqual(self.retained(), before)
        self.assertEqual(self.store.history(0, 100), history)
        self.assertEqual(self.store.snapshot(cursor), replay)
        self.assertIsNone(self.seat()["seat"])
        self.assertEqual(self.state()["generation"], 2)
        self.assertEqual(epochs.reconcile(self.path, plan["operation_id"])["state"], "superseded")
        self.assertEqual(self.ingest("node-b", "0"), cursor + 1)
        self.assertIsNone(self.seat(cursor + 1)["seat"])

    def test_superseded_operation_cannot_rollback_later_binding_decision(self):
        first, receipt = self.activate({"node-a": "core.alpha"})
        self.activate({"node-a": "core.beta"})
        with self.assertRaises(epochs.MigrationError):
            epochs.rollback(self.path, first["operation_id"], self.config_path,
                            self.folder / "invalid-inverse")
        self.assertEqual(self.state()["active_config"]["bindings"], {"node-a": "core.beta"})
        self.assertEqual(epochs.commit(first, offline=True), receipt)
        self.assertEqual(self.state()["generation"], 2)
        self.assertEqual(epochs.reconcile(self.path, first["operation_id"])["state"], "superseded")

    def test_rollback_plan_cannot_substitute_a_different_valid_binding_map(self):
        original, _ = self.activate({"node-a": "core.alpha"})
        inverse = epochs.rollback(self.path, original["operation_id"], self.config_path,
                                  self.folder / "tampered-inverse")
        inverse["new_config"]["bindings"] = {"node-a": "core.beta"}
        inverse["new_digest"] = s.digest(inverse["new_config"])
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(inverse, offline=True)
        self.assertEqual(self.state()["generation"], 1)
        self.assertEqual(self.state()["active_config"]["bindings"], {"node-a": "core.alpha"})

    def test_backup_contains_wal_rows_and_pretransition_configuration(self):
        with sqlite3.connect(self.path) as keeper:
            keeper.execute("PRAGMA wal_autocheckpoint=0")
            keeper.execute("BEGIN")
            self.assertEqual(keeper.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)
            self.ingest()
            self.add_native()
            self.add_evidence()
            self.assertGreater(Path(str(self.path) + "-wal").stat().st_size, 0)
            self.assertEqual(keeper.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)
            before = self.retained()
            plan = self.plan({"node-a": "core.alpha"})
            receipt = epochs.commit(plan, offline=True)
        backup = Path(receipt["backup_path"])
        self.assertEqual(self.retained(backup), before)
        with sqlite3.connect(backup) as connection:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(epochs.read_config_state(connection)["generation"], 0)
        original = s.Store(backup, CONFIG)
        self.assertEqual(original.status()["record_count"], 1)
        self.assertIsNone(original.snapshot()["seats"][0]["seat"])

    def test_foreign_directory_and_symlink_inputs_are_never_overwritten(self):
        foreign = self.folder / "foreign"
        foreign.mkdir()
        marker = foreign / "keep.txt"
        marker.write_text("not owned by this operation")
        with self.assertRaises(epochs.MigrationError):
            plan = epochs.preview(self.path, self.config_path, {"node-a": "core.alpha"}, foreign)
            epochs.commit(plan, offline=True)
        self.assertEqual(marker.read_text(), "not owned by this operation")
        linked_config = self.folder / "linked-config.json"
        linked_config.symlink_to(self.config_path)
        linked_db = self.folder / "linked.sqlite3"
        linked_db.symlink_to(self.path)
        linked_dir = self.folder / "linked-directory"
        linked_dir.symlink_to(foreign, target_is_directory=True)
        for db, config, operation in (
            (self.path, linked_config, self.folder / "link-input-config"),
            (linked_db, self.config_path, self.folder / "link-input-db"),
            (self.path, self.config_path, linked_dir),
        ):
            with self.subTest(db=db, config=config, operation=operation):
                with self.assertRaises(epochs.MigrationError):
                    plan = epochs.preview(db, config, {"node-a": "core.alpha"}, operation)
                    epochs.commit(plan, offline=True)
        self.assertEqual(self.state()["generation"], 0)
        self.assertEqual(self.config_path.read_bytes(), self.source_bytes)

    def test_replaced_artifact_symlink_refuses_retry_without_touching_target(self):
        plan = self.plan({"node-a": "core.alpha"})
        epochs.commit(plan, offline=True)
        target = self.folder / "unrelated.json"
        target.write_text("private unrelated content")
        generated = Path(plan["operation_dir"]) / "config.json"
        generated.unlink()
        generated.symlink_to(target)
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(plan, offline=True)
        self.assertEqual(target.read_text(), "private unrelated content")
        self.assertEqual(self.state()["generation"], 1)

    def test_hardlinked_input_and_existing_artifact_are_refused(self):
        linked = self.folder / "hardlinked-config.json"
        linked.hardlink_to(self.config_path)
        with self.assertRaises(epochs.MigrationError):
            self.plan({"node-a": "core.alpha"}, linked)
        linked.unlink()
        plan = self.plan({"node-a": "core.alpha"})
        epochs.commit(plan, offline=True)
        generated = Path(plan["operation_dir"]) / "config.json"
        alias = self.folder / "hardlinked-output.json"
        alias.hardlink_to(generated)
        before = alias.read_bytes()
        with self.assertRaises(epochs.MigrationError):
            epochs.commit(plan, offline=True)
        self.assertEqual(alias.read_bytes(), before)
        self.assertEqual(self.state()["generation"], 1)

    def test_atomic_publication_never_overwrites_a_racing_artifact(self):
        for artifact in ("plan.json", "config.json", "backup.sqlite3", "receipt.json"):
            with self.subTest(artifact=artifact):
                plan = self.plan({"node-a": "core.alpha"})
                target = Path(plan["operation_dir"]) / artifact
                link = os.link

                def competing_link(source, destination, **kwargs):
                    if Path(destination) == target:
                        target.write_bytes(b"competing publisher owns this file\n")
                        target.chmod(0o600)
                    return link(source, destination, **kwargs)

                with patch.object(epochs.os, "link", side_effect=competing_link):
                    with self.assertRaises(epochs.MigrationError):
                        epochs.commit(plan, offline=True)
                self.assertEqual(target.read_bytes(), b"competing publisher owns this file\n")
                self.assertEqual(self.state()["generation"], int(artifact == "receipt.json"))

    def test_interrupted_sqlite_backup_sidecars_are_preserved_and_retry_is_safe(self):
        plan = self.plan({"node-a": "core.alpha"})

        def interrupt(stage):
            if stage == "after_config":
                raise RuntimeError("fixture stops before backup")

        with patch.object(epochs, "_checkpoint", side_effect=interrupt):
            with self.assertRaises(RuntimeError):
                epochs.commit(plan, offline=True)
        operation = Path(plan["operation_dir"])
        script = """
import os, sqlite3, sys
path, mode = sys.argv[1:]
connection = sqlite3.connect(path)
os.chmod(path, 0o600)
connection.execute('PRAGMA journal_mode=' + mode)
connection.execute('CREATE TABLE interrupted(value BLOB)')
connection.commit()
connection.execute('BEGIN IMMEDIATE')
connection.execute('INSERT INTO interrupted VALUES(zeroblob(65536))')
os._exit(23)
"""
        for mode in ("DELETE", "WAL"):
            temporary = operation / (".backup." + plan["operation_id"] + "." + str(uuid.uuid4()) + ".tmp")
            child = subprocess.run([sys.executable, "-c", script, str(temporary), mode],
                                   capture_output=True, timeout=10)
            self.assertEqual(child.returncode, 23, child.stderr.decode())
            suffixes = ("-journal",) if mode == "DELETE" else ("-wal", "-shm")
            for suffix in suffixes:
                self.assertTrue(Path(str(temporary) + suffix).exists(), suffix)
        leftovers = {path: path.read_bytes() for path in operation.glob(".backup.*")}
        self.assertEqual(self.state()["generation"], 0)
        self.assertEqual(epochs.commit(plan, offline=True)["state"], "committed")
        self.assertEqual(self.state()["generation"], 1)
        for path, original in leftovers.items():
            self.assertEqual(path.read_bytes(), original, path.name)

    def test_process_exit_after_publication_link_recovers_exact_staging_twin(self):
        script = """
import json, os, pathlib, sys
sys.path.insert(0, sys.argv[1])
import config_epochs
plan = json.load(sys.stdin)
artifact = sys.argv[2]
original = os.link
def stop_after_link(source, destination, **kwargs):
    original(source, destination, **kwargs)
    if pathlib.Path(destination).name == artifact:
        os._exit(29)
config_epochs.os.link = stop_after_link
config_epochs.commit(plan, offline=True)
raise AssertionError('publication crash seam was not reached')
"""
        for artifact in ("plan.json", "config.json", "backup.sqlite3", "receipt.json"):
            with self.subTest(artifact=artifact):
                bindings = {"node-a": "core.alpha"} if not self.store.config["bindings"] else {}
                plan = self.plan(bindings)
                child = subprocess.run(
                    [sys.executable, "-c", script, str(ROOT / "tools"), artifact],
                    input=json.dumps(plan), text=True, capture_output=True, timeout=10)
                self.assertEqual(child.returncode, 29, child.stderr)
                target = Path(plan["operation_dir"]) / artifact
                self.assertEqual(target.stat().st_nlink, 2)
                expected = plan["expected_generation"] + int(artifact == "receipt.json")
                self.assertEqual(self.state()["generation"], expected)
                receipt = epochs.commit(plan, offline=True)
                self.assertEqual(target.stat().st_nlink, 1)
                self.assertEqual(self.state()["generation"], plan["expected_generation"] + 1)
                self.config_path = Path(receipt["config_path"])
                self.store = s.Store(self.path, s.load_config(self.config_path))

    def test_namespace_registry_refuses_stale_metadata_and_preserves_other_journal(self):
        other_config = {**CONFIG, "project_id": "other", "namespace": "other"}
        registry = namespaces.Registry(self.folder / "fleet", {
            "version": "1.0.0", "namespaces": [
                {"id": "fixture", "display_name": "Fixture", "config": CONFIG},
                {"id": "other", "display_name": "Other", "config": other_config},
            ],
        })
        target = registry.store("fixture")
        other = registry.store("other")
        before = other.status()
        plan = epochs.preview(target.path, self.config_path, {"node-a": "core.alpha"},
                              self.folder / "namespace-operation")
        epochs.commit(plan, offline=True)
        with self.assertRaises(epochs.ConfigGenerationChanged):
            registry.describe()
        self.assertEqual(other.status(), before)
        with self.assertRaises(epochs.ConfigGenerationChanged):
            target.status()


if __name__ == "__main__":
    unittest.main()
