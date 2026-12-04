"""Independent mutations of retained witness bytes, never owner acquisition.

Outer artifact references are rehashed when corrupting an inner contract so a
failure exercises semantic comparison rather than merely checksum rejection.
All input bytes are disposable fixtures; no provider or receiver is contacted.
"""
import copy
from dataclasses import FrozenInstanceError
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import owner_witness_validation as validation
import owner_witness_context as context
import config_epochs
import sentinel
from test_owner_witness_validation import build_candidate_fixture, raw


def references(value):
    if isinstance(value, dict):
        if set(value) == {"artifact_id", "digest", "bytes"}:
            yield value
        else:
            for child in value.values():
                yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)


class OwnerWitnessAdversarialTests(unittest.TestCase):
    def setUp(self):
        self.request, self.candidate, self.artifacts, self.now = build_candidate_fixture()

    def reset(self):
        self.setUp()

    def rebind_request(self):
        self.candidate["correlation"]["request_digest"]["sha256"] = hashlib.sha256(
            raw(self.request)).hexdigest()

    def replace(self, reference, value):
        payload = value if type(value) is bytes else raw(value)
        identifier = reference["artifact_id"]
        self.artifacts[identifier] = payload
        for ref in [*references(self.request), *references(self.candidate)]:
            if ref["artifact_id"] == identifier:
                ref["bytes"] = len(payload)
                ref["digest"]["sha256"] = hashlib.sha256(payload).hexdigest()
        self.rebind_request()

    def artifact(self, reference):
        return json.loads(self.artifacts[reference["artifact_id"]])

    def add_artifact(self, identifier, value):
        payload = value if type(value) is bytes else raw(value)
        self.artifacts[identifier] = payload
        return {"artifact_id": identifier, "digest": {"domain": "sha256.raw-bytes",
                "sha256": hashlib.sha256(payload).hexdigest()}, "bytes": len(payload)}

    def migrate_retained_claim(self):
        """Express a real migration contract without inventing any new sample."""
        receiver = self.candidate["receiver"]
        config = self.artifact(receiver["operational_config"])
        before = {**config, "bindings": {}}
        operation = "77777777-7777-4777-8777-777777777777"
        boundary = receiver["observation_cursor"] + 1
        plan = {"schema_version": "1.0.0", "operation_id": operation,
                "kind": "binding_transition", "rollback_of": None,
                "db_path": "/tmp/witness-fixture/journal.sqlite",
                "config_path": "/tmp/witness-fixture/source.json",
                "operation_dir": "/tmp/witness-fixture/migration",
                "old_config": before, "new_config": config,
                "old_digest": sentinel.digest(before), "new_digest": sentinel.digest(config),
                "expected_generation": 0, "start_seq": boundary,
                "journal_revision": "a" * 64}
        receipt = config_epochs._receipt(plan)
        lineage = {"kind": "committed_epoch", "operation_id": operation,
                   "operation_receipt": self.add_artifact("migration-receipt", receipt),
                   "reviewed_plan": self.add_artifact("migration-plan", plan),
                   "previous_digest": {"domain": "sentinel.config-json/1", "sha256": plan["old_digest"]},
                   "inverse_of_operation_id": None}
        receiver["configuration"].update(generation=1, effective_from_seq=boundary, lineage=lineage)
        ref = receiver["binding_state_frame"]
        frame = self.artifact(ref)
        frame["configuration"].update(generation=1, effective_from_seq=boundary,
                                      origin="receiver_migration", operation_id=operation)
        for row in frame["bindings"]:
            for field in row["fields"].values():
                for point in field["support"]:
                    point["received_under_current_config"] = False
                if field["blocker"]:
                    field["blocker"]["received_under_current_config"] = False
        self.replace(ref, frame)
        return frame

    def context_pins(self):
        candidate = self.candidate; receiver = candidate["receiver"]
        return context.ComparisonPins(
            candidate["scope"]["project_id"], candidate["scope"]["namespace"],
            candidate["acquisition"]["owner_id"], candidate["acquisition"]["manager_incarnation"],
            receiver["selection"]["current"]["service_id"], "http://127.0.0.1:8766", receiver["mode"],
            receiver["selection"]["current"]["run_id"], receiver["receiver_epoch"],
            receiver["configuration"]["generation"], receiver["configuration"]["digest"]["sha256"],
            candidate["producer"]["instance_id"], receiver["implementation"]["source_commit"])

    def begin_context(self):
        ctx = context.begin_comparison(self.context_pins(), self.request["declaration_manifest"],
                                       self.request["scope"]["logical_seats"])
        self.request = json.loads(ctx.request_bytes)
        self.candidate["correlation"]["request_id"] = self.request["request_id"]
        self.candidate["correlation"]["nonce"] = self.request["nonce"]
        self.rebind_request()
        return ctx

    def check(self, *, request=None, response=None, artifacts=None, now=None):
        return validation.validate_content(
            raw(self.request) if request is None else request,
            raw(self.candidate) if response is None else response,
            self.artifacts if artifacts is None else artifacts,
            now_ns=self.now if now is None else now)

    def refuse(self, **kwargs):
        with self.assertRaises(validation.WitnessValidationError) as captured:
            self.check(**kwargs)
        self.assertNotIn("source-node", str(captured.exception))
        return captured.exception

    def test_actual_bytes_validate_only_as_immutable_comparison_content(self):
        result = self.check()
        self.assertTrue(result.comparison_only)
        self.assertFalse(result.qualified)
        self.assertEqual(result.native_record_lineage, "unavailable")
        self.assertTrue(result.unresolved_checks)
        self.assertEqual(result.request_sha256, hashlib.sha256(raw(self.request)).hexdigest())
        self.assertEqual(result.response_sha256, hashlib.sha256(raw(self.candidate)).hexdigest())
        retained = result.response_bytes
        self.candidate["acquisition"]["owner_id"] = "replaced-owner"
        self.artifacts.clear()
        self.assertEqual(result.response_bytes, retained)
        with self.assertRaises((FrozenInstanceError, AttributeError, TypeError)):
            result.qualified = True

    def test_strict_json_never_accepts_duplicate_keys_nonfinite_or_invalid_utf8(self):
        request = raw(self.request)
        candidate = raw(self.candidate)
        malformed = [
            candidate[:-1] + b',"kind":"candidate"}',
            candidate[:-1] + b',"unexpected":NaN}',
            candidate[:-1] + b',"unexpected":Infinity}',
            b'\xff' + candidate,
            candidate + b'{}',
            candidate[:-1] + b',"unexpected":' + b'9' * 5000 + b'}',
        ]
        for body in malformed:
            with self.subTest(body=body[:24]):
                self.refuse(response=body)
        self.refuse(request=request[:-1] + b',"purpose":"binding_witness_read"}')

    def test_boundaries_apply_to_raw_encoded_bytes_before_json_parsing(self):
        self.refuse(request=b" " * (64 * 1024) + raw(self.request))
        self.refuse(response=b" " * (1024 * 1024) + raw(self.candidate))
        refusal = {"schema": self.candidate["schema"], "kind": "refusal",
                   "correlation": self.candidate["correlation"], "reason": "owner_unavailable"}
        self.refuse(response=b" " * (8 * 1024) + raw(refusal))

    def test_every_correlated_identity_must_match_the_request(self):
        changes = [("request_id", "22222222-2222-4222-8222-222222222222"),
                   ("nonce", "f" * 64), ("request_digest", {"domain": "sha256.raw-bytes", "sha256": "0" * 64})]
        for key, value in changes:
            with self.subTest(key=key):
                self.reset(); self.candidate["correlation"][key] = value; self.refuse()
        for key, value in (("project_id", "other"), ("namespace", "other"),
                           ("logical_seats", ["other.operator"])):
            with self.subTest(scope=key):
                self.reset(); self.candidate["scope"][key] = value; self.refuse()

    def test_imported_owner_flags_never_grant_authority(self):
        for key in ("qualified", "bindingAuthorized", "trusted_context", "authenticated"):
            with self.subTest(key=key):
                self.reset(); self.candidate[key] = True; self.refuse()
        self.reset(); self.candidate["observation_lineage"]["metric_source_boot"] = "native-boot"
        self.refuse()

    def test_missing_changed_or_conflicting_artifact_bytes_refuse(self):
        ref = self.candidate["native"]["topology_readback"]
        identifier = ref["artifact_id"]
        missing = dict(self.artifacts); del missing[identifier]
        self.refuse(artifacts=missing)
        changed = dict(self.artifacts); changed[identifier] += b" "
        self.refuse(artifacts=changed)
        self.candidate["declaration"]["manifest"]["bytes"] += 1
        self.refuse()

    def test_unreferenced_artifacts_and_lazy_mapping_substitutes_refuse(self):
        extra = dict(self.artifacts); extra["not-requested"] = b"opaque"
        self.refuse(artifacts=extra)
        class CallerMapping(dict):
            pass
        self.refuse(artifacts=CallerMapping(self.artifacts))

    def test_aggregate_artifact_limit_cannot_be_bypassed_by_small_candidate(self):
        opaque = [self.candidate["declaration"]["manifest"],
                  *(row["content"] for row in self.candidate["declaration"]["artifacts"]
                    if row["role"] != "generated_config"),
                  self.candidate["receiver"]["selection"]["original"]["owner_receipt"],
                  self.candidate["producer"]["selection"]["original"]["owner_receipt"],
                  self.candidate["native"]["topology_readback"],
                  self.candidate["receiver"]["implementation"]["source_manifest"]]
        self.assertEqual(len({ref["artifact_id"] for ref in opaque}), 9)
        for ref in opaque:
            self.replace(ref, b"x" * (2 * 1024 * 1024))
        error = self.refuse()
        self.assertEqual(error.code, "artifact_bound")

    def test_raw_digest_domain_is_not_replaceable_with_canonical_domain(self):
        self.candidate["receiver"]["operational_config"]["digest"]["domain"] = "sentinel.config-json/1"
        self.refuse()
        self.reset()
        self.candidate["receiver"]["configuration"]["digest"] = copy.deepcopy(
            self.candidate["receiver"]["operational_config"]["digest"])
        self.refuse()

    def test_duplicate_or_ambiguous_declaration_entries_refuse(self):
        original = copy.deepcopy(self.candidate["declaration"]["artifacts"][0])
        self.candidate["declaration"]["artifacts"].append(original)
        self.refuse()
        self.reset()
        self.candidate["declaration"]["artifacts"][1]["relative_path"] = (
            self.candidate["declaration"]["artifacts"][0]["relative_path"])
        self.refuse()

    def test_generated_configuration_cannot_contain_an_applied_binding(self):
        ref = next(row["content"] for row in self.candidate["declaration"]["artifacts"]
                   if row["role"] == "generated_config")
        generated = self.artifact(ref)
        generated["bindings"] = copy.deepcopy(self.candidate["receiver"]["configuration"]["applied_bindings"])
        self.replace(ref, generated)
        self.refuse()

    def test_non_binding_config_difference_survives_rehashing_and_refuses(self):
        ref = self.candidate["receiver"]["operational_config"]
        config = self.artifact(ref)
        config["title"] = "Different declared project"
        self.replace(ref, config)
        self.refuse()

    def test_receiver_frame_identity_cannot_be_retargeted_by_rehashing(self):
        for key, value in (("project_id", "other"), ("namespace", "other"),
                           ("receiver_epoch", "other-epoch"), ("module_version", "0.9.0a0")):
            with self.subTest(key=key):
                self.reset(); ref = self.candidate["receiver"]["binding_state_frame"]
                frame = self.artifact(ref); frame[key] = value; self.replace(ref, frame); self.refuse()

    def test_frame_generation_digest_or_cursor_mismatch_refuses(self):
        for path, value in ((("configuration", "generation"), 7),
                            (("configuration", "digest"), "f" * 64),
                            (("observation_cursor",), 9007199254740991)):
            with self.subTest(path=path):
                self.reset(); ref = self.candidate["receiver"]["binding_state_frame"]
                frame = self.artifact(ref); target = frame
                for key in path[:-1]: target = target[key]
                target[path[-1]] = value; self.replace(ref, frame); self.refuse()

    def test_metric_boot_cannot_be_copied_from_current_native_identity(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref)
        frame["producer"]["metric_source_boot"] = self.candidate["native"]["source_boot_epoch"]
        self.replace(ref, frame)
        self.refuse()

    def test_fresh_display_cannot_mask_stale_original_presence_support(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref)
        row = frame["bindings"][0]
        presence = row["fields"]["presence"]
        self.assertTrue(presence["support"])
        expired = str(int(frame["captured_ns"]) - (frame["configuration"]["ttl_seconds"] + 1) * 10**9)
        for point in presence["support"]:
            point["observed_ns"] = expired
        presence["source_ns"] = expired
        # Hashes now agree, but the claimed fresh/running derived state does not.
        self.replace(ref, frame)
        self.refuse()

    def test_field_and_row_derived_values_must_agree(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref)
        frame["bindings"][0]["fields"]["presence"]["value"] = "unknown"
        self.replace(ref, frame)
        self.refuse()

    def test_one_record_sequence_cannot_describe_distinct_metric_fields(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref); fields = frame["bindings"][0]["fields"]
        self.assertTrue(fields["presence"]["support"])
        self.assertTrue(fields["activity"]["support"])
        fields["activity"]["support"][0]["seq"] = fields["presence"]["support"][0]["seq"]
        self.replace(ref, frame)
        self.refuse()

    def test_receipt_order_flag_must_match_actual_epoch_boundary(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref)
        support = frame["bindings"][0]["fields"]["presence"]["support"][0]
        support["received_under_current_config"] = not support["received_under_current_config"]
        self.replace(ref, frame)
        self.refuse()

    def test_retained_metric_receipt_cannot_be_after_frame_capture(self):
        ref = self.candidate["receiver"]["binding_state_frame"]
        frame = self.artifact(ref)
        frame["bindings"][0]["fields"]["presence"]["support"][0]["received_ns"] = str(
            int(frame["captured_ns"]) + 1)
        self.replace(ref, frame)
        self.refuse()

    def test_private_receipt_cannot_change_native_or_exporter_identity(self):
        for key, value in (("source_boot_epoch", "other-boot"), ("source_host_id", "other-host"),
                           ("instance_id", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
                           ("namespace", "other"), ("rig_id", "other-rig")):
            with self.subTest(key=key):
                self.reset(); ref = self.candidate["identity_mapping"]["receipt"]
                receipt = self.artifact(ref); receipt["binding"][key] = value
                self.replace(ref, receipt); self.refuse()

    def test_receipt_mapping_count_and_uniqueness_are_semantic_checks(self):
        ref = self.candidate["identity_mapping"]["receipt"]
        receipt = self.artifact(ref)
        receipt["mappings"].append(copy.deepcopy(receipt["mappings"][0]))
        receipt["inventory_source"]["response_count"] = len(receipt["mappings"])
        self.candidate["identity_mapping"]["inventory_count"] = len(receipt["mappings"])
        self.replace(ref, receipt); self.refuse()
        self.reset(); ref = self.candidate["identity_mapping"]["receipt"]
        receipt = self.artifact(ref); receipt["inventory_source"]["response_count"] += 1
        self.replace(ref, receipt); self.refuse()

    def test_complete_inventory_can_exceed_requested_scope_without_claiming_its_seats(self):
        ref = self.candidate["identity_mapping"]["receipt"]
        receipt = self.artifact(ref)
        receipt["mappings"].extend({"raw_node_id": f"unrequested-{number}",
                                    "exported_node_id": f"{number:032x}"} for number in range(1, 64))
        receipt["inventory_source"]["response_count"] = 64
        self.candidate["identity_mapping"]["inventory_count"] = 64
        self.replace(ref, receipt)
        result = self.check()
        self.assertFalse(result.qualified)
        retained = json.loads(result.response_bytes)
        self.assertEqual(len(retained["identity_mapping"]["requested_mappings"]), 1)
        receipt["mappings"].append({"raw_node_id": "overflow", "exported_node_id": "f" * 32})
        receipt["inventory_source"]["response_count"] = 65
        self.candidate["identity_mapping"]["inventory_count"] = 65
        self.replace(ref, receipt)
        self.refuse()

    def test_requested_mapping_must_exist_in_retained_receipt(self):
        self.candidate["identity_mapping"]["requested_mappings"][0]["native_node_id"] = "missing-node"
        self.refuse()

    def test_same_run_cannot_hide_changed_receiver_or_exporter_selection(self):
        for component in ("receiver", "producer"):
            with self.subTest(component=component):
                self.reset()
                self.candidate[component]["selection"]["current"]["run_id"] = "replacement-run"
                self.refuse()

    def test_successor_content_adds_required_owner_check_without_authorizing_it(self):
        selection = self.candidate["receiver"]["selection"]
        selection["current"]["run_id"] = "successor-run"
        selection["current"]["launch_request_id"] = "successor-launch"
        selection["runtime_lineage"] = {"kind": "owner_linked_successor", "owner_relation":
            self.add_artifact("successor-claim", b"Unverified successor relation bytes")}
        result = self.check()
        self.assertFalse(result.qualified)
        self.assertIn("owner_authorized_successor_relation", result.unresolved_checks)

    def test_binding_migration_preserves_old_cohorts_and_requires_current_owner_selection(self):
        before = self.artifact(self.candidate["receiver"]["binding_state_frame"])
        migrated = self.migrate_retained_claim()
        result = self.check()
        self.assertFalse(result.qualified)
        self.assertIn("current_non_superseded_migration_and_owner_selected_configuration", result.unresolved_checks)
        self.assertEqual(migrated["observation_cursor"], before["observation_cursor"])
        self.assertEqual(migrated["bindings"][0]["sample_ns"], before["bindings"][0]["sample_ns"])
        for view in migrated["bindings"][0]["fields"].values():
            self.assertTrue(all(not point["received_under_current_config"] for point in view["support"]))
        self.assertEqual(result.native_record_lineage, "unavailable")

    def test_migration_receipt_must_join_plan_and_current_frame_exactly(self):
        for key, value in (("new_digest", "0" * 64), ("generation", 2), ("start_seq", 999)):
            with self.subTest(key=key):
                self.reset(); self.migrate_retained_claim()
                ref = self.candidate["receiver"]["configuration"]["lineage"]["operation_receipt"]
                receipt = self.artifact(ref); receipt[key] = value
                self.replace(ref, receipt); self.refuse()

    def test_time_closure_rejects_expiry_future_capture_and_uint64_overflow(self):
        self.refuse(now=self.now + 31_000_000_000)
        self.refuse(now=True)
        for key, value in (("captured_ns", str(self.now + 1)),
                           ("valid_until_ns", str(self.now + 31_000_000_000)),
                           ("captured_ns", "18446744073709551616")):
            with self.subTest(key=key, value=value):
                self.reset(); self.candidate["acquisition"][key] = value; self.refuse()

    def test_refusal_is_only_correlated_content_not_authoritative_owner_rejection(self):
        refusal = {"schema": self.candidate["schema"], "kind": "refusal",
                   "correlation": self.candidate["correlation"], "reason": "owner_unavailable"}
        result = self.check(response=raw(refusal), artifacts={})
        self.assertFalse(result.qualified)
        self.assertTrue(result.comparison_only)
        self.assertTrue(result.unresolved_checks)
        refusal["correlation"]["nonce"] = "9" * 64
        self.refuse(response=raw(refusal), artifacts={})

    def test_real_semantic_validation_through_context_never_acquires_authority(self):
        with patch.object(context.time, "time_ns", return_value=self.now), \
             patch.object(context.time, "monotonic_ns", return_value=100_000):
            ctx = self.begin_context()
            result = context.compare_response(ctx, raw(self.candidate), self.artifacts)
            self.assertFalse(result.content.qualified)
            self.assertEqual(result.owner_authority, "unavailable")
            self.assertEqual(result.native_record_lineage, "unavailable")
            with self.assertRaises(context.ComparisonError) as acquired:
                context.require_qualified_owner(ctx)
            self.assertEqual(acquired.exception.code, "owner_interface_unavailable")
            with self.assertRaises(context.ComparisonError) as replay:
                context.compare_response(ctx, raw(self.candidate), self.artifacts)
            self.assertEqual(replay.exception.code, "context_consumed")

    def test_foreign_pending_context_cannot_accept_same_shape_and_other_nonce(self):
        with patch.object(context.time, "time_ns", return_value=self.now), \
             patch.object(context.time, "monotonic_ns", return_value=100_000):
            first = self.begin_context()
            first_body = raw(self.candidate)
            second = self.begin_context()
            with self.assertRaises(validation.WitnessValidationError) as mismatch:
                context.compare_response(second, first_body, self.artifacts)
            self.assertEqual(mismatch.exception.code, "correlation_mismatch")
            accepted = context.compare_response(first, first_body, self.artifacts)
            self.assertFalse(accepted.content.qualified)
            with self.assertRaises(context.ComparisonError) as consumed:
                context.compare_response(second, raw(self.candidate), self.artifacts)
            self.assertEqual(consumed.exception.code, "context_consumed")

    def test_cached_content_object_cannot_replace_raw_response_validation(self):
        with patch.object(context.time, "time_ns", return_value=self.now), \
             patch.object(context.time, "monotonic_ns", return_value=100_000):
            ctx = self.begin_context()
            cached = self.check()
            with self.assertRaises(validation.WitnessValidationError) as refused:
                context.compare_response(ctx, cached, self.artifacts)
            self.assertEqual(refused.exception.code, "byte_bound")
            with self.assertRaises(context.ComparisonError) as consumed:
                context.compare_response(ctx, raw(self.candidate), self.artifacts)
            self.assertEqual(consumed.exception.code, "context_consumed")


if __name__ == "__main__":
    unittest.main()
