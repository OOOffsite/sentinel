"""Isolated project-hook receipts; no live harness or receiver activation."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hook_capture as hooks

CONFIG = {"schema_version": "1.0.0", "project_id": "fixture", "namespace": "fixture:one",
          "harness": "claude-code", "hook_token": "a" * 32, "generator": "ignored-owner-key"}
NOW = 1800000000000000000


def event(name="PostToolUse", tool="Read"):
    return {"hook_event_name": name, "session_id": "private-session-id", "tool_name": tool,
            "cwd": "/private/path", "transcript_path": "/private/transcript", "prompt": "SECRET PROMPT",
            "tool_input": {"command": "SECRET COMMAND"}, "tool_response": "SECRET RESPONSE"}


class HookEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.directory = Path(self.temp.name) / ".sentinel"
        self.directory.mkdir(mode=0o700)
        self.config = copy.deepcopy(CONFIG)
        self.write_config()
        shutil.copy2(ROOT / "tools/hook_capture.py", self.directory / "hook_capture.py")

    def tearDown(self):
        self.temp.cleanup()

    def write_config(self):
        (self.directory / "setup.json").write_text(json.dumps(self.config))

    def read(self, now=NOW, limit=100):
        return hooks.snapshot(self.directory, "fixture", "fixture:one", limit, now)

    def run_hook(self, data):
        return subprocess.run([sys.executable, str(self.directory / "hook_capture.py")], input=data,
                              capture_output=True, timeout=5)

    def test_actual_standalone_runner_retains_only_allowlisted_metadata(self):
        result = self.run_hook(json.dumps(event()).encode())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
        value = hooks.snapshot(self.directory, "fixture", "fixture:one")
        self.assertEqual(value["state"], "current")
        self.assertEqual(value["retained_count"], 1)
        self.assertEqual(value["events"][0]["tool_category"], "file_read")
        self.assertEqual(value["claims"], hooks.CLAIMS)
        raw = (self.directory / "hooks.sqlite3").read_bytes()
        for secret in [b"private-session-id", b"/private/", b"SECRET", b"tool_response", b"tool_input"]:
            self.assertNotIn(secret, raw)
            self.assertNotIn(secret.decode(), json.dumps(value))

    def test_missing_and_disabled_reads_never_create_files(self):
        before = sorted(self.directory.iterdir())
        self.assertEqual(self.read()["reason"], "no_events")
        self.assertEqual(sorted(self.directory.iterdir()), before)
        self.config["harness"] = "none"
        self.write_config()
        self.assertEqual(self.read()["reason"], "hooks_disabled")
        self.run_hook(json.dumps(event()).encode())
        self.assertFalse((self.directory / "hooks.sqlite3").exists())
        self.assertEqual(hooks.snapshot(self.directory / "missing", "fixture", "fixture:one")["reason"], "not_initialized")

    def test_read_is_bounded_newest_first_and_does_not_refresh(self):
        for i in range(5):
            hooks.capture(self.directory, event(), NOW + i)
        before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.directory.iterdir()}
        value = self.read(NOW + 5, limit=2)
        self.assertEqual([e["sequence"] for e in value["events"]], [5, 4])
        self.assertEqual(value["retained_count"], 5)
        self.assertEqual(self.read(NOW + 91 * 10**9)["state"], "stale")
        self.assertEqual(self.read(NOW - 1)["state"], "unknown")
        after = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.directory.iterdir()}
        self.assertEqual(before, after)
        for limit in [0, 251, -1, True, 1.0, "1"]:
            with self.subTest(limit=limit), self.assertRaises(hooks.HookError):
                self.read(limit=limit)

    def test_salted_sessions_categories_and_lifecycle_remain_distinct(self):
        hooks.capture(self.directory, event("SessionStart"), NOW)
        hooks.capture(self.directory, event("PostToolUseFailure", "Bash"), NOW + 1)
        hooks.capture(self.directory, event("PostToolUse", "private_mcp_tool"), NOW + 2)
        hooks.capture(self.directory, event("Stop"), NOW + 3)
        hooks.capture(self.directory, event("SessionEnd"), NOW + 4)
        rows = self.read(NOW + 5)["events"]
        self.assertEqual([r["tool_category"] for r in rows], ["none", "none", "other", "shell", "none"])
        self.assertEqual(len({r["session_ref"] for r in rows}), 1)
        self.assertNotIn("private_mcp_tool", json.dumps(rows))
        with self.assertRaises(hooks.HookError):
            hooks.capture(self.directory, event("UserPromptSubmit"), NOW + 6)

    def test_bad_and_oversized_stdin_fail_open_without_a_journal(self):
        for data in [b"bad json", b"[]", b'{"a":1,"a":2}', b'{"a":NaN}',
                     b"{" * 3000, b" " * (hooks.MAX_INPUT_BYTES + 1),
                     json.dumps({"hook_event_name": "SessionStart"}).encode()]:
            with self.subTest(size=len(data)):
                result = self.run_hook(data)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
                self.assertFalse((self.directory / "hooks.sqlite3").exists())

    def test_open_stdin_has_a_total_read_deadline(self):
        start = time.monotonic()
        process = subprocess.Popen([sys.executable, str(self.directory / "hook_capture.py")],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            process.stdin.write(b'{"hook_event_name":')
            process.stdin.flush()
            process.wait(timeout=3)
            self.assertLess(time.monotonic() - start, 2.5)
            self.assertEqual(process.returncode, 0)
            self.assertEqual(process.stdout.read(), b"")
            self.assertEqual(process.stderr.read(), b"")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdin.close()
            process.stdout.close()
            process.stderr.close()

    def test_retention_prunes_on_write_only_and_ring_caps_size(self):
        hooks.capture(self.directory, event(), NOW)
        late = NOW + (hooks.RETENTION_SECONDS + 1) * 10**9
        self.assertEqual(self.read(late)["retained_count"], 1)
        hooks.capture(self.directory, event("Stop"), late)
        self.assertEqual(self.read(late)["retained_count"], 1)
        self.assertEqual(self.read(late)["last_sequence"], 2)
        with mock.patch.object(hooks, "MAX_EVENTS", 3):
            for i in range(7):
                hooks.capture(self.directory, event(), late + i)
            self.assertEqual(self.read(late + 8)["retained_count"], 3)
        self.assertLessEqual((self.directory / "hooks.sqlite3").stat().st_size, hooks.MAX_DB_BYTES)
        self.assertFalse(any(p.name.endswith(("-wal", "-shm", "-journal")) for p in self.directory.iterdir()))

    def test_changed_binding_and_clock_regression_are_refused(self):
        hooks.capture(self.directory, event(), NOW)
        before = (self.directory / "hooks.sqlite3").read_bytes()
        with self.assertRaisesRegex(hooks.HookError, "clock_regression"):
            hooks.capture(self.directory, event(), NOW - 1)
        self.assertEqual((self.directory / "hooks.sqlite3").read_bytes(), before)
        self.assertEqual(hooks.snapshot(self.directory, "other", "fixture:one", now_ns=NOW)["reason"], "binding_changed")
        self.config["hook_token"] = "b" * 32
        self.write_config()
        self.assertEqual(self.read()["reason"], "binding_changed")
        with self.assertRaisesRegex(hooks.HookError, "binding_changed"):
            hooks.capture(self.directory, event(), NOW)

    def test_concurrent_runners_preserve_valid_bounded_snapshot(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self.run_hook, [json.dumps(event()).encode()] * 8))
        self.assertTrue(all((r.returncode, r.stdout, r.stderr) == (0, b"", b"") for r in results))
        value = hooks.snapshot(self.directory, "fixture", "fixture:one")
        self.assertEqual(value["state"], "current")
        # Fail-open contention may drop receipts; completeness stays unknown.
        self.assertGreaterEqual(value["retained_count"], 1)
        self.assertLessEqual(value["retained_count"], 8)
        self.assertEqual(value["claims"]["history_completeness"], "unknown")

    def test_busy_capture_fails_open_and_atomic_write_failure_preserves_previous(self):
        import fcntl
        lock = self.directory / ".hooks.lock"
        with lock.open("w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.run_hook(json.dumps(event()).encode())
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
            self.assertFalse((self.directory / "hooks.sqlite3").exists())
        hooks.capture(self.directory, event(), NOW)
        before = (self.directory / "hooks.sqlite3").read_bytes()
        with mock.patch.object(hooks.os, "replace", side_effect=OSError("fixture interrupted write")):
            with self.assertRaises(OSError):
                hooks.capture(self.directory, event(), NOW + 1)
        self.assertEqual((self.directory / "hooks.sqlite3").read_bytes(), before)
        self.assertFalse(list(self.directory.glob(".hooks-*")))

    def test_symlink_hardlink_and_sidecar_are_refused(self):
        hooks.capture(self.directory, event(), NOW)
        database = self.directory / "hooks.sqlite3"
        saved = self.directory / "saved.sqlite3"
        database.rename(saved)
        database.symlink_to(saved)
        self.assertEqual(self.read()["state"], "invalid")
        with self.assertRaises(OSError):
            hooks.capture(self.directory, event(), NOW)
        database.unlink()
        os.link(saved, database)
        self.assertEqual(self.read()["reason"], "unsafe_source")
        database.unlink()
        saved.rename(database)
        (self.directory / "hooks.sqlite3-wal").symlink_to(database)
        self.assertEqual(self.read()["reason"], "unsafe_source")
        with self.assertRaisesRegex(hooks.HookError, "unsafe_source"):
            hooks.capture(self.directory, event(), NOW)

    def test_symlink_config_directory_and_nonregular_sources_are_refused(self):
        setup = self.directory / "setup.json"
        setup.rename(self.directory / "saved.json")
        setup.symlink_to(self.directory / "saved.json")
        self.assertEqual(self.read()["state"], "invalid")
        setup.unlink()
        os.mkfifo(setup)
        self.assertEqual(self.read()["state"], "invalid")
        alias = self.directory.parent / "alias"
        alias.symlink_to(self.directory)
        self.assertEqual(hooks.snapshot(alias, "fixture", "fixture:one")["state"], "invalid")

    def test_corrupted_database_and_schema_are_fail_closed(self):
        hooks.capture(self.directory, event(), NOW)
        database = self.directory / "hooks.sqlite3"
        original = database.read_bytes()
        database.write_bytes(b"not sqlite")
        self.assertEqual(self.read()["state"], "invalid")
        database.write_bytes(original)
        with sqlite3.connect(database) as connection:
            connection.execute("CREATE VIEW secret AS SELECT 'SECRET'")
        value = self.read()
        self.assertEqual(value["state"], "invalid")
        self.assertEqual(value["events"], [])
        self.assertNotIn("SECRET", json.dumps(value))

    def test_response_contract(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema test dependency not installed")
        schema = json.loads((ROOT / "contracts/hook-evidence.schema.json").read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        samples = [self.read()]
        hooks.capture(self.directory, event(), NOW)
        samples += [self.read(), self.read(NOW - 1), self.read(NOW + 91 * 10**9)]
        self.config["hook_token"] = "b" * 32
        self.write_config()
        samples.append(self.read())
        for sample in samples:
            jsonschema.validate(sample, schema)


if __name__ == "__main__":
    unittest.main()
