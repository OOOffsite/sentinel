"""Offline command qualification using disposable journals and real Parquet."""
from contextlib import closing, redirect_stderr, redirect_stdout
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import archive_cli as cli
import sentinel
from test_module import CFG, sample


class ArchiveFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="sentinel-archive-cli-", dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.config = self.write("config.json", CFG)
        self.source = self.folder / "original.sqlite3"
        self.destination = self.folder / "archive-store"

    def write(self, name, value):
        path = self.folder / name
        path.write_text(json.dumps(value))
        return path

    def args(self, command, *extra):
        selection = ["--source", str(self.source), "--destination", str(self.destination)] if command == "migrate" else ["--directory", str(self.destination)]
        return [command, "--offline", "--config", str(self.config), *selection, *extra]

    def invoke(self, args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            try:
                code = cli.main(args)
            except SystemExit as error:
                code = error.code
        return code, output.getvalue(), errors.getvalue()


class Commands(ArchiveFixture):
    def test_acknowledgment_config_and_explicit_paths_required(self):
        for command in ("migrate", "status", "archive-once", "history"):
            for flag in ("--offline", "--config", "--source" if command == "migrate" else "--directory"):
                with self.subTest(command=command, flag=flag):
                    args = self.args(command)
                    index = args.index(flag)
                    del args[index:index + (1 if flag == "--offline" else 2)]
                    with patch.object(cli.archive, "migrate") as migrate, patch.object(cli.archive, "ArchiveStore") as store:
                        code, output, errors = self.invoke(args)
                    self.assertEqual(code, 2)
                    self.assertEqual(output, "")
                    self.assertIn(flag, errors)
                    migrate.assert_not_called()
                    store.assert_not_called()

    def test_no_clock_scheduler_network_or_sql_override(self):
        for flag in ("--now", "--now-ns", "--archive-interval", "--port", "--sql", "--force"):
            code, output, _ = self.invoke(self.args("archive-once", flag, "1"))
            self.assertEqual((code, output), (2, ""))
        self.assertFalse(self.destination.exists())

    def test_bounded_query_rejected_before_open(self):
        for extra in (("--limit", "0"), ("--limit", "501"), ("--after", "-1"),
                      ("--after", str(cli.archive.MAX_INTEGER + 1)), ("--after", "10", "--through", "9"),
                      ("--kind", "sql"), ("--node", "invalid node")):
            with self.subTest(extra=extra), patch.object(cli.archive, "ArchiveStore") as store:
                code, output, _ = self.invoke(self.args("history", *extra))
                self.assertEqual((code, output), (2, ""))
                store.assert_not_called()

    def test_invalid_config_has_no_store_effect_or_source_details(self):
        malformed = ('{"secret":"PRIVATE_SENTINEL","secret":"duplicate"}', '{"a":NaN}', '{"a":1e999}', '[]', '{', '{"project_id":"wrong"}')
        for raw in malformed:
            with self.subTest(raw=raw), patch.object(cli.archive, "ArchiveStore") as store:
                self.config.write_text(raw)
                code, output, errors = self.invoke(self.args("status"))
                self.assertEqual((code, output), (2, ""))
                self.assertEqual(json.loads(errors), {"error": "invalid_configuration_or_query"})
                store.assert_not_called()
        self.config.write_bytes(b" " * (cli.MAX_CONFIG_BYTES + 1))
        self.assertEqual(self.invoke(self.args("status"))[0], 2)

    def test_config_links_directories_and_fifo_refused(self):
        for kind in ("link", "directory", "fifo", "parent-link"):
            with self.subTest(kind=kind):
                path = self.folder / kind
                if kind == "link":
                    path.symlink_to(self.config)
                elif kind == "directory":
                    path.mkdir()
                elif kind == "fifo":
                    os.mkfifo(path)
                else:
                    path.symlink_to(self.folder, target_is_directory=True)
                    path = path / "config.json"
                args = self.args("status")
                args[args.index("--config") + 1] = str(path)
                # A subprocess deadline proves a FIFO cannot block the command.
                result = subprocess.run([sys.executable, str(ROOT / "tools/archive_cli.py"), *args], capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 2, result.stderr.decode())
                self.assertEqual(result.stdout, b"")

    def selections(self, include_task=False):
        values = {
            "evidence_config": {"schema_version": "1.0.0", "project_id": CFG["project_id"], "sources": {}},
            "recovery_config": {"schema": "sentinel.recovery-evidence-config/1", "project_id": CFG["project_id"],
                                "state_path": "/unread-fixture/state.json", "receipts_path": "/unread-fixture/recovery-receipts.jsonl",
                                "services": [{"service_id": "receiver", "declaration_sha256": "a" * 64}], "ttl_seconds": 60},
            "fleet_config": {"schema_version": "sentinel.fleet-config/1", "project_id": CFG["project_id"], "namespace": CFG["namespace"],
                             "instance_id": "test-instance", "rig_id": "rig-a", "rig_name": "rig-a", "native_origin": "http://127.0.0.1:43100",
                             "skill_ids": [], "plugin_ids": [], "ttl_seconds": 60, "max_nodes": 128, "max_edges": 512, "max_catalog": 256},
        }
        if include_task:
            values["task_config"] = {"schema_version": "sentinel.task-evidence-config/1", "project_id": CFG["project_id"],
                                     "namespace": CFG["namespace"], "instance_id": "test-instance", "rig_id": "rig-a", "rig_name": "rig-a",
                                     "root_ids": ["root-a"], "max_nodes": 128, "max_depth": 8, "max_pages": 2,
                                     "ttl_seconds": 60, "collect_events": False, "collect_tenures": False}
        flags = []
        for key, value in values.items():
            flags += ["--" + key.replace("_", "-"), str(self.write(key + ".json", value))]
        return values, [*flags, "--metric-details", "--recovery-interval", "57"]

    def assert_selections_forwarded(self, include_task):
        values, flags = self.selections(include_task)
        for command in ("migrate", "status", "archive-once", "history"):
            with self.subTest(command=command):
                instance = Mock()
                instance.archive_status.return_value = {"catalog_generation": 0}
                instance.archive_once.return_value = {"catalog_generation": 1}
                instance.query_history.return_value = {"rows": [], "next_cursor": 0}
                name = "migrate" if command == "migrate" else "ArchiveStore"
                with patch.object(cli.archive, name, return_value=instance) as factory:
                    code, output, errors = self.invoke(self.args(command, *flags))
                self.assertEqual((code, errors), (0, ""), output)
                expected = {**values, "metric_details": True, "recovery_interval": 57}
                if command == "migrate":
                    expected["offline"] = True
                    self.assertEqual(factory.call_args.args, (self.source, self.destination, CFG))
                else:
                    self.assertEqual(factory.call_args.args, (self.destination, CFG))
                self.assertEqual(factory.call_args.kwargs, expected)
                if command == "history":
                    query = instance.query_history.call_args.args[0]
                    self.assertEqual((query.project_id, query.namespace), (CFG["project_id"], CFG["namespace"]))

    def test_optional_evidence_recovery_fleet_and_metric_settings_preserved(self):
        self.assert_selections_forwarded(False)

    @unittest.skipUnless(importlib.util.find_spec("task_evidence"), "task domain must be integrated for this qualification")
    def test_all_optional_settings_including_task_preserved(self):
        self.assert_selections_forwarded(True)

    def test_optional_binding_mismatch_rejected_before_open(self):
        values, flags = self.selections()
        for option in values:
            with self.subTest(option=option), patch.object(cli.archive, "ArchiveStore") as store:
                changed = dict(values[option], project_id="foreign-project")
                self.write(option + ".json", changed)
                self.assertEqual(self.invoke(self.args("status", *flags))[0], 2)
                store.assert_not_called()
                self.write(option + ".json", values[option])
        values["fleet_config"]["namespace"] = "foreign"
        self.write("fleet_config.json", values["fleet_config"])
        self.assertEqual(self.invoke(self.args("status", *flags))[0], 2)

    def test_recovery_interval_requires_config_and_bounds(self):
        for value in ("57", "4", "601"):
            self.assertEqual(self.invoke(self.args("status", "--recovery-interval", value))[0], 2)

    def test_unavailable_history_is_failure_not_empty_success(self):
        instance = Mock()
        instance.query_history.side_effect = cli.archive.ArchiveUnavailable("PRIVATE_SENTINEL /private/path")
        with patch.object(cli.archive, "ArchiveStore", return_value=instance):
            code, output, errors = self.invoke(self.args("history"))
        self.assertEqual((code, output), (3, ""))
        self.assertEqual(json.loads(errors), {"error": "archive_unavailable"})

    def test_regressing_maintenance_clock_returns_status_and_attention(self):
        instance = Mock()
        instance.archive_once.return_value = {"clock_regressed": True, "eligible_hot_rows": 9}
        with patch.object(cli.archive, "ArchiveStore", return_value=instance):
            code, output, errors = self.invoke(self.args("archive-once"))
        self.assertEqual((code, errors), (4, ""))
        self.assertTrue(json.loads(output)["clock_regressed"])
        instance.archive_once.assert_called_once_with()


@unittest.skipUnless(importlib.util.find_spec("duckdb"), "install the optional archive extra")
class ParquetCommands(ArchiveFixture):
    def setUp(self):
        super().setUp()
        self.store = sentinel.Store(self.source, CFG)
        self.now = time.time_ns()
        for received, observed in ((self.now - 9 * 86400 * 10**9, self.now - 9 * 86400 * 10**9 - 1),
                                   (self.now - 10**9, self.now - 2 * 10**9)):
            with patch.object(sentinel.time, "time_ns", return_value=received):
                self.store.ingest(sentinel.norm("metrics", sample(observed), CFG["namespace"]))

    @unittest.skipUnless("fleet_config" in inspect.signature(cli.archive.migrate).parameters
                         and importlib.util.find_spec("task_evidence"), "all retained domains must be integrated")
    def test_real_migration_preserves_every_optional_domain_selection(self):
        values, flags = Commands.selections(self, include_task=True)
        options = {**values, "metric_details": True, "recovery_interval": 57}
        sentinel.Store(self.source, CFG, **options)
        original = self.source.read_bytes()

        def retained(path):
            with closing(sqlite3.connect(path)) as connection:
                names = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
                         if row[0].startswith(("evidence_", "task_", "fleet_", "recovery_", "metric_"))]
                return {name: sorted(connection.execute('SELECT * FROM "' + name + '"').fetchall(), key=repr) for name in names}

        before = retained(self.source)
        for command in ("migrate", "status", "archive-once", "history"):
            code, _, errors = self.invoke(self.args(command, *flags))
            self.assertEqual((code, errors), (0, ""), command)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(retained(self.destination / "journal.sqlite3"), before)
        migrated = cli.archive.ArchiveStore(self.destination, CFG, **options)
        self.assertEqual(migrated.evidence.config, values["evidence_config"])
        self.assertEqual(migrated.tasks.config, values["task_config"])
        self.assertEqual(migrated.fleet.config, values["fleet_config"])
        self.assertEqual(migrated.recovery.interval_seconds, 57)
        self.assertTrue(migrated.capture_metric_details)

    def test_real_migration_status_maintenance_and_pinned_paging(self):
        original = self.source.read_bytes()
        expected = self.store.history(0, 500)["rows"]
        code, output, errors = self.invoke(self.args("migrate"))
        self.assertEqual((code, errors), (0, ""), output)
        status = json.loads(output)
        self.assertEqual((status["archived_rows"], status["hot_rows"]), (9, 9))
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(sentinel.Store(self.source, CFG).history(0, 500)["rows"], expected)
        with self.assertRaises(ValueError):
            sentinel.Store(self.destination / "journal.sqlite3", CFG)
        code, output, _ = self.invoke(self.args("status"))
        self.assertEqual((code, json.loads(output)["catalog_generation"]), (0, 1))
        result, cursor, through = [], 0, None
        while True:
            extra = ["--after", str(cursor), "--limit", "7"]
            if through is not None:
                extra += ["--through", str(through)]
            code, output, errors = self.invoke(self.args("history", *extra))
            self.assertEqual((code, errors), (0, ""))
            page = json.loads(output)
            result += page["rows"]
            through = page["high_watermark"]
            cursor = page["next_cursor"]
            if not page["has_more"]:
                break
        self.assertEqual(result, expected)
        migrated = cli.archive.ArchiveStore(self.destination, CFG)
        old = self.now - 10 * 86400 * 10**9
        with patch.object(sentinel.time, "time_ns", return_value=old):
            migrated.ingest(sentinel.norm("metrics", sample(old - 1, activity="idle"), CFG["namespace"]))
        code, output, errors = self.invoke(self.args("archive-once"))
        self.assertEqual((code, errors), (0, ""))
        self.assertEqual(json.loads(output)["archived_rows"], 18)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.invoke(self.args("migrate"))[0], 2)
        code, output, _ = self.invoke(self.args("history", "--kind", "log"))
        self.assertEqual((code, json.loads(output)["rows"]), (0, []))

    def test_corrupt_cold_object_returns_nonzero_without_partial_output(self):
        self.assertEqual(self.invoke(self.args("migrate"))[0], 0)
        next((self.destination / "archives").glob("*.parquet")).write_bytes(b"corrupt")
        code, output, errors = self.invoke(self.args("history"))
        self.assertEqual((code, output), (3, ""))
        self.assertEqual(json.loads(errors), {"error": "archive_unavailable"})


if __name__ == "__main__":
    unittest.main()
