"""Independent binding-state regressions using disposable receiver journals.

These tests distinguish applied mapping, original samples and owner authority.
No exporter, native harness, provider or existing receiver is contacted.
"""
from contextlib import closing, contextmanager
import copy
import http.client
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import binding_state
import config_epochs as epochs
import namespaces
import sentinel
import test_native_evidence as native

SECOND = 10**9
T = 1_800_000_000 * SECOND
EPOCH = "1" * 32
VERSION = "0.8.0a0"
FIELDS = ("presence", "activity", "needs_input")
CONFIG = {
    "version": "1.1.0", "project_id": "binding-fixture", "title": "Binding fixture",
    "namespace": "fixture", "ttl_seconds": 90,
    "bindings": {"node-a": "core.alpha"},
    "roster": [
        {"seat": "core.alpha", "team": "core", "runtime": "codex"},
        {"seat": "core.beta", "team": "core", "runtime": "claude-code"},
    ],
}


def point(field, observed, label=None, value="1", node="node-a", namespace="fixture"):
    data = {"node_id": node, "runtime": "codex"}
    if label is not None:
        data["label"] = label
    return {"kind": "metric", "namespace": namespace, "instance": "fixture-instance",
            "observed_ns": str(observed), "name": "openrig.seat." + field,
            "value": value, "data": data}


def sample(observed, node="node-a"):
    return [point("presence", observed, "running", node=node),
            point("presence", observed, "stopped", "0", node),
            point("activity", observed, "working", node=node),
            point("activity", observed, "idle", "0", node),
            point("needs_input", observed, value="0", node=node)]


class BindingFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(
            prefix="sentinel-binding-independent-", dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "journal.sqlite3"
        self.config_path = self.folder / "config.json"
        self.config_path.write_text(json.dumps(CONFIG))
        self.clock = T
        clock = patch.object(sentinel.time, "time_ns", side_effect=lambda: self.clock)
        clock.start()
        self.addCleanup(clock.stop)
        self.store = sentinel.Store(self.path, CONFIG)
        self.operations = 0

    def ingest(self, rows, received=None):
        if received is not None:
            self.clock = received
        self.store.ingest(rows)
        return self.store.status()["cursor"]

    def plan(self, bindings):
        self.operations += 1
        return epochs.preview(self.path, self.config_path, bindings,
                              self.folder / f"migration-{self.operations}")

    def migrate(self, bindings):
        receipt = epochs.commit(self.plan(bindings), offline=True)
        self.config_path = Path(receipt["config_path"])
        self.store = sentinel.Store(self.path, sentinel.load_config(self.config_path))
        return receipt

    def frame(self, now=None, store=None):
        if now is not None:
            self.clock = now
        return (store or self.store).binding_state(EPOCH, VERSION)

    def sql(self, statement, args=()):
        with sqlite3.connect(self.path) as connection:
            return connection.execute(statement, args).fetchall()

    def durable(self):
        with sqlite3.connect(self.path) as connection:
            return "\n".join(connection.iterdump())

    def validate(self, frame):
        schema = json.loads((ROOT / "contracts/binding-state.schema.json").read_text())
        Draft202012Validator(schema).validate(frame)

    def row(self, frame=None):
        return (frame or self.frame())["bindings"][0]

    def support(self, frame):
        return {field: frame["bindings"][0]["fields"][field]["support"] for field in FIELDS}

    def corrupt_epoch(self, assignments, values):
        """Simulate external replacement, restoring the fixture's normal schema."""
        with sqlite3.connect(self.path) as connection:
            trigger = connection.execute("SELECT sql FROM sqlite_master WHERE name=?",
                                         ("sentinel_config_epochs_no_update",)).fetchone()[0]
            connection.execute("DROP TRIGGER sentinel_config_epochs_no_update")
            connection.execute("UPDATE sentinel_config_epochs SET " + assignments + " WHERE generation=1", values)
            connection.execute(trigger)


class AppliedMapping(BindingFixture):
    def test_empty_baseline_includes_unobserved_bindings_without_owner_authority(self):
        frame = self.frame()
        self.validate(frame)
        self.assertEqual(frame["observation_cursor"], 0)
        self.assertEqual(frame["configuration"], {
            "schema_version": "1.1.0", "generation": 0, "digest": sentinel.digest(CONFIG),
            "effective_from_seq": 0, "origin": "startup_baseline", "operation_id": None,
            "ttl_seconds": 90,
        })
        self.assertEqual(frame["producer"], {
            "state": "absent", "instance": None, "metric_source_boot": None})
        self.assertEqual(frame["external_lineage"], {
            "state": "unavailable", "reason": "not_collected", "declaration_digest": None,
            "source_map_digest": None, "owner_witness": None,
        })
        row = self.row(frame)
        self.assertEqual((row["node_id"], row["seat"]), ("node-a", "core.alpha"))
        self.assertFalse(row["observed"])
        self.assertIsNone(row["sample_ns"])
        for field in row["fields"].values():
            self.assertEqual((field["value"], field["reason"]), ("unknown", "no_sample"))
            self.assertEqual(field["support"], [])
            self.assertIsNone(field["source_ns"])
            self.assertIsNone(field["blocker"])

    def test_remapping_without_ingest_preserves_every_original_sample(self):
        cursor = self.ingest(sample(T))
        original = self.frame()
        retained = self.store.history(0, 100)
        receipt = self.migrate({"node-a": "core.beta"})
        current = self.frame(T + SECOND)
        self.validate(current)
        self.assertEqual(current["observation_cursor"], cursor)
        self.assertEqual(self.store.history(0, 100), retained)
        self.assertEqual(current["configuration"]["effective_from_seq"], cursor + 1)
        self.assertEqual(current["configuration"]["operation_id"], receipt["operation_id"])
        self.assertEqual(self.row(current)["seat"], "core.beta")
        self.assertEqual(self.row(current)["runtime"], "codex")
        self.assertEqual(self.row(current)["declared_runtime"], "claude-code")
        for field, old_points in self.support(original).items():
            expected = [{**p, "received_under_current_config": False} for p in old_points]
            self.assertEqual(self.support(current)[field], expected)
        self.assertEqual(current["external_lineage"], original["external_lineage"])

    def test_aba_requires_new_generation_even_when_digest_and_cursor_repeat(self):
        self.ingest(sample(T))
        original_store, original = self.store, self.frame()
        self.migrate({"node-a": "core.beta"})
        middle_store = self.store
        self.migrate({"node-a": "core.alpha"})
        current = self.frame()
        self.assertEqual(current["configuration"]["digest"], original["configuration"]["digest"])
        self.assertEqual(current["configuration"]["generation"], 2)
        self.assertEqual(current["observation_cursor"], original["observation_cursor"])
        for stale in (original_store, middle_store):
            with self.assertRaises(sqlite3.Error):
                self.frame(store=stale)

    def test_empty_migrations_share_a_boundary_without_creating_a_sample(self):
        self.migrate({"node-a": "core.beta"})
        receipt = self.migrate({"node-a": "core.alpha"})
        frame = self.frame()
        self.assertEqual(frame["configuration"]["generation"], 2)
        self.assertEqual(frame["configuration"]["effective_from_seq"], 1)
        self.assertEqual(receipt["start_seq"], 1)
        self.assertEqual(frame["observation_cursor"], 0)
        self.assertFalse(self.row(frame)["observed"])

    def test_duplicate_allocator_holes_do_not_change_migration_boundary(self):
        cursor = self.ingest(sample(T))
        self.ingest(sample(T))
        allocator = self.sql("SELECT seq FROM sqlite_sequence WHERE name='records'")[0][0]
        self.assertGreater(allocator, cursor)
        self.migrate({"node-a": "core.beta"})
        self.assertEqual(self.frame()["configuration"]["effective_from_seq"], cursor + 1)

    def test_post_boundary_receipt_keeps_older_source_time(self):
        self.clock = T + 100 * SECOND
        self.migrate({"node-a": "core.beta"})
        self.ingest(sample(T), received=T + 101 * SECOND)
        frame = self.frame(T + 102 * SECOND)
        row = self.row(frame)
        self.assertEqual(row["presence"], "unknown")
        for field in row["fields"].values():
            self.assertEqual(field["reason"], "stale")
            for support in field["support"]:
                self.assertTrue(support["received_under_current_config"])
                self.assertEqual(support["observed_ns"], str(T))
                self.assertEqual(support["received_ns"], str(T + 101 * SECOND))

    def test_partial_post_boundary_cohort_preserves_old_zero_evidence(self):
        self.ingest(sample(T))
        self.migrate({"node-a": "core.beta"})
        newer = point("presence", T, "running")
        newer["data"]["runtime"] = "pi"  # distinct point at the same source timestamp
        self.ingest([newer], received=T + SECOND)
        row = self.row()
        self.assertEqual(row["presence"], "running")
        support = {p["label"]: p for p in row["fields"]["presence"]["support"]}
        self.assertTrue(support["running"]["received_under_current_config"])
        self.assertFalse(support["stopped"]["received_under_current_config"])
        self.assertEqual(support["stopped"]["value"], "0")
        self.assertEqual(support["stopped"]["received_ns"], str(T))
        self.assertEqual(support["running"]["observed_ns"], support["stopped"]["observed_ns"])

    def test_migration_during_held_read_returns_one_coherent_old_frame(self):
        self.ingest(sample(T))
        before = self.frame()
        original_db = self.store.db
        plan = self.plan({"node-a": "core.beta"})
        committed = []

        @contextmanager
        def migrate_after_read_snapshot(*args, **kwargs):
            with original_db(*args, **kwargs) as connection:
                if not committed:
                    committed.append(epochs.commit(plan, offline=True))
                yield connection

        with patch.object(self.store, "db", migrate_after_read_snapshot):
            during = self.frame()
        self.assertEqual(during, before)
        with self.assertRaises(sqlite3.Error):
            self.frame()
        self.config_path = Path(committed[0]["config_path"])
        reopened = sentinel.Store(self.path, sentinel.load_config(self.config_path))
        after = self.frame(store=reopened)
        self.assertEqual(after["configuration"]["generation"], 1)
        self.assertEqual(self.row(after)["seat"], "core.beta")
        self.assertEqual(after["observation_cursor"], before["observation_cursor"])

    def test_same_generation_config_replacement_is_refused(self):
        self.migrate({"node-a": "core.beta"})
        changed = {**self.store.config, "bindings": {"node-a": "core.alpha"}}
        self.corrupt_epoch("config_json=?,config_digest=?",
                           (sentinel.canon(changed), sentinel.digest(changed)))
        with self.assertRaises(sqlite3.Error):
            self.frame()

    def test_same_generation_boundary_rewrite_cannot_promote_retained_samples(self):
        cursor = self.ingest(sample(T))
        self.migrate({"node-a": "core.beta"})
        frame = self.frame()
        self.assertEqual(frame["configuration"]["effective_from_seq"], cursor + 1)
        self.assertFalse(any(p["received_under_current_config"]
                             for points in self.support(frame).values() for p in points))
        self.corrupt_epoch("start_seq=?", (1,))
        with self.assertRaises(sqlite3.Error):
            self.frame()

    def test_same_generation_operation_rewrite_cannot_replace_applied_provenance(self):
        self.migrate({"node-a": "core.beta"})
        self.corrupt_epoch("operation_id=?", ("11111111-1111-4111-8111-111111111111",))
        with self.assertRaises(sqlite3.Error):
            self.frame()


class OriginalEvidence(BindingFixture):
    def test_fresh_activity_cannot_hide_stale_presence(self):
        self.ingest(sample(T))
        self.ingest([point("activity", T + 91 * SECOND, "working")],
                    received=T + 91 * SECOND)
        row = self.row()
        self.assertEqual((row["presence"], row["activity"]), ("unknown", "unknown"))
        self.assertEqual(row["sample_ns"], str(T + 91 * SECOND))
        presence, activity = row["fields"]["presence"], row["fields"]["activity"]
        self.assertEqual((presence["source_ns"], presence["reason"]), (str(T), "stale"))
        self.assertEqual((activity["source_ns"], activity["reason"]),
                         (str(T + 91 * SECOND), "fresh"))
        self.assertTrue(activity["suppressed_by_presence"])

    def test_full_equal_time_cohort_explains_null_and_ambiguity(self):
        for index, (values, reason) in enumerate((
            (("1", "1", "0"), "ambiguous"),
            (("0", "0", "0"), "ambiguous"),
            (("1", "0", None), "null_value"),
        )):
            with self.subTest(values=values):
                store = sentinel.Store(self.folder / f"cohort-{index}.sqlite3", CONFIG)
                labels = ("running", "stopped", "exited")
                store.ingest([point("presence", T, label, value)
                              for label, value in zip(labels, values)])
                frame = self.frame(store=store)
                self.validate(frame)
                field = self.row(frame)["fields"]["presence"]
                self.assertEqual((field["value"], field["reason"]), ("unknown", reason))
                self.assertEqual({p["label"]: p["value"] for p in field["support"]},
                                 dict(zip(labels, values)))
                self.assertEqual(len(field["support"]), 3)

    def test_latest_future_blocker_survives_wall_time_and_duplicate_retry(self):
        self.ingest(sample(T))
        future = point("activity", T + 10 * SECOND, "idle")
        cursor = self.ingest([future], received=T + SECOND)
        before = self.row()["fields"]["activity"]
        self.assertEqual(before["blocker"]["seq"], cursor)
        self.assertEqual(before["blocker"]["received_ns"], str(T + SECOND))
        self.assertEqual(before["blocker"]["observed_ns"], str(T + 10 * SECOND))
        self.assertEqual({p["observed_ns"] for p in before["support"]}, {str(T)})
        self.assertEqual(self.ingest(sample(T), received=T + 20 * SECOND), cursor)
        after = self.row()["fields"]["activity"]
        self.assertEqual((after["value"], after["reason"]), ("unknown", "future_at_receipt"))
        self.assertEqual(after["blocker"], before["blocker"])
        self.assertEqual(after["support"], before["support"])
        self.ingest([point("activity", T + 21 * SECOND, "working")],
                    received=T + 21 * SECOND)
        recovered = self.row()["fields"]["activity"]
        self.assertIsNone(recovered["blocker"])
        self.assertEqual(recovered["value"], "working")

    def test_latest_inserted_blocker_wins_over_larger_receipt_time(self):
        self.ingest(sample(T + 10 * SECOND), received=T + 10 * SECOND)
        cursor = self.ingest([point("activity", T + 6 * SECOND, "idle")],
                             received=T + 5 * SECOND)
        field = self.row(self.frame(T + 11 * SECOND))["fields"]["activity"]
        self.assertEqual(field["blocker"]["seq"], cursor)
        self.assertEqual(field["reason"], "future_at_receipt")
        self.assertEqual(field["support"][0]["received_ns"], str(T + 10 * SECOND))

    def test_log_advancing_cursor_does_not_advance_any_seat_sample(self):
        self.ingest(sample(T))
        before = self.frame()
        self.ingest([{"kind": "log", "namespace": "fixture", "instance": "fixture-instance",
                      "observed_ns": str(T + SECOND), "name": "openrig.telemetry.gap",
                      "value": None, "data": {"label": "boot_boundary_history_unverified"}}],
                    received=T + SECOND)
        after = self.frame()
        self.assertGreater(after["observation_cursor"], before["observation_cursor"])
        self.assertEqual(self.row(after), self.row(before))

    def test_new_native_boot_is_never_attached_to_ordinary_gauges(self):
        self.ingest(sample(T))
        before = self.row()
        for offset, boot in ((1, "boot-a"), (2, "boot-b")):
            rows = sentinel.norm("logs", native.envelope(native.payload(T + offset, boot)), "fixture")
            self.ingest(rows, received=T + offset)
        frame = self.frame()
        self.assertEqual(self.store.snapshot_v2()["native"]["payload"]["source_boot"], "boot-b")
        self.assertIsNone(frame["producer"]["metric_source_boot"])
        self.assertEqual(self.row(frame), before)
        self.assertEqual(frame["external_lineage"]["state"], "unavailable")

    def test_ttl_boundary_and_future_read_keep_exact_nanosecond_strings(self):
        self.ingest(sample(T))
        self.assertEqual(self.row(self.frame(T + 90 * SECOND))["presence"], "running")
        self.assertEqual(self.row(self.frame(T + 90 * SECOND + 1))["presence"], "unknown")
        future = self.row(self.frame(T - 1))["fields"]["presence"]
        self.assertEqual((future["value"], future["reason"]), ("unknown", "future_at_read"))
        self.assertEqual({p["observed_ns"] for p in future["support"]}, {str(T)})

    def test_reads_do_not_mutate_any_journal_table_or_legacy_projection(self):
        self.ingest(sample(T))
        self.migrate({"node-a": "core.beta"})
        self.ingest([point("needs_input", T + 10 * SECOND, value="1")], received=T + SECOND)
        self.clock = T + 2 * SECOND
        before, legacy = self.durable(), self.store.snapshot_v2()
        for _ in range(3):
            self.validate(self.frame())
        self.assertEqual(self.durable(), before)
        self.assertEqual(self.store.snapshot_v2(), legacy)

    def test_bound_rows_only_and_bounded_index_work_with_large_unmapped_history(self):
        self.ingest([point("needs_input", T, node=f"unmapped-{i}") for i in range(1500)])
        self.ingest(sample(T))
        original_db = self.store.db
        steps = 0

        @contextmanager
        def budgeted(*args, **kwargs):
            with original_db(*args, **kwargs) as connection:
                def progress():
                    nonlocal steps
                    steps += 100
                    return int(steps > 5000)
                connection.set_progress_handler(progress, 100)
                yield connection

        with patch.object(self.store, "db", budgeted):
            frame = self.frame()
        self.assertEqual([row["node_id"] for row in frame["bindings"]], ["node-a"])
        self.assertEqual(self.row(frame)["presence"], "running")
        self.assertLessEqual(steps, 5000)

    def test_response_budget_refuses_without_partial_success(self):
        self.ingest(sample(T))
        before = self.durable()
        with patch.object(binding_state, "MAX_RESPONSE_BYTES", 32):
            with self.assertRaises(sqlite3.Error):
                self.frame()
        self.assertEqual(self.durable(), before)

    def test_oversized_corrupt_retained_record_is_refused(self):
        self.ingest(sample(T))
        self.sql("UPDATE records SET record=? WHERE seq=1", ("x" * 5000,))
        with self.assertRaises(sqlite3.Error):
            self.frame()

    def test_unrepresentable_cursor_is_refused(self):
        self.ingest(sample(T))
        self.sql("UPDATE sentinel_state SET cursor=? WHERE id=1", (2**53,))
        with self.assertRaises(sqlite3.Error):
            self.frame()

    def test_maximum_binding_set_is_complete_and_deterministically_ordered(self):
        roster = [{"seat": f"core.seat-{index:03}", "team": "core", "runtime": "codex"}
                  for index in range(128)]
        config = {**CONFIG, "roster": roster,
                  "bindings": {f"node-{index:03}": row["seat"]
                               for index, row in reversed(list(enumerate(roster)))}}
        store = sentinel.Store(self.folder / "maximum.sqlite3", config)
        store.ingest([point("needs_input", T, node=f"node-{index:03}") for index in range(127)])
        frame = self.frame(store=store)
        self.validate(frame)
        self.assertEqual([row["node_id"] for row in frame["bindings"]], sorted(config["bindings"]))
        self.assertEqual(len(frame["bindings"]), 128)
        self.assertFalse(frame["bindings"][-1]["observed"])
        self.assertTrue(all(row["observed"] for row in frame["bindings"][:-1]))

    def test_closed_schema_refuses_imported_owner_claims_and_unsafe_revisions(self):
        self.ingest(sample(T))
        frame = self.frame()
        self.validate(frame)
        changed = copy.deepcopy(frame)
        changed["external_lineage"]["owner_witness"] = {"bindingAuthorized": True}
        with self.assertRaises(ValidationError):
            self.validate(changed)
        for cursor in (True, 2**53):
            changed = {**frame, "observation_cursor": cursor}
            with self.subTest(cursor=cursor), self.assertRaises(ValidationError):
                self.validate(changed)


@contextmanager
def isolated_receiver(folder, config, shared=False):
    """Own the subprocess and loopback fixture from startup through teardown."""
    source = folder / ("registry.json" if shared else "receiver.json")
    source.write_text(json.dumps(config))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-B", str(ROOT / "tools/sentinel.py")]
    if shared:
        command += ["serve-namespaces", "--registry", str(source),
                    "--data-dir", str(folder / "namespaces")]
        ready = "/api/v1/namespaces"
    else:
        command += ["serve", "--config", str(source), "--db", str(folder / "http.sqlite3")]
        ready = "/api/v1/status"
    command += ["--port", str(port)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def request(path, headers=None):
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=3)) as connection:
            connection.request("GET", path, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()

    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(process.communicate()[1].decode())
            try:
                if request(ready)[0] == 200:
                    break
            except OSError:
                time.sleep(0.01)
        else:
            raise AssertionError("isolated fixture startup timed out")
        yield request
    finally:
        process.terminate()
        process.communicate(timeout=5)


class BindingHTTP(BindingFixture):
    def test_local_current_only_route_rejects_all_query_selectors_and_foreign_origin(self):
        with isolated_receiver(self.folder, CONFIG) as request:
            code, body = request("/api/v3/binding-state")
            self.assertEqual(code, 200)
            frame = json.loads(body)
            self.validate(frame)
            self.assertEqual(frame["project_id"], CONFIG["project_id"])
            for suffix in ("?", "?at=0", "?at=", "?cursor=0", "?unknown=", "?unknown",
                           "?namespace=other", "?project_id=other", "?at=0&at=1"):
                with self.subTest(suffix=suffix):
                    self.assertEqual(request("/api/v3/binding-state" + suffix)[0], 400)
            self.assertEqual(request("/api/v3/binding-state",
                                     {"Origin": "https://unrelated.example"})[0], 403)
            self.assertEqual(request("/api/v3/namespaces/fixture/binding-state")[0], 404)
            self.assertEqual(request("/api/v1/snapshot?at=0")[0], 200)

    def test_namespaced_route_keeps_overlapping_ids_isolated_and_never_falls_back(self):
        config = {"version": "1.0.0", "namespaces": [
            {"id": "alpha", "display_name": "Alpha", "config": {
                **CONFIG, "namespace": "alpha", "project_id": "project-alpha"}},
            {"id": "beta", "display_name": "Beta", "config": {
                **CONFIG, "namespace": "beta", "project_id": "project-beta",
                "bindings": {"node-a": "core.beta"}}},
        ]}
        registry = namespaces.Registry(self.folder / "namespaces", config)
        registry.store("alpha").ingest([point("needs_input", T, value="1", namespace="alpha")])
        registry.store("beta").ingest([point("needs_input", T, value="0", namespace="beta")])
        with isolated_receiver(self.folder, config, shared=True) as request:
            for namespace, seat, value in (("alpha", "core.alpha", "1"),
                                           ("beta", "core.beta", "0")):
                code, body = request(f"/api/v3/namespaces/{namespace}/binding-state")
                self.assertEqual(code, 200)
                frame = json.loads(body)
                self.validate(frame)
                self.assertEqual(frame["namespace"], namespace)
                self.assertEqual(frame["project_id"], "project-" + namespace)
                self.assertEqual(self.row(frame)["seat"], seat)
                self.assertEqual(self.row(frame)["fields"]["needs_input"]["support"][0]["value"], value)
                for suffix in ("?", "?at=", "?unknown=", "?namespace=beta"):
                    with self.subTest(namespace=namespace, suffix=suffix):
                        self.assertEqual(request(f"/api/v3/namespaces/{namespace}/binding-state" + suffix)[0], 400)
            for path in ("/api/v3/binding-state", "/api/v3/namespaces/missing/binding-state",
                         "/api/v3/namespaces/ALPHA/binding-state",
                         "/api/v3/namespaces/alpha%2Fbeta/binding-state",
                         "/api/v3/namespaces/alpha/binding-state/extra"):
                with self.subTest(path=path):
                    self.assertNotEqual(request(path)[0], 200)


if __name__ == "__main__":
    unittest.main()
