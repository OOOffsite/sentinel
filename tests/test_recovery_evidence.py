"""Isolated fixtures only: these checks do not read or start a live UNH manager."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import recovery_evidence as r

INC = "10000000-0000-4000-8000-000000000001"
OLD = "10000000-0000-4000-8000-000000000002"
STAMP = "2026-11-30T12:00:00.123Z"
NOW = 1796040000123000000
DIGEST = "a" * 64


def receipt(sequence=1, incarnation=INC, **changes):
    value = {"schema": "unh.service-recovery-receipt/1", "receiptId": f"00000000-0000-4000-8000-{sequence:012x}",
             "source": {"manager": "unh.service-control", "incarnation": incarnation, "sequence": sequence},
             "observedAt": STAMP, "observationPrecision": "milliseconds", "stateSequence": sequence,
             "requestId": "private-request", "serviceId": "api", "projectId": "Atlas_Pilot.1", "declarationDigest": DIGEST,
             "phase": "assessment", "outcome": "eligible", "reasonCode": "automatic-resume", "attempt": 0,
             "policy": {"enabled": True, "automatic": True, "maxAttempts": 3, "windowMs": 300000, "backoffMs": 1000},
             "dependencies": [{"serviceId": "unrelated-dependency", "status": "unverified"}],
             "ports": [{"port": 7434, "status": "unverified"}],
             "evidenceAxes": {"process": "observed-separately", "listener": "observed-separately", "health": "unknown",
                              "progress": "unknown", "taskOutcome": "unknown", "verification": "unknown"}}
    return {**value, **changes}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.root = Path(self.tmp.name)
        self.state_path = self.root / "state.json"
        self.receipts_path = self.root / "recovery-receipts.jsonl"
        self.config = {"schema": r.CONFIG_SCHEMA, "project_id": "Atlas_Pilot.1", "state_path": str(self.state_path),
                       "receipts_path": str(self.receipts_path), "services": [{"service_id": "api", "declaration_sha256": DIGEST}],
                       "ttl_seconds": 90}
        self.state = {"version": 2, "managerIncarnation": INC, "receiptSequence": 1, "owned": {},
                      "subscriptions": {}, "requests": {}, "recovery": {}, "audit": []}
        self.save([receipt()])

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, values=None):
        self.state_path.write_text(json.dumps(self.state))
        if values is not None:
            self.receipts_path.write_text("".join(json.dumps(value) + "\n" for value in values))

    def collect(self, now=NOW):
        result = r.collect(self.config, now_ns=now)
        # The projection and config contract must both remain closed and valid.
        import jsonschema
        for filename, value in (("recovery-evidence.schema.json", result), ("recovery-evidence-config.schema.json", self.config)):
            jsonschema.Draft202012Validator(json.loads((ROOT / "contracts" / filename).read_text())).validate(value)
        return result

    def rejected(self, reason):
        result = self.collect()
        self.assertEqual((result["status"], result["reason"]), ("unavailable", reason))
        self.assertIsNone(result["services"][0]["receipt"])
        return result

    def test_original_source_clock_and_millisecond_precision(self):
        self.assertEqual(r._timestamp(STAMP), NOW)
        first = self.collect()["services"][0]["receipt"]
        self.assertEqual((first["observed_at_ns"], first["freshness"], first["age_ns"]), (str(NOW), "fresh", "0"))
        boundary = self.collect(NOW + 90_000_000_000)["services"][0]["receipt"]
        self.assertEqual(boundary["freshness"], "fresh")
        stale = self.collect(NOW + 90_000_000_001)["services"][0]["receipt"]
        reread = self.collect(NOW + 180_000_000_000)["services"][0]["receipt"]
        self.assertEqual((stale["freshness"], reread["freshness"]), ("stale", "stale"))
        self.assertEqual(stale["observed_at_ns"], reread["observed_at_ns"])
        future = self.collect(NOW - 1)["services"][0]["receipt"]
        self.assertEqual((future["freshness"], future["age_ns"]), ("future", None))
        self.assertTrue(all(value == "unknown" for key, value in self.collect()["claims"].items() if key != "controls"))

    def test_config_is_explicit_pure_and_defensively_copied(self):
        with mock.patch.object(r.os, "open", side_effect=AssertionError("unexpected IO")):
            config = r.validate_config(self.config, "Atlas_Pilot.1")
        config["services"][0]["service_id"] = "changed"
        self.assertEqual(self.config["services"][0]["service_id"], "api")
        bad_values = [None, [], {}, {**self.config, "ttl_seconds": True}, {**self.config, "ttl_seconds": 601},
                      {**self.config, "services": self.config["services"] * 2}, {**self.config, "argv": ["private"]},
                      {**self.config, "state_path": "relative/state.json"}, {**self.config, "state_path": "/tmp/../state.json"},
                      {**self.config, "state_path": "//tmp/state.json"}, {**self.config, "receipts_path": "/other/recovery-receipts.jsonl"}]
        for value in bad_values:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
                r.validate_config(value)
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.validate_config(self.config, "wrong-project")

    def test_load_config_rejects_duplicates_size_and_symlinks(self):
        path = self.root / "config.json"
        path.write_text(json.dumps(self.config))
        self.assertEqual(r.load_config(path), self.config)
        with mock.patch.object(r.os, "getcwd", return_value=str(self.root)):
            self.assertEqual(r.load_config("config.json"), self.config)
        path.write_text(json.dumps(self.config).replace('"ttl_seconds": 90', '"ttl_seconds": 90, "ttl_seconds": 90'))
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.load_config(path)
        path.write_bytes(b" " * (64 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.load_config(path)
        path.unlink()
        path.symlink_to(self.state_path)
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.load_config(path)

    def test_filtering_and_private_state_never_escape(self):
        self.state["receiptSequence"] = 3
        self.state["requests"]["private"] = {"reason": "private diagnostic", "logs": {"stdout": "/private/log"}}
        self.state["owned"]["unrelated-service"] = {"projectId": "private-project", "cwd": "/private/source", "argv": ["secret"]}
        self.save([receipt(), receipt(2, projectId="private-project"), receipt(3, serviceId="unrelated-service")])
        result = self.collect()
        self.assertEqual(len(result["services"]), 1)
        encoded = json.dumps(result)
        for private in (str(self.root), "private", "unrelated", "argv", "stdout", "requestId", "7434"):
            self.assertNotIn(private, encoded)
        self.assertEqual(result["services"][0]["receipt"]["reconciliation"], "state_newer")

    def test_duplicate_ids_are_idempotent_conflicts_rejected(self):
        self.save([receipt(), receipt()])
        self.assertEqual(self.collect()["status"], "observed")
        self.save([receipt(), receipt(observedAt="2026-11-30T12:00:01.123Z")])
        self.rejected("conflicting_receipt_id")

    def test_sequences_allow_gaps_reject_regression_and_state_ahead(self):
        self.state["receiptSequence"] = 4
        self.save([receipt(), receipt(4)])
        self.assertEqual(self.collect()["services"][0]["receipt"]["sequence"], 4)
        self.save([receipt(4), receipt(2)])
        self.rejected("receipt_sequence_regressed")
        self.save([receipt(5)])
        self.rejected("receipt_ahead_of_state")
        self.save([receipt(4, stateSequence=3)])
        self.rejected("invalid_source_contract")

    def test_restart_and_newer_durable_state_supersede_receipts(self):
        self.save([receipt(incarnation=OLD)])
        self.assertEqual(self.collect()["services"][0]["receipt"]["reconciliation"], "manager_restarted")
        self.state["receiptSequence"] = 3
        self.save([receipt(incarnation=OLD), receipt(3)])
        self.assertEqual(self.collect()["services"][0]["receipt"]["reconciliation"], "same_watermark")
        self.state["receiptSequence"] = 4
        self.save()
        self.assertEqual(self.collect()["services"][0]["receipt"]["reconciliation"], "state_newer")
        self.save([receipt(incarnation=OLD), receipt(2), receipt(3, incarnation=OLD)])
        self.rejected("manager_incarnation_reentered")
        self.save([receipt(), receipt(2, incarnation=OLD)])
        self.rejected("manager_state_mismatch")

    def test_owned_identity_changes_and_explicit_stop(self):
        owner = {"serviceId": "api", "projectId": "Atlas_Pilot.1", "pid": 123, "pgid": 123, "startedAt": "Mon Nov 30",
                 "cwd": "/private/cwd", "stdout": "/private/stdout", "stderr": "/private/stderr", "runId": INC,
                 "requestId": "private-request", "createdAt": STAMP, "definitionFingerprint": DIGEST, "bootId": "b" * 64}
        self.state["owned"]["api"] = owner
        value = receipt(phase="outcome", outcome="process-started", reasonCode="launch-started", attempt=1,
                        ownerIdentity={"pid": 123, "bootId": "b" * 64, "startToken": "Mon Nov 30",
                                       "cwdDigest": hashlib.sha256(json.dumps(owner["cwd"]).encode()).hexdigest()})
        value["evidenceAxes"]["process"] = "verified-owned"
        self.save([value])
        self.assertEqual(self.collect()["services"][0]["receipt"]["reconciliation"], "same_watermark")
        owner["pid"] = 124
        self.save()
        result = self.collect()
        self.assertEqual(result["services"][0]["receipt"]["reconciliation"], "ownership_changed")
        self.assertEqual(result["claims"]["process_liveness"], "unknown")
        owner["stoppedAt"] = STAMP
        self.save()
        self.assertEqual(self.collect()["services"][0]["receipt"]["reconciliation"], "explicitly_stopped")
        owner["projectId"] = "wrong"
        self.save()
        self.rejected("source_binding_changed")

    def test_declaration_binding_rejected_and_clock_validation(self):
        self.save([receipt(declarationDigest="b" * 64)])
        self.rejected("declaration_binding_changed")
        for value in (True, -1, float("nan"), 18446744073709551616):
            with self.assertRaisesRegex(ValueError, "^invalid_observation_clock$"):
                r.collect(self.config, now_ns=value)
        for stamp in ("2026-11-30T12:00:00Z", "2026-02-30T12:00:00.000Z", "9999-01-01T00:00:00.000Z"):
            self.save([receipt(observedAt=stamp)])
            self.rejected("invalid_source_contract")

    def test_latest_declaration_binding_allows_reviewed_upgrade_without_fallback(self):
        self.state["receiptSequence"] = 2
        self.save([receipt(declarationDigest="b" * 64), receipt(2)])
        result = self.collect()
        self.assertEqual(result["status"], "observed")
        self.assertEqual(result["services"][0]["receipt"]["sequence"], 2)
        self.save([receipt(), receipt(2, declarationDigest="b" * 64)])
        self.rejected("declaration_binding_changed")

    def test_incomplete_tail_and_empty_file_are_explicit(self):
        self.receipts_path.write_bytes(self.receipts_path.read_bytes() + b'{"unfinished":')
        result = self.collect()
        self.assertTrue(result["coverage"]["incomplete_tail"])
        self.assertTrue(result["coverage"]["partial"])
        self.assertEqual(result["services"][0]["receipt"]["sequence"], 1)
        self.receipts_path.write_bytes(b'{"only":')
        self.assertIsNone(self.collect()["services"][0]["receipt"])
        self.receipts_path.write_bytes(b"")
        result = self.collect()
        self.assertFalse(result["coverage"]["partial"])
        self.assertIsNone(result["services"][0]["receipt"])

    def test_bounded_tail_and_record_limit_qualify_coverage(self):
        self.state["receiptSequence"] = 5
        self.save([receipt(n) for n in range(1, 6)])
        with mock.patch.object(r, "MAX_RECORDS", 2):
            result = self.collect()
        self.assertTrue(result["coverage"]["record_limit_applied"])
        self.assertEqual(result["services"][0]["receipt"]["sequence"], 5)
        tail_size = len((json.dumps(receipt(5)) + "\n").encode()) + 10
        with mock.patch.object(r, "MAX_TAIL_BYTES", tail_size):
            result = self.collect()
        self.assertTrue(result["coverage"]["prefix_omitted"])
        self.assertEqual(result["services"][0]["receipt"]["sequence"], 5)
        with mock.patch.object(r, "MAX_TAIL_BYTES", 10):
            result = self.collect()
        self.assertTrue(result["coverage"]["partial"])
        self.assertIsNone(result["services"][0]["receipt"])

    def test_rotation_and_truncation_do_not_reuse_cached_evidence(self):
        self.collect()
        self.receipts_path.rename(self.root / "archived.jsonl")
        self.receipts_path.write_bytes(b"")
        result = self.collect()
        self.assertIsNone(result["services"][0]["receipt"])
        self.assertEqual(result["coverage"]["cross_invocation_continuity"], "not_tracked")
        self.state["receiptSequence"] = 3
        self.save([receipt(3)])
        self.assertEqual(self.collect()["services"][0]["receipt"]["sequence"], 3)
        self.receipts_path.write_bytes(b"")
        self.assertIsNone(self.collect()["services"][0]["receipt"])

    def test_malformed_nested_contracts_and_duplicate_json_keys(self):
        changes = [("policy", "maxAttempts", True), ("policy", "arbitrary", {"private": "secret"}),
                   ("evidenceAxes", "health", "healthy"), ("evidenceAxes", "listener", []),
                   ("source", "sequence", True), ("source", "extra", "private")]
        for field, key, value in changes:
            bad = receipt()
            bad[field][key] = value
            self.save([bad])
            self.rejected("invalid_source_contract")
        for extra in ({"rawReason": "private"}, {"ownerIdentity": {"arbitrary": "private"}},
                      {"dependencies": [{"serviceId": "x", "status": "unverified", "argv": ["private"]}]},
                      {"ports": [{"port": True, "status": "free"}]}, {"attempt": -1}):
            self.save([receipt(**extra)])
            self.rejected("invalid_source_contract")
        self.receipts_path.write_text(json.dumps(receipt()).replace('"attempt": 0', '"attempt": 0, "attempt": 0') + "\n")
        self.rejected("duplicate_json_key")
        for raw in (b"not-json\n", b"\xff\n", b"NaN\n", b'{"x":1e999}\n'):
            self.receipts_path.write_bytes(raw)
            self.assertEqual(self.collect()["status"], "unavailable")

    def test_oversized_integers_and_unpaired_surrogates_fail_safely(self):
        self.receipts_path.write_bytes(b'{"attempt":' + b"9" * 5000 + b"}\n")
        self.rejected("invalid_source_contract")
        self.save([receipt(requestId="\ud800")])
        self.rejected("invalid_source_contract")
        self.save([receipt()])
        self.state["owned"]["api"] = {"cwd": "/private/\ud800"}
        self.save()
        self.rejected("invalid_source_contract")
        path = self.root / "config.json"
        path.write_text(json.dumps({**self.config, "state_path": "/private/\ud800/state.json"}))
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.load_config(path)
        with self.assertRaisesRegex(ValueError, "^invalid_recovery_config$"):
            r.validate_config({**self.config, "state_path": "/private/\ud800/state.json"})

    def test_size_type_symlinks_and_ancestor_symlinks_are_refused(self):
        self.receipts_path.write_bytes(b"x" * (r.MAX_LINE_BYTES + 1) + b"\n")
        self.rejected("receipt_line_limit")
        self.state_path.write_bytes(b"x" * (r.MAX_STATE_BYTES + 1))
        self.rejected("source_size_or_type")
        self.save([receipt()])
        self.receipts_path.unlink()
        self.receipts_path.symlink_to(self.state_path)
        self.rejected("source_unavailable")
        self.receipts_path.unlink()
        os.mkfifo(self.receipts_path)
        self.rejected("source_size_or_type")
        self.receipts_path.unlink()
        self.save([receipt()])
        alias = self.root / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.config["state_path"] = str(alias / "state.json")
        self.config["receipts_path"] = str(alias / "recovery-receipts.jsonl")
        self.rejected("source_unavailable")

    def test_state_change_between_reads_fails_closed(self):
        real_read = r._read
        def mutate(path, maximum, tail=False):
            value = real_read(path, maximum, tail)
            if tail:
                self.state["receiptSequence"] += 1
                self.save()
            return value
        with mock.patch.object(r, "_read", side_effect=mutate):
            self.rejected("state_changed_during_collection")

    def test_leaf_replacement_during_read_fails_closed(self):
        real_stat = r.os.stat
        replaced = False
        def swap(path, *args, **kwargs):
            nonlocal replaced
            if path == "state.json" and kwargs.get("dir_fd") is not None and not replaced:
                replaced = True
                replacement = self.root / "replacement"
                replacement.write_text(json.dumps(self.state))
                os.replace(replacement, self.state_path)
            return real_stat(path, *args, **kwargs)
        # os.supports_dir_fd contains the original callable, preserve the gate.
        with mock.patch.object(r.os, "stat", side_effect=swap) as patched, mock.patch.object(r.os, "supports_dir_fd", r.os.supports_dir_fd | {patched}):
            self.rejected("source_changed_during_read")

    def test_cli_is_one_shot_and_keeps_failures_private(self):
        path = self.root / "config.json"
        path.write_text(json.dumps(self.config))
        command = [sys.executable, str(ROOT / "tools" / "sentinel.py"), "inspect-recovery", "--recovery-config", str(path),
                   "--project-id", self.config["project_id"]]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["schema"], r.SCHEMA)
        self.receipts_path.unlink()
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(json.loads(completed.stdout)["reason"], "source_unavailable")
        path.write_text('{"private-diagnostic":"never-print"}')
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(completed.returncode, 0)
        self.assertNotIn(str(self.root), completed.stdout + completed.stderr)
        self.assertNotIn("never-print", completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()
