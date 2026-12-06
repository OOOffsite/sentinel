"""Real DuckDB/Parquet fixtures; never migrate or archive a consumer journal."""
from contextlib import closing
import json
import inspect
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import sentinel
import tiered_archive as archive
import config_epochs
from test_module import CFG, sample
from test_native_evidence import envelope, payload

try:
    import duckdb
except ImportError:
    duckdb = None

DAY = 86400 * 10**9
NOW = 1800000000000000000


@unittest.skipUnless(duckdb is not None, "install the optional archive extra")
class TieredArchive(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="sentinel-archive-", dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.source = self.folder / "source.sqlite3"
        self.destination = self.folder / "archive"
        self.store = sentinel.Store(self.source, CFG)
        self.old = self.ingest(NOW - 9 * DAY, NOW - 9 * DAY - 1)
        self.ingest(NOW - DAY, NOW - DAY - 1, activity="idle")
        # Late/regressing receipts form noncontiguous archive ranges.
        self.ingest(NOW - 8 * DAY, NOW + DAY, activity="working")
        native = payload(NOW - DAY - 1)
        with patch.object(sentinel.time, "time_ns", return_value=NOW - DAY):
            self.store.ingest(sentinel.norm("logs", envelope(native, instance="test-instance", namespace=CFG["namespace"]), CFG["namespace"]))

    def ingest(self, received, observed, **options):
        rows = sentinel.norm("metrics", sample(observed, **options), CFG["namespace"])
        with patch.object(sentinel.time, "time_ns", return_value=received):
            self.store.ingest(rows)
        return rows

    def migrate(self, **options):
        return archive.migrate(self.source, self.destination, CFG, offline=True, now_ns=NOW, **options)

    def hot_count(self, store):
        with closing(sqlite3.connect(store.path)) as connection:
            return connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]

    def test_physical_eviction_exact_history_all_replay_and_original_preserved(self):
        original = self.source.read_bytes()
        history = self.store.history(0, 500)
        high = self.store.status()["cursor"]
        expected = [self.store.snapshot_v2(i) for i in range(high + 1)]
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            current = self.store.snapshot_v2()
            binding = self.store.binding_state("epoch", "0.8.1a0")
        migrated = self.migrate()
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.hot_count(migrated), 9)
        self.assertEqual(migrated.archive_status(NOW)["archived_rows"], 18)
        self.assertEqual(migrated.history(0, 500), history)
        self.assertEqual([migrated.snapshot_v2(i) for i in range(high + 1)], expected)
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            self.assertEqual(migrated.snapshot_v2(), current)
            self.assertEqual(migrated.binding_state("epoch", "0.8.1a0"), binding)
        self.assertEqual(migrated.status(), self.store.status())
        with self.assertRaisesRegex(ValueError, "projection version"):
            sentinel.Store(migrated.path, CFG)
        self.assertEqual(sentinel.Store(self.source, CFG).history(0, 500), history)

    def test_paging_spans_cold_hot_gaps_and_pins_high_watermark(self):
        migrated = self.migrate()
        expected = self.store.history(0, 500)["rows"]
        first = migrated.query_history(archive.HistoryQuery(CFG["project_id"], CFG["namespace"], limit=7))
        result = first["rows"]
        self.assertEqual(first["tiers"], {"cold": 7, "hot": 0})
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            migrated.ingest(sentinel.norm("metrics", sample(NOW), CFG["namespace"]))
        after = first["next_cursor"]
        while True:
            page = migrated.query_history(archive.HistoryQuery(CFG["project_id"], CFG["namespace"], after=after, limit=7, through=first["high_watermark"]))
            result.extend(page["rows"])
            if not page["has_more"]:
                break
            after = page["next_cursor"]
        self.assertEqual(result, expected)
        self.assertGreater(migrated.status()["cursor"], first["high_watermark"])

    def test_archived_retries_preserve_dedupe_cursor_holes_and_new_writes(self):
        migrated = self.migrate()
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            for store in (self.store, migrated):
                store.ingest(self.old)
                store.ingest(sentinel.norm("metrics", sample(NOW), CFG["namespace"]))
        self.assertEqual(migrated.history(0, 500), self.store.history(0, 500))
        self.assertEqual(migrated.status(), self.store.status())
        reopened = archive.ArchiveStore(self.destination, CFG)
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            reopened.ingest(self.old)
        self.assertEqual(reopened.history(0, 500), self.store.history(0, 500))

    def test_before_object_and_catalog_interruptions_resume_without_delete_first(self):
        for stage in ("before_object_publication", "after_object_publication", "after_catalog_publication", "before_eviction_commit"):
            with self.subTest(stage=stage):
                target = self.folder / stage
                def fail(actual):
                    if actual == stage:
                        raise RuntimeError("fixture interruption")
                with patch.object(archive, "_checkpoint", side_effect=fail):
                    with self.assertRaises(RuntimeError):
                        archive.migrate(self.source, target, CFG, offline=True, now_ns=NOW)
                pending = self.folder / ("." + stage + ".archive-migration")
                with closing(sqlite3.connect(pending / "journal.sqlite3")) as connection:
                    self.assertEqual(connection.execute("SELECT COUNT(*) FROM records").fetchone()[0], 27)
                recovered = archive.migrate(self.source, target, CFG, offline=True, now_ns=NOW)
                self.assertEqual(recovered.history(0, 500), self.store.history(0, 500))
                self.assertEqual(recovered.archive_status(NOW)["archived_rows"], 18)

    def test_interrupted_archive_resumes_after_intervening_ingest(self):
        migrated=self.migrate()
        old=sentinel.norm('metrics',sample(NOW-8*DAY-2),CFG['namespace'])
        with patch.object(sentinel.time,'time_ns',return_value=NOW-8*DAY):
            self.store.ingest(old);migrated.ingest(old)
        def fail(stage):
            if stage=='after_object_publication':raise RuntimeError('fixture interruption')
        with patch.object(archive,'_checkpoint',side_effect=fail),self.assertRaises(RuntimeError):migrated.archive_once(NOW)
        recent=sentinel.norm('metrics',sample(NOW-1),CFG['namespace'])
        with patch.object(sentinel.time,'time_ns',return_value=NOW):
            self.store.ingest(recent);migrated.ingest(recent)
        migrated.archive_once(NOW+1)
        self.assertEqual(migrated.history(0,500),self.store.history(0,500))

    def test_atomic_directory_publication_preserves_an_existing_empty_destination(self):
        source=self.folder/'stage';target=self.folder/'foreign';source.mkdir();target.mkdir()
        identity=target.stat().st_ino
        with self.assertRaises(archive.ArchiveUnavailable):archive._publish_directory(source,target)
        self.assertEqual(target.stat().st_ino,identity);self.assertTrue(source.exists())
        target.rmdir();archive._publish_directory(source,target);self.assertTrue(target.is_dir());self.assertFalse(source.exists())

    def test_interrupted_destination_publication_resumes_and_never_overwrites(self):
        def fail(actual):
            if actual == "before_destination_publication":
                raise RuntimeError("fixture interruption")
        with patch.object(archive, "_checkpoint", side_effect=fail):
            with self.assertRaises(RuntimeError):
                self.migrate()
        self.assertFalse(self.destination.exists())
        recovered = self.migrate()
        self.assertEqual(recovered.history(0, 500), self.store.history(0, 500))
        with self.assertRaises(ValueError):
            self.migrate()

    def test_corruption_after_publication_prevents_eviction_and_reads_fail_explicitly(self):
        saved = {}
        def corrupt(actual):
            if actual == "after_catalog_publication":
                path = next((self.folder / ".archive.archive-migration" / "archives").glob("*.parquet"))
                saved["path"], saved["bytes"] = path, path.read_bytes()
                path.write_bytes(b"broken parquet")
        with patch.object(archive, "_checkpoint", side_effect=corrupt):
            with self.assertRaisesRegex(archive.ArchiveUnavailable, "checksum"):
                self.migrate()
        pending = archive.ArchiveStore(self.folder / ".archive.archive-migration", CFG)
        self.assertEqual(self.hot_count(pending), 27)
        with self.assertRaises(archive.ArchiveUnavailable):
            pending.history(0, 1)
        with self.assertRaises(archive.ArchiveUnavailable):
            pending.snapshot()
        saved["path"].write_bytes(saved["bytes"])
        recovered = self.migrate()
        self.assertEqual(self.hot_count(recovered), 9)

    def test_missing_object_manifest_scope_and_symlink_fail_closed(self):
        migrated = self.migrate()
        obj = next(migrated.archive_dir.glob("*.parquet"))
        sidecar = obj.with_suffix(".manifest.json")
        manifest = json.loads(sidecar.read_text())
        changed = {**manifest, "namespace": "other"}
        sidecar.write_text(json.dumps(changed))
        with self.assertRaises(archive.ArchiveUnavailable):
            migrated.history(0, 500)
        sidecar.write_text(json.dumps(manifest))
        moved = obj.with_suffix(".saved")
        obj.rename(moved)
        with self.assertRaises(archive.ArchiveUnavailable):
            migrated.history(0, 500)
        obj.symlink_to(moved)
        with self.assertRaises(archive.ArchiveUnavailable):
            migrated.history(0, 500)
        self.assertEqual(self.hot_count(migrated), 9)

    def test_typed_scope_filters_bounds_and_busy_are_explicit(self):
        migrated = self.migrate()
        for options in ({"project_id": "other"}, {"namespace": "other"}, {"after": True}, {"limit": 501}, {"kind": "DROP TABLE records"}, {"node": "../../other"}, {"through": 9999}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                migrated.query_history(archive.HistoryQuery(**{"project_id": CFG["project_id"], "namespace": CFG["namespace"], **options}))
        self.assertEqual(migrated.query_history(archive.HistoryQuery(CFG["project_id"], CFG["namespace"], kind="log"))["rows"], [])
        with self.assertRaises(ValueError):
            migrated.query_history({"namespace": CFG["namespace"]})
        migrated.limits = archive.Limits(max_scan_bytes=1)
        with self.assertRaisesRegex(archive.ArchiveUnavailable, "scan bound"):
            migrated.history(0, 1)
        migrated.limits = archive.Limits(query_seconds=0.000001)
        with self.assertRaisesRegex(archive.ArchiveUnavailable, "deadline"):
            migrated.history(0, 1)
        migrated.readers.acquire(); migrated.readers.acquire()
        try:
            with self.assertRaisesRegex(archive.ArchiveUnavailable, "busy"):
                migrated.history(0, 1)
        finally:
            migrated.readers.release(); migrated.readers.release()

    def test_clock_regression_and_exact_seven_day_boundary_do_not_accelerate(self):
        migrated = self.migrate()
        state = migrated.archive_once(NOW - DAY)
        self.assertTrue(state["clock_regressed"])
        self.assertEqual(state["catalog_generation"], 1)
        self.assertEqual(self.hot_count(migrated), 9)
        # The remaining rows arrived exactly seven days before this clock.
        state = migrated.archive_once(NOW + 6 * DAY)
        self.assertEqual(state["hot_rows"], 9)
        state = migrated.archive_once(NOW + 6 * DAY + 1)
        self.assertEqual(state["hot_rows"], 0)
        self.assertEqual(state["archived_rows"], 27)
        self.assertEqual(state["cold_purge"], "disabled")

    def test_rollback_custody_wrong_config_and_source_change_refuse(self):
        with self.assertRaises(ValueError):
            archive.migrate(self.source, self.destination, CFG)
        changed = {**CFG, "namespace": "other"}
        with self.assertRaises(ValueError):
            archive.migrate(self.source, self.folder / "wrong", changed, offline=True, now_ns=NOW)
        original = archive._source_signature
        calls = 0
        def changed(source, limits):
            nonlocal calls
            calls += 1
            value = original(source, limits)
            return value if calls == 1 else {**value, "main": "0" * 64}
        with patch.object(archive, "_source_signature", side_effect=changed):
            with self.assertRaisesRegex(archive.ArchiveUnavailable, "source changed"):
                self.migrate()
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.store.status()["record_count"], 27)

    def test_offline_copy_holds_source_writer_lock_and_contracts_validate(self):
        checked = []
        def observe(stage):
            if stage == "before_object_publication":
                with closing(sqlite3.connect(self.source, timeout=.01)) as writer:
                    with self.assertRaises(sqlite3.OperationalError):
                        writer.execute("BEGIN IMMEDIATE")
                checked.append(stage)
        with patch.object(archive, "_checkpoint", side_effect=observe):
            migrated = self.migrate()
        self.assertEqual(checked, ["before_object_publication"])
        values = {
            "archive-manifest": json.loads(next(migrated.archive_dir.glob("*.manifest.json")).read_text()),
            "archive-history": migrated.query_history(archive.HistoryQuery(CFG["project_id"], CFG["namespace"])),
            "archive-status": migrated.archive_status(NOW),
        }
        for name, value in values.items():
            Draft202012Validator(json.loads((ROOT / "contracts" / (name + ".schema.json")).read_text())).validate(value)

    def test_binding_epoch_replay_semantics_survive_archive(self):
        config_path = self.folder / "config.json"
        config_path.write_text(json.dumps(CFG))
        plan = config_epochs.preview(self.source, config_path, {}, self.folder / "binding-migration")
        receipt = config_epochs.commit(plan, offline=True)
        changed = sentinel.load_config(Path(receipt["config_path"]))
        source = sentinel.Store(self.source, changed)
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            source.ingest(sentinel.norm("metrics", sample(NOW), CFG["namespace"]))
        migrated = archive.migrate(self.source, self.destination, changed, offline=True, now_ns=NOW)
        for cursor in (0, 1, 27, 28, 36):
            self.assertEqual(migrated.snapshot_v2(cursor), source.snapshot_v2(cursor))
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            self.assertEqual(migrated.binding_state("epoch", "0.8.1a0"), source.binding_state("epoch", "0.8.1a0"))
        with self.assertRaisesRegex(config_epochs.MigrationError,"archive-aware"):
            config_epochs.preview(migrated.path, Path(receipt["config_path"]), CFG["bindings"], self.folder / "unsupported-next-migration")
        self.assertEqual(migrated.snapshot_v2(1), source.snapshot_v2(1))

    def test_legacy_binding_migration_cannot_commit_after_hot_eviction(self):
        migrated = self.migrate()
        path = self.folder / "config.json"
        path.write_text(json.dumps(CFG))
        with self.assertRaisesRegex(config_epochs.MigrationError,"archive-aware"):
            config_epochs.preview(migrated.path, path, {}, self.folder / "unsupported-binding-change")
        with closing(sqlite3.connect(migrated.path)) as c:
            with self.assertRaises(sqlite3.IntegrityError):c.execute("UPDATE meta SET value=? WHERE key='config'",("foreign",))
        self.assertEqual(migrated.snapshot_v2(1), self.store.snapshot_v2(1))

    @unittest.skipUnless("task_config" in inspect.signature(sentinel.Store).parameters, "requires integrated task Store")
    def test_optional_task_and_metric_detail_tables_remain_hot_and_ingest_is_forwarded(self):
        sys.path.insert(0, str(sentinel.ROOT / "tests"))
        from test_task_evidence import CFG as task_config, sample as task_sample
        from test_source_coverage import histogram_payload
        import task_evidence
        source = sentinel.Store(self.source, CFG, task_config=task_config, metric_details=True)
        detail = task_evidence.metric_details("metrics", histogram_payload(9, [0,3,0,0,0,0,0,0,0,0,0]), CFG["namespace"], "test-instance")[0]
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            source.ingest([], tasks=[task_sample()], details=[detail])
        migrated = archive.migrate(self.source, self.destination, CFG, task_config=task_config,
                                   metric_details=True, offline=True, now_ns=NOW)
        self.assertEqual(migrated.tasks.history(), source.tasks.history())
        self.assertEqual(migrated.metric_details(), source.metric_details())
        self.assertTrue(migrated.capture_metric_details)
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            migrated.ingest(self.old, tasks=[task_sample()], details=[detail])
        self.assertEqual(migrated.tasks.counters(), source.tasks.counters())
        self.assertEqual(migrated.metric_details(), source.metric_details())


if __name__ == "__main__":
    unittest.main(verbosity=2)
