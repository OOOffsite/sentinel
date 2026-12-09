"""Offline policy identity and explicit migration boundary regressions."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import access_policy as access
from tools import access_policy_migration as migration

ISSUER_A = "https://identity.example/realms/a"
ISSUER_B = "https://identity.example/realms/b"
BINDINGS = {"organization": ISSUER_A}


def legacy_policy():
    return {
        "schema_version": access.LEGACY_VERSION, "revision": 8,
        "namespaces": ["alpha", "beta"],
        "users": [
            {"provider": "organization", "subject": "equal-subject", "enabled": True,
             "session_version": 3, "namespaces": ["alpha"], "daemon_namespaces": [],
             "teams": ["readers"], "admin": True},
            {"provider": "organization", "subject": "disabled-subject", "enabled": False,
             "session_version": 5, "namespaces": ["alpha"], "daemon_namespaces": [],
             "teams": [], "admin": False},
        ],
        "teams": {"readers": {"namespaces": ["beta"], "daemon_namespaces": []}},
        "credentials": [{"id": "reader", "kind": "reader", "sha256": "a" * 64,
                         "expires_at": 1900000000, "revoked": True, "namespaces": ["alpha"],
                         "daemon_namespaces": [], "source_instance": None, "signals": []}],
    }


def policy():
    return dict(legacy_policy(), schema_version=access.VERSION, provider_issuers=dict(BINDINGS))


def raw(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def provenance(source):
    return {"schema_version": migration.PROVENANCE_VERSION,
            "legacy_policy_sha256": hashlib.sha256(source).hexdigest(),
            "approval_reference": "approval:prior-issuer-admission-2026-11-20",
            "provider_issuers": dict(BINDINGS)}


class PolicyValidationTests(unittest.TestCase):
    def test_operating_version_and_legacy_refusal(self):
        self.assertEqual(access.VERSION, "sentinel.access-policy/2")
        self.assertEqual(access.validate_legacy(legacy_policy()), legacy_policy())
        for operation in (access.validate, access.Policy):
            with self.assertRaisesRegex(ValueError, "explicit offline issuer migration"):
                operation(legacy_policy())
        with self.assertRaises(ValueError):
            access.validate_legacy(policy())

    def test_new_map_is_required_and_closed(self):
        for update in ({"provider_issuers": {}}, {"provider_issuers": []},
                       {"provider_issuers": {"foreign": ISSUER_A}}, {"unexpected": True}):
            value = policy(); value.update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                access.validate(value)
        value = policy(); del value["provider_issuers"]
        with self.assertRaises(ValueError):
            access.validate(value)

    def test_config_mapping_must_match_exactly_and_sets_are_not_evidence(self):
        self.assertEqual(access.validate(policy(), BINDINGS), policy())
        configured = {"organization": {"issuer": ISSUER_A, "id": "organization"}}
        self.assertEqual(access.validate(policy(), configured), policy())
        for expected in ({}, {"organization"}, {"organization": ISSUER_B},
                         {"organization": ISSUER_A, "other": ISSUER_B},
                         {"organization": {"id": "organization"}}):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                access.validate(policy(), expected)

    def test_extra_policy_mapping_refused_when_configured(self):
        value = policy(); value["provider_issuers"]["other"] = ISSUER_B
        with self.assertRaises(ValueError):
            access.validate(value, BINDINGS)
        self.assertEqual(access.validate(value, {**BINDINGS, "other": ISSUER_B}), value)

    def test_disabled_users_still_require_binding(self):
        value = policy(); value["users"][1]["provider"] = "disabled-provider"
        with self.assertRaises(ValueError):
            access.validate(value)

    def test_invalid_issuers_and_secret_free_errors(self):
        for issuer in (None, "", "http://identity.example/realm", "https://", "https://user:SECRET@identity.example",
                       ISSUER_A + "/", ISSUER_A + "?SECRET=x", ISSUER_A + "#SECRET", "https://identity.example/../a",
                       "https://identity.example:99999/a", "https://identity.example:invalid/a",
                       "https://identity.example/a\\b", "https://identity.example/a b", "https://identity.example/a\nb"):
            value = policy(); value["provider_issuers"]["organization"] = issuer
            with self.subTest(issuer=issuer), self.assertRaises(ValueError) as caught:
                access.validate(value)
            self.assertNotIn("SECRET", str(caught.exception))

    def test_subject_collision_does_not_transfer_grants(self):
        checked = access.Policy(policy(), BINDINGS)
        self.assertIsNone(checked.human("organization", "equal-subject"))
        self.assertIsNone(checked.human("organization", "equal-subject", issuer=ISSUER_B))
        admitted = checked.human("organization", "equal-subject", 3, issuer=ISSUER_A)
        self.assertEqual(admitted["issuer"], ISSUER_A)
        self.assertEqual(admitted["namespaces"], ["alpha", "beta"])
        self.assertFalse(checked.permits(admitted, "alpha", "ingest"))
        self.assertFalse(checked.permits(admitted, "alpha", "read", daemon=True))
        self.assertIsNone(checked.human("organization", "equal-subject", 2, issuer=ISSUER_A))
        self.assertIsNone(checked.human("organization", "disabled-subject", issuer=ISSUER_A))

    def test_principal_key_includes_exact_issuer_and_no_normalization(self):
        first = access.Policy(policy()).human("organization", "equal-subject", issuer=ISSUER_A)
        changed = policy(); changed["provider_issuers"]["organization"] = ISSUER_B
        second = access.Policy(changed).human("organization", "equal-subject", issuer=ISSUER_B)
        self.assertNotEqual(first["key"], second["key"])
        self.assertIsNone(access.Policy(policy()).human("organization", "equal-subject", issuer=ISSUER_A.replace("identity", "IDENTITY")))

    def test_preserves_legacy_grant_constraints(self):
        for change in (lambda p: p["users"][0].update(admin=False),
                       lambda p: p["users"].append(copy.deepcopy(p["users"][0])),
                       lambda p: p["users"][0].update(daemon_namespaces=["beta"]),
                       lambda p: p["credentials"][0].update(unexpected="secret")):
            value = policy(); change(value)
            with self.assertRaises(ValueError):
                access.validate(value)


class PrivateFileFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix=".policy-tests-", dir=Path(__file__).resolve().parent)
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()

    def write(self, name, data):
        path = self.directory / name
        path.write_bytes(data); path.chmod(0o600)
        return path


class ReloadTests(PrivateFileFixture):
    def test_legacy_file_and_replacement_require_migration(self):
        path = self.write("policy.json", raw(legacy_policy()))
        with self.assertRaisesRegex(ValueError, "migration"):
            access.PolicyFile(path, BINDINGS)
        path.write_bytes(raw(policy()))
        store = access.PolicyFile(path, BINDINGS)
        with self.assertRaisesRegex(ValueError, "migration"):
            store.replace(dict(legacy_policy(), revision=9), 8)
        self.assertEqual(json.loads(path.read_bytes()), policy())

    def test_pins_caller_configuration_and_nested_issuer_values(self):
        path = self.write("policy.json", raw(policy()))
        config = {"organization": {"issuer": ISSUER_A}}
        store = access.PolicyFile(path, config)
        config["organization"]["issuer"] = ISSUER_B
        config["extra"] = {"issuer": ISSUER_B}
        self.assertEqual(store.load().value["provider_issuers"], BINDINGS)
        changed = policy(); changed["revision"] += 1
        changed["provider_issuers"]["organization"] = ISSUER_B
        path.write_bytes(raw(changed))
        with self.assertRaises(ValueError):
            store.load()

    def test_no_configuration_still_pins_initial_policy_binding(self):
        path = self.write("policy.json", raw(policy()))
        store = access.PolicyFile(path)
        changed = policy(); changed["revision"] += 1
        changed["provider_issuers"]["organization"] = ISSUER_B
        with self.assertRaises(ValueError):
            store.replace(changed, 8)
        path.write_bytes(raw(changed))
        with self.assertRaises(ValueError):
            store.load()

    def test_revision_checks_survive_binding_validation(self):
        path = self.write("policy.json", raw(policy()))
        store = access.PolicyFile(path, BINDINGS)
        changed = policy(); changed["users"][0]["session_version"] += 1
        path.write_bytes(raw(changed))
        with self.assertRaisesRegex(ValueError, "revision"):
            store.load()
        changed["revision"] += 1; path.write_bytes(raw(changed))
        self.assertEqual(store.load().revision, 9)
        self.assertIsNone(store.load().human("organization", "equal-subject", 3, issuer=ISSUER_A))
        path.write_bytes(raw(policy()))
        with self.assertRaisesRegex(ValueError, "revision"):
            store.load()

    def test_duplicate_binding_json_fails_on_reload(self):
        path = self.write("policy.json", raw(policy()))
        store = access.PolicyFile(path)
        content = raw(policy()).replace(b'"organization": "' + ISSUER_A.encode() + b'"',
                                       b'"organization": "' + ISSUER_A.encode() + b'", "organization": "' + ISSUER_B.encode() + b'"')
        path.write_bytes(content)
        with self.assertRaises(ValueError):
            store.load()


class MigrationDocumentTests(unittest.TestCase):
    def test_exact_raw_hashes_preserve_all_grants_and_increment_once(self):
        source = raw(legacy_policy()); evidence = raw(provenance(source))
        output, receipt = migration.migration_document(source, evidence)
        value = json.loads(output)
        self.assertEqual(value["revision"], 9)
        self.assertEqual(value["schema_version"], access.VERSION)
        self.assertEqual(value["provider_issuers"], BINDINGS)
        for key in ("users", "teams", "credentials", "namespaces"):
            self.assertEqual(value[key], legacy_policy()[key])
        for field, data in (("legacy_policy_sha256", source), ("issuer_provenance_sha256", evidence), ("policy_sha256", output)):
            self.assertEqual(receipt[field], hashlib.sha256(data).hexdigest())

    def test_semantically_equal_but_different_raw_source_is_not_approved(self):
        source = raw(legacy_policy()); evidence = raw(provenance(source))
        with self.assertRaises(ValueError):
            migration.migration_document(source + b"\n", evidence)

    def test_missing_extra_invalid_or_duplicate_evidence_fails(self):
        source = raw(legacy_policy())
        for mutate in (lambda p: p.pop("approval_reference"),
                       lambda p: p.update(approval_reference="yes"),
                       lambda p: p.update(legacy_policy_sha256="b" * 64),
                       lambda p: p.update(provider_issuers={}),
                       lambda p: p["provider_issuers"].update(other=ISSUER_B),
                       lambda p: p["provider_issuers"].update(organization="http://identity.example/a"),
                       lambda p: p.update(current_gateway_config={"issuer": ISSUER_A})):
            value = provenance(source); mutate(value)
            with self.assertRaises(ValueError):
                migration.migration_document(source, raw(value))
        evidence = raw(provenance(source)).replace(b'"provider_issuers": {', b'"provider_issuers": {}, "provider_issuers": {')
        with self.assertRaises(ValueError):
            migration.migration_document(source, evidence)

    def test_disabled_provider_requires_prior_evidence(self):
        value = legacy_policy(); value["users"][1]["provider"] = "disabled-provider"
        source = raw(value); evidence = provenance(source)
        with self.assertRaises(ValueError):
            migration.migration_document(source, raw(evidence))
        evidence["provider_issuers"]["disabled-provider"] = ISSUER_B
        output, _ = migration.migration_document(source, raw(evidence))
        self.assertFalse(json.loads(output)["users"][1]["enabled"])

    def test_refuses_v2_source_revision_overflow_and_duplicate_source(self):
        overflow = legacy_policy(); overflow["revision"] = 9007199254740991
        duplicate = raw(legacy_policy()).replace(b'"revision": 8', b'"revision": 8, "revision": 9')
        for source in (raw(policy()), raw(overflow), duplicate):
            with self.assertRaises(ValueError):
                migration.migration_document(source, raw(provenance(source)))


class MigrationFileTests(PrivateFileFixture):
    def setUp(self):
        super().setUp()
        self.source_raw = raw(legacy_policy())
        self.source = self.write("legacy.json", self.source_raw)
        self.evidence = self.write("provenance.json", raw(provenance(self.source_raw)))
        self.output = self.directory / "new-policy.json"
        self.receipt = self.directory / "receipt.json"

    def migrate(self):
        return migration.migrate(self.source, self.evidence, self.output, self.receipt)

    def test_new_private_outputs_source_unchanged(self):
        receipt = self.migrate()
        self.assertEqual(self.source.read_bytes(), self.source_raw)
        self.assertEqual(json.loads(self.receipt.read_bytes()), receipt)
        self.assertEqual(hashlib.sha256(self.output.read_bytes()).hexdigest(), receipt["policy_sha256"])
        for path in (self.output, self.receipt):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.stat().st_uid, os.getuid())

    def test_no_overwrite_of_either_destination_or_source(self):
        for path in (self.output, self.receipt):
            path.write_bytes(b"preserve")
            with self.assertRaises((OSError, ValueError)):
                self.migrate()
            self.assertEqual(path.read_bytes(), b"preserve")
            path.unlink()
        with self.assertRaises(ValueError):
            migration.migrate(self.source, self.evidence, self.source, self.receipt)
        self.assertEqual(self.source.read_bytes(), self.source_raw)

    def test_symlink_input_output_and_parent_refused(self):
        linked = self.directory / "linked-source"
        linked.symlink_to(self.source)
        with self.assertRaises(ValueError):
            migration.migrate(linked, self.evidence, self.output, self.receipt)
        self.output.symlink_to(self.directory / "absent")
        with self.assertRaises(ValueError):
            self.migrate()
        self.output.unlink()
        parent = self.directory / "linked-parent"; parent.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaises(ValueError):
            migration.migrate(self.source, self.evidence, parent / "new-policy.json", self.receipt)

    def test_unsafe_modes_and_unbounded_input_refused(self):
        for path in (self.source, self.evidence):
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                self.migrate()
            path.chmod(0o600)
        self.evidence.write_bytes(b" " * (access.MAX_POLICY + 1))
        with self.assertRaises(ValueError):
            self.migrate()
        self.assertFalse(self.output.exists())

    def test_same_destinations_or_writable_output_directory_refused(self):
        with self.assertRaises(ValueError):
            migration.migrate(self.source, self.evidence, self.output, self.output)
        self.directory.chmod(0o777)
        try:
            with self.assertRaises(ValueError):
                self.migrate()
        finally:
            self.directory.chmod(0o700)

    def test_receipt_publish_failure_rolls_back_only_own_policy(self):
        link = os.link
        def race(source, target, **kwargs):
            if target == self.receipt.name:
                self.receipt.write_bytes(b"foreign-receipt")
            return link(source, target, **kwargs)
        with patch.object(migration.os, "link", side_effect=race), self.assertRaises(FileExistsError):
            self.migrate()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.receipt.read_bytes(), b"foreign-receipt")
        self.assertFalse(list(self.directory.glob(".policy-migration-*")))

    def test_rollback_preserves_concurrently_replaced_policy(self):
        link = os.link
        def race(source, target, **kwargs):
            if target == self.receipt.name:
                self.output.unlink(); self.output.write_bytes(b"foreign-policy")
                raise OSError("synthetic failure")
            return link(source, target, **kwargs)
        with patch.object(migration.os, "link", side_effect=race), self.assertRaises(OSError):
            self.migrate()
        self.assertEqual(self.output.read_bytes(), b"foreign-policy")

    def test_cli_failure_does_not_print_input_or_exception_details(self):
        self.evidence.write_bytes(b'{"secret":"DO-NOT-DISCLOSE"}')
        error = io.StringIO()
        with patch("sys.stderr", error), self.assertRaises(SystemExit) as caught:
            migration.main(["--source", str(self.source), "--provenance", str(self.evidence),
                            "--destination", str(self.output), "--receipt", str(self.receipt)])
        self.assertEqual(caught.exception.code, 1)
        self.assertNotIn("DO-NOT-DISCLOSE", error.getvalue())
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
