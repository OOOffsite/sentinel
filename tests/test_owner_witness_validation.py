"""Byte-backed comparison fixtures; opaque artifacts are never owner authority."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import config_epochs
import owner_witness_validation as validation
import sentinel

NOW = 1_800_000_000_000_000_000


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def set_artifact(ref, content, bundle):
    """Replace bytes and this reference; callers update aliases explicitly."""
    bundle[ref["artifact_id"]] = content
    ref["bytes"] = len(content)
    ref["digest"] = {"domain": "sha256.raw-bytes", "sha256": hashlib.sha256(content).hexdigest()}


def _references(value):
    if isinstance(value, dict):
        if set(value) == {"artifact_id", "digest", "bytes"}:
            yield value
        else:
            for child in value.values():
                yield from _references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child)


def reseal(request, candidate, bundle):
    """Rehash every declared reference after an intentional content mutation."""
    for ref in _references([request, candidate]):
        set_artifact(ref, bundle[ref["artifact_id"]], bundle)
    candidate["correlation"]["request_digest"]["sha256"] = hashlib.sha256(raw(request)).hexdigest()


def build_candidate_fixture():
    """Return request/candidate/dictionary/clock with real bytes for every ref.

    The existing CI pin supplies actual upstream bytes. Other artifacts whose
    interpretation has no accepted contract remain deliberately opaque.
    """
    examples = json.loads((ROOT / "docs/design/owner-witness-proposal.examples.json").read_text())
    request, candidate = copy.deepcopy(examples["request"]), copy.deepcopy(examples["candidate"])
    upstream = Path(os.environ.get("SENTINEL_UPSTREAM_PATH", ROOT / "build/live-binding-contract/upstream-exporter.mjs"))
    if not upstream.is_file():
        raise unittest.SkipTest("exact pinned exporter fixture must be supplied")
    upstream_bytes = upstream.read_bytes()
    if hashlib.sha256(upstream_bytes).hexdigest() != validation.UPSTREAM_SHA256:
        raise AssertionError("wrong exporter fixture pin")
    producer, receiver, mapping = (candidate[key] for key in ("producer", "receiver", "identity_mapping"))
    node = "a" * 32
    mapping["requested_mappings"][0]["exported_node_id"] = node
    producer["pseudonymize_seats"] = True
    config = {"version": "1.1.0", "project_id": "orbit", "namespace": "orbit", "title": "Fixture",
              "ttl_seconds": 90, "roster": [{"seat": "core.operator", "team": "core", "runtime": "codex"}],
              "bindings": {node: "core.operator"}}
    with tempfile.TemporaryDirectory(prefix="sentinel-owner-content-") as directory:
        with patch.object(sentinel.time, "time_ns", return_value=NOW):
            store = sentinel.Store(Path(directory) / "journal.sqlite", config)
            store.ingest([{"kind": "metric", "namespace": "orbit", "instance": producer["instance_id"],
                "observed_ns": str(NOW-1_000_000_000), "name": "openrig.seat."+field,
                "value": value, "data": {"node_id": node, "runtime": "codex", **({"label": label} if label else {})}}
                for field, label, value in [("presence", "running", "1"), ("activity", "working", "1"),
                                            ("needs_input", None, "0")]])
            frame = store.binding_state(receiver["receiver_epoch"], receiver["module_version"])
    receiver["configuration"]["digest"]["sha256"] = sentinel.digest(config)
    receiver["configuration"]["applied_bindings"] = config["bindings"]
    receiver["observation_cursor"] = frame["observation_cursor"]
    receiver["captured_ns"] = frame["captured_ns"]
    request["deadline_ns"] = str(NOW+5_000_000_000)
    candidate["acquisition"].update(captured_ns=str(NOW), valid_until_ns=request["deadline_ns"])
    candidate["native"]["captured_ns"] = str(NOW)
    bundle = {ref["artifact_id"]: ("Opaque fixture artifact: "+ref["artifact_id"]).encode()
              for ref in _references([request, candidate])}
    bundle[producer["upstream"]["content"]["artifact_id"]] = upstream_bytes
    bundle[producer["wrapper_code"]["artifact_id"]] = (ROOT / "exporter/native-evidence.mjs").read_bytes()
    bundle[producer["helper_code"]["artifact_id"]] = (ROOT / "exporter/identity-receipt.mjs").read_bytes()
    bundle[receiver["implementation"]["binding_state_schema"]["artifact_id"]] = (ROOT / "contracts/binding-state.schema.json").read_bytes()
    bundle[receiver["operational_config"]["artifact_id"]] = raw(config)
    bundle[receiver["binding_state_frame"]["artifact_id"]] = raw(frame)
    for item in candidate["declaration"]["artifacts"]:
        if item["role"] == "generated_config":
            bundle[item["content"]["artifact_id"]] = raw({**config, "bindings": {}})
    reseal(request, candidate, bundle)
    receipt = {"schema_version": "1.1.0", "kind": "derived_identity_mapping", "receipt_id": mapping["receipt_id"],
        "state": "available", "reason": "inventory_sample", "source_version": "0.7.21",
        "started_ns": str(NOW-1_000_000_000), "completed_ns": str(NOW),
        "valid_until_ns": str(NOW+validation.RECEIPT_TTL_NS), "completeness": "complete_inventory_response",
        "producer": {"version": producer["version"], "wrapper_sha256": producer["wrapper_code"]["digest"]["sha256"],
            "helper_sha256": producer["helper_code"]["digest"]["sha256"],
            "upstream_commit": producer["upstream"]["commit"], "upstream_sha256": validation.UPSTREAM_SHA256},
        "binding": {"config_sha256": producer["configuration_digest"]["sha256"],
            "source_endpoint": candidate["native"]["source_endpoint"], "rig_id": candidate["native"]["rig_id"],
            "instance_id": producer["instance_id"], "namespace": producer["namespace"],
            "pseudonymize_seats": producer["pseudonymize_seats"], "source_host_id": candidate["native"]["source_host_id"],
            "source_boot_epoch": candidate["native"]["source_boot_epoch"]},
        "inventory_source": {"contract": mapping["inventory_contract"], "reviewed_source_commit": mapping["reviewed_source_commit"],
            "response_count": 1},
        "mappings": [{"raw_node_id": mapping["requested_mappings"][0]["native_node_id"], "exported_node_id": node}]}
    bundle[mapping["receipt"]["artifact_id"]] = raw(receipt)
    reseal(request, candidate, bundle)
    return request, candidate, bundle, NOW


class OwnerWitnessContentTests(unittest.TestCase):
    def setUp(self):
        self.request, self.candidate, self.artifacts, self.now = build_candidate_fixture()

    def check(self):
        return validation.validate_content(raw(self.request), raw(self.candidate), self.artifacts, now_ns=self.now)

    def refuse(self, code=None):
        with self.assertRaises(validation.WitnessValidationError) as caught:
            self.check()
        if code:
            self.assertEqual(caught.exception.code, code)

    def test_real_bytes_have_checked_joins_but_no_authority(self):
        result = self.check()
        self.assertTrue(result.comparison_only)
        self.assertFalse(result.qualified)
        self.assertEqual(result.native_record_lineage, "unavailable")
        self.assertIn("declaration_manifest_source_map_interpretation_and_completeness", result.unresolved_checks)
        self.assertEqual(result.response_bytes, raw(self.candidate))
        with self.assertRaises(AttributeError):
            result.kind = "qualified"

    def test_unqualified_bound_refusal_and_wrong_request(self):
        refusal = {"schema": self.candidate["schema"], "kind": "refusal", "reason": "owner_unavailable",
                   "correlation": copy.deepcopy(self.candidate["correlation"])}
        result = validation.validate_content(raw(self.request), raw(refusal), {}, now_ns=self.now)
        self.assertEqual(result.kind, "refusal")
        self.assertFalse(result.qualified)
        refusal["correlation"]["nonce"] = "f" * 64
        with self.assertRaises(validation.WitnessValidationError) as caught:
            validation.validate_content(raw(self.request), raw(refusal), {}, now_ns=self.now)
        self.assertEqual(caught.exception.code, "correlation_mismatch")

    def test_rehashed_generated_binding_is_not_declaration(self):
        entry = next(a for a in self.candidate["declaration"]["artifacts"] if a["role"] == "generated_config")
        config = json.loads(self.artifacts[entry["content"]["artifact_id"]])
        config["bindings"] = self.candidate["receiver"]["configuration"]["applied_bindings"]
        set_artifact(entry["content"], raw(config), self.artifacts)
        self.refuse("generated_bindings_not_empty")

    def test_receipt_boot_mismatch_survives_valid_artifact_rehash(self):
        ref = self.candidate["identity_mapping"]["receipt"]
        receipt = json.loads(self.artifacts[ref["artifact_id"]])
        receipt["binding"]["source_boot_epoch"] = "different-boot"
        set_artifact(ref, raw(receipt), self.artifacts)
        self.refuse("producer_mismatch")

    def test_forged_freshness_is_not_schema_success(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = json.loads(self.artifacts[ref["artifact_id"]])
        frame["bindings"][0]["fields"]["presence"]["support_freshness"] = "stale"
        set_artifact(ref, raw(frame), self.artifacts)
        self.refuse("projection_mismatch")

    def test_same_run_requires_exact_original_current_claims(self):
        self.candidate["receiver"]["selection"]["current"]["run_id"] = "different-run"
        self.refuse("runtime_lineage_mismatch")

    def test_supplied_artifacts_are_exact_and_byte_bound(self):
        self.artifacts["extra"] = b"no implicit artifact lookup"
        self.refuse("artifact_set_mismatch")
        del self.artifacts["extra"]
        key = next(iter(self.artifacts))
        self.artifacts[key] = b"x" * (validation.MAX_ARTIFACT + 1)
        self.refuse("artifact_bound")

    def test_request_correlation_uses_exact_bytes_not_reserialized_object(self):
        request_bytes = json.dumps(self.request, indent=2).encode()
        with self.assertRaises(validation.WitnessValidationError) as caught:
            validation.validate_content(request_bytes, raw(self.candidate), self.artifacts, now_ns=self.now)
        self.assertEqual(caught.exception.code, "correlation_mismatch")

    def test_unsafe_timestamps_and_expired_claims_refuse(self):
        self.candidate["native"]["captured_ns"] = str(validation.UINT64+1)
        self.refuse("invalid_timestamp")
        self.candidate["native"]["captured_ns"] = str(self.now)
        self.now += 5_000_000_000
        self.refuse("expired")

    def test_duplicate_keys_and_lone_surrogates_refuse(self):
        for response in (raw(self.candidate).replace(b'"kind":"candidate"', b'"kind":"candidate","kind":"candidate"'),
                         raw(self.candidate).replace(b'"core.operator"', b'"\\ud800"', 1)):
            with self.assertRaises(validation.WitnessValidationError) as caught:
                validation.validate_content(raw(self.request), response, self.artifacts, now_ns=self.now)
            self.assertEqual(caught.exception.code, "invalid_json")


if __name__ == "__main__":
    unittest.main()
