"""Closed proposal CONTENT fixtures, not owner acquisition or live qualification.

The future qualified adapter must separately validate retained bytes, cross-object
joins, uint64 ranges, temporal bounds, current owner state and one-use acquisition.
These tests intentionally implement no replacement owner or runtime verifier.
"""
import copy
import hashlib
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, ValidationError


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "docs/design/owner-witness-proposal.schema.json").read_text())
EXAMPLES = json.loads((ROOT / "docs/design/owner-witness-proposal.examples.json").read_text())


def artifact(name):
    return {"artifact_id": name, "digest": {"domain": "sha256.raw-bytes", "sha256": "a" * 64},
            "bytes": 1}


def migrate(candidate):
    config = candidate["receiver"]["configuration"]
    config.update(generation=1, effective_from_seq=4, lineage={
        "kind": "committed_epoch", "operation_id": "77777777-7777-4777-8777-777777777777",
        "operation_receipt": artifact("operation"), "reviewed_plan": artifact("plan"),
        "previous_digest": {"domain": "sentinel.config-json/1", "sha256": "b" * 64},
        "inverse_of_operation_id": None})


class OwnerWitnessProposalTests(unittest.TestCase):
    def setUp(self):
        self.validator = Draft202012Validator(SCHEMA)
        self.candidate = copy.deepcopy(EXAMPLES["candidate"])

    def valid(self, value):
        self.validator.validate(value)

    def invalid(self, value):
        with self.assertRaises(ValidationError):
            self.valid(value)

    def test_schema_and_three_synthetic_content_examples(self):
        Draft202012Validator.check_schema(SCHEMA)
        for name in ("request", "candidate", "refusal"):
            with self.subTest(name=name):
                self.valid(EXAMPLES[name])
        self.assertEqual(self.candidate["claim"], "unverified_candidate")
        self.assertEqual(self.candidate["observation_lineage"]["state"], "unavailable")

    def test_example_request_digest_uses_exact_documented_fixture_bytes(self):
        raw = json.dumps(EXAMPLES["request"], sort_keys=True, separators=(",", ":")).encode()
        expected = hashlib.sha256(raw).hexdigest()
        for name in ("candidate", "refusal"):
            self.assertEqual(EXAMPLES[name]["correlation"]["request_digest"],
                             {"domain": "sha256.raw-bytes", "sha256": expected})
        self.assertLessEqual(len(raw), 64 * 1024)
        self.assertLessEqual(len(json.dumps(self.candidate).encode()), 1024 * 1024)
        self.assertLessEqual(len(json.dumps(EXAMPLES["refusal"]).encode()), 8 * 1024)

    def test_unknown_fields_are_refused_at_every_concrete_object_boundary(self):
        def dictionaries(value, path=()):
            if isinstance(value, dict):
                yield path
                for key, child in value.items():
                    yield from dictionaries(child, path + (key,))
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    yield from dictionaries(child, path + (index,))

        for name in ("request", "candidate", "refusal"):
            for path in dictionaries(EXAMPLES[name]):
                with self.subTest(example=name, path=path):
                    changed = copy.deepcopy(EXAMPLES[name])
                    target = changed
                    for key in path:
                        target = target[key]
                    # Even the dynamic applied map refuses non-seat metadata.
                    target["qualified"] = True
                    self.invalid(changed)

    def test_imports_and_native_boot_cannot_promote_candidate_authority(self):
        for key in ("bindingAuthorized", "authenticated", "trusted_context", "response_sha256"):
            changed = copy.deepcopy(self.candidate)
            changed[key] = True
            self.invalid(changed)
        for key, value in (("state", "qualified"), ("metric_source_boot", "boot-a")):
            changed = copy.deepcopy(self.candidate)
            changed["observation_lineage"][key] = value
            self.invalid(changed)
        self.candidate["claim"] = "qualified"
        self.invalid(self.candidate)

    def test_digest_domains_are_not_interchangeable(self):
        targets = [("receiver", "configuration", "digest"),
                   ("producer", "configuration_digest"),
                   ("declaration", "manifest", "digest"),
                   ("correlation", "request_digest")]
        for path in targets:
            for domain in ("sha256", "JCS", "raw-config-file", "unh.scopeDigest"):
                with self.subTest(path=path, domain=domain):
                    changed = copy.deepcopy(self.candidate)
                    target = changed
                    for key in path:
                        target = target[key]
                    target["domain"] = domain
                    self.invalid(changed)

    def test_unsafe_numeric_values_and_noncanonical_timestamps_are_refused(self):
        for value in (-1, 9007199254740992, True, "1", 1.5):
            for key in ("generation", "effective_from_seq"):
                changed = copy.deepcopy(self.candidate)
                changed["receiver"]["configuration"][key] = value
                self.invalid(changed)
            changed = copy.deepcopy(self.candidate)
            changed["receiver"]["observation_cursor"] = value
            self.invalid(changed)
        for value in ("01", "-1", "1e9", 1800000000000000000, "1" * 21):
            changed = copy.deepcopy(self.candidate)
            changed["acquisition"]["captured_ns"] = value
            self.invalid(changed)

    def test_scope_and_inventory_bounds_refuse_slicing_or_oversize(self):
        for count in (0, 65):
            request = copy.deepcopy(EXAMPLES["request"])
            request["scope"]["logical_seats"] = [f"core.seat{i}" for i in range(count)]
            self.invalid(request)
        for count in (-1, 65, True):
            changed = copy.deepcopy(self.candidate)
            changed["identity_mapping"]["inventory_count"] = count
            self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        changed["identity_mapping"]["requested_mappings"] *= 65
        self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        changed["identity_mapping"]["completeness"] = "partial_inventory"
        self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        changed["receiver"]["configuration"]["applied_bindings"] = {
            f"node-{i}": f"core.seat{i}" for i in range(129)}
        self.invalid(changed)

    def test_declaration_roles_and_relative_paths_are_bounded(self):
        for path in ("/private/source-map.json", "../source-map.json", "a/../b", "a/./b",
                     "a//b", "a\\b", "a/%2e%2e/b", "C:/config.json"):
            changed = copy.deepcopy(self.candidate)
            changed["declaration"]["artifacts"][0]["relative_path"] = path
            self.invalid(changed)
        for index in (0, 1, 2):
            changed = copy.deepcopy(self.candidate)
            changed["declaration"]["artifacts"].pop(index)
            self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        changed["declaration"]["artifacts"][3]["role"] = "source_map"
        self.invalid(changed)

    def test_restart_and_migration_are_independent_valid_shape_axes(self):
        for restart in (False, True):
            for migration in (False, True):
                with self.subTest(restart=restart, migration=migration):
                    changed = copy.deepcopy(self.candidate)
                    if restart:
                        selection = changed["receiver"]["selection"]
                        selection["current"]["run_id"] = "receiver-run-2"
                        selection["current"]["launch_request_id"] = "receiver-launch-2"
                        selection["runtime_lineage"] = {
                            "kind": "owner_linked_successor", "owner_relation": artifact("succession")}
                    if migration:
                        migrate(changed)
                    self.valid(changed)

    def test_epoch_and_succession_shapes_refuse_contradictory_metadata(self):
        changed = copy.deepcopy(self.candidate)
        changed["receiver"]["configuration"]["generation"] = 1
        self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        migrate(changed)
        changed["receiver"]["configuration"]["generation"] = 0
        self.invalid(changed)
        changed = copy.deepcopy(self.candidate)
        changed["receiver"]["selection"]["runtime_lineage"]["owner_relation"] = artifact("relation")
        self.invalid(changed)
        changed["receiver"]["selection"]["runtime_lineage"] = {
            "kind": "owner_linked_successor", "owner_relation": None}
        self.invalid(changed)

    def test_rollback_is_another_committed_epoch_shape(self):
        migrate(self.candidate)
        config = self.candidate["receiver"]["configuration"]
        config["generation"] = 2
        config["effective_from_seq"] = 5
        config["lineage"]["inverse_of_operation_id"] = "88888888-8888-4888-8888-888888888888"
        self.valid(self.candidate)
        config["lineage"]["kind"] = "restored_generation"
        self.invalid(self.candidate)

    def test_read_purpose_pins_and_bounded_artifacts_are_required(self):
        changed = copy.deepcopy(EXAMPLES["request"])
        changed["purpose"] = "execution_observation"
        self.invalid(changed)
        self.candidate["acquisition"]["purpose"] = "maintenance"
        self.invalid(self.candidate)
        changed = copy.deepcopy(EXAMPLES["candidate"])
        changed["producer"]["upstream"]["commit"] = "0" * 40
        self.invalid(changed)
        changed = copy.deepcopy(EXAMPLES["candidate"])
        changed["producer"]["upstream"]["content"]["digest"]["sha256"] = "0" * 64
        self.invalid(changed)
        changed = copy.deepcopy(EXAMPLES["candidate"])
        changed["receiver"]["implementation"]["binding_state_schema"]["digest"]["sha256"] = "0" * 64
        self.invalid(changed)
        changed = copy.deepcopy(EXAMPLES["candidate"])
        changed["receiver"]["implementation"]["source_commit"] = "0.8.0a0"
        self.invalid(changed)
        changed = copy.deepcopy(EXAMPLES["candidate"])
        changed["declaration"]["manifest"]["bytes"] = 2097153
        self.invalid(changed)


if __name__ == "__main__":
    unittest.main()
