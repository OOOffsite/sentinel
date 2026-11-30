"""Actual optional HTTP hook reads on isolated loopback fixtures only."""
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hook_capture

CONFIG = {"version": "1.1.0", "project_id": "fixture", "title": "Fixture", "namespace": "fixture",
          "ttl_seconds": 90, "bindings": {}, "roster": [{"seat": "dev.lead", "team": "dev", "runtime": "claude-code"}]}
SETUP = {"schema_version": "1.0.0", "project_id": "fixture", "namespace": "fixture",
         "harness": "claude-code", "hook_token": "a" * 32}


def fetch(url, headers=None):
    try:
        response = urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=2)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, json.loads(response.read())


@contextmanager
def receiver(folder, hook_directory=None):
    config = folder / "receiver.json"
    config.write_text(json.dumps(CONFIG))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-B", str(ROOT / "tools/sentinel.py"), "serve", "--config", str(config),
               "--db", str(folder / "receiver.sqlite3"), "--port", str(port)]
    if hook_directory is not None:
        command += ["--hook-dir", str(hook_directory)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(process.communicate()[1].decode())
            try:
                if fetch(base + "/api/v1/status")[0] == 200:
                    break
            except (OSError, urllib.error.URLError):
                time.sleep(0.02)
        else:
            raise AssertionError("fixture receiver startup timed out")
        yield base
    finally:
        process.terminate()
        process.communicate(timeout=5)


class HookReceiverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.folder = Path(self.temp.name)
        self.hooks = self.folder / ".sentinel"
        self.hooks.mkdir(mode=0o700)
        (self.hooks / "setup.json").write_text(json.dumps(SETUP))
        self.schema = json.loads((ROOT / "contracts/hook-evidence.schema.json").read_text())

    def tearDown(self):
        self.temp.cleanup()

    def test_optional_get_is_bound_read_only_and_keeps_native_identity_empty(self):
        with receiver(self.folder, self.hooks) as base:
            before = sorted(p.name for p in self.hooks.iterdir())
            status, value = fetch(base + "/api/v3/hooks")
            self.assertEqual((status, value["state"], value["reason"]), (200, "absent", "no_events"))
            self.assertEqual(sorted(p.name for p in self.hooks.iterdir()), before)
            hook_capture.capture(self.hooks, {"hook_event_name": "Stop", "session_id": "fixture-session"})
            database = self.hooks / "hooks.sqlite3"
            before = (database.read_bytes(), database.stat().st_mtime_ns)
            status, value = fetch(base + "/api/v3/hooks?limit=1")
            self.assertEqual((status, value["state"], len(value["events"])), (200, "current", 1))
            Draft202012Validator(self.schema).validate(value)
            self.assertEqual(value["claims"]["task_completion"], "unverified")
            self.assertEqual(before, (database.read_bytes(), database.stat().st_mtime_ns))
            self.assertEqual(fetch(base + "/api/v1/snapshot")[1]["seats"], [])
            for query in ["limit=0", "limit=251", "limit=01", "limit=", "limit=1.0", "limit=-1",
                          "limit=1&limit=2", "limit=1&extra=yes", "extra=yes", "limit", "limit=1&"]:
                with self.subTest(query=query):
                    self.assertEqual(fetch(base + "/api/v3/hooks?" + query)[0], 400)
            self.assertEqual(fetch(base + "/api/v3/hooks", {"Origin": "https://foreign.example"})[0], 403)
            self.assertEqual(fetch(base + "/api/v3/hooks", {"Host": "foreign.example"})[0], 403)
            changed = {**SETUP, "namespace": "another"}
            (self.hooks / "setup.json").write_text(json.dumps(changed))
            status, value = fetch(base + "/api/v3/hooks")
            self.assertEqual((status, value["state"], value["reason"]), (503, "invalid", "binding_changed"))
            self.assertEqual(value["events"], [])
            Draft202012Validator(self.schema).validate(value)

    def test_route_is_not_exposed_without_explicit_flag(self):
        with receiver(self.folder) as base:
            self.assertEqual(fetch(base + "/api/v3/hooks"), (404, {"error": "not found"}))
        self.assertFalse((self.hooks / "hooks.sqlite3").exists())

    def test_invalid_startup_binding_fails_before_receiver_journal_creation(self):
        config = self.folder / "receiver.json"
        config.write_text(json.dumps(CONFIG))
        (self.hooks / "setup.json").write_text(json.dumps({**SETUP, "project_id": "another"}))
        journal = self.folder / "not-created.sqlite3"
        result = subprocess.run([sys.executable, "-B", str(ROOT / "tools/sentinel.py"), "serve", "--config", str(config),
                                 "--db", str(journal), "--hook-dir", str(self.hooks)],
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"invalid project-bound hook directory", result.stderr)
        self.assertFalse(journal.exists())


if __name__ == "__main__":
    unittest.main()
