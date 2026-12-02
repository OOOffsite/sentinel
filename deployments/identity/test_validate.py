"""Offline boundary tests; creates only temporary files under this directory."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import validate

DIGEST = "0123456789abcdef" * 4


def valid_env():
    return {
        "KEYCLOAK_BASE_IMAGE": f"quay.io/keycloak/keycloak:26.8.2@sha256:{DIGEST}",
        "KEYCLOAK_IMAGE": f"sha256:{DIGEST}",
        "POSTGRES_IMAGE": f"postgres:17.7-bookworm@sha256:{DIGEST}",
        "KEYCLOAK_HOSTNAME": "https://login.test-company.net",
        "KEYCLOAK_HTTP_PORT": "8180",
        "TRUSTED_PROXY_CIDRS": "172.20.0.1/32",
        "POSTGRES_UID": "999",
    }


class ConfigurationTests(unittest.TestCase):
    def test_template(self):
        validate.validate_template()

    def test_complete_nonsecret_values(self):
        validate.validate_values(valid_env())

    def test_unpinned_and_placeholder_images(self):
        for key in ("KEYCLOAK_BASE_IMAGE", "KEYCLOAK_IMAGE", "POSTGRES_IMAGE"):
            for value in ("", "latest", "sha256:" + "0" * 64):
                with self.subTest(key=key, value=value), self.assertRaises(validate.Invalid):
                    validate.validate_values(valid_env() | {key: value})

    def test_upstream_base_cannot_replace_optimized_image(self):
        with self.assertRaises(validate.Invalid):
            validate.validate_values(valid_env() | {"KEYCLOAK_IMAGE": valid_env()["KEYCLOAK_BASE_IMAGE"]})

    def test_hostname_restrictions(self):
        for host in ("http://login.test-company.net", "https://identity.example.net",
                     "https://login.test-company.net/", "https://evil@login.test-company.net",
                     "https://login.test-company.net?q=secret", "https://127.0.0.1",
                     "https://login.test-company.net:8080"):
            with self.subTest(host=host), self.assertRaises(validate.Invalid):
                validate.validate_values(valid_env() | {"KEYCLOAK_HOSTNAME": host})

    def test_no_wildcard_or_subnet_proxy_trust(self):
        for peers in ("", "0.0.0.0/0", "::/0", "172.20.0.0/16", "0.0.0.0/32", "proxy.local"):
            with self.subTest(peers=peers), self.assertRaises(validate.Invalid):
                validate.validate_values(valid_env() | {"TRUSTED_PROXY_CIDRS": peers})

    def test_bad_port_and_root_postgres(self):
        for key, value in (("KEYCLOAK_HTTP_PORT", "80"), ("KEYCLOAK_HTTP_PORT", "65536"),
                           ("KEYCLOAK_HTTP_PORT", "0.0.0.0:8180"), ("POSTGRES_UID", "0")):
            with self.subTest(key=key, value=value), self.assertRaises(validate.Invalid):
                validate.validate_values(valid_env() | {key: value})


class FileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix=".identity-test-", dir=validate.HERE)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def write(self, name, content, mode=0o600):
        path = self.root / name
        path.write_bytes(content)
        path.chmod(mode)
        return path

    def test_standalone_installation_allows_external_config_and_secrets(self):
        # Simulate /opt/identity without relying on this checkout's ancestors.
        with patch.object(Path, "exists", return_value=False):
            root = validate.source_root(Path("/opt/identity"))
        self.assertEqual(root, Path("/opt/identity"))
        self.assertFalse(Path("/etc/identity/identity.env").is_relative_to(root))
        self.assertFalse(Path("/etc/identity/app-password").is_relative_to(root))
        self.assertTrue(Path("/opt/identity/app-password").is_relative_to(root))
        path = self.write("outside-stack-secret", b"x" * 40)
        with patch.object(validate, "REPOSITORY", root):
            self.assertEqual(validate.secret_bytes(str(path), label="TEST_SECRET", owner=os.getuid()), b"x" * 40)

    def test_checkout_root_recognizes_worktree_git_file(self):
        checkout = self.root / "checkout"
        stack = checkout / "deployments" / "identity"
        stack.mkdir(parents=True)
        (checkout / ".git").write_text("gitdir: /unused/test-fixture\n")
        self.assertEqual(validate.source_root(stack), checkout)

    def read_secret(self, path, **kwargs):
        # Treat fixture files as outside the repository, without touching /tmp.
        with patch.object(validate, "REPOSITORY", self.root / "other-checkout"):
            return validate.secret_bytes(str(path), label="TEST_SECRET", owner=os.getuid(), **kwargs)

    def test_literal_password_and_single_newline_preserved(self):
        secret = b"literal-${do-not-expand}-'quoted'-\\-" * 2
        path = self.write("secret", secret + b"\n")
        self.assertEqual(self.read_secret(path), secret)

    def test_world_or_group_readable_secret_rejected(self):
        for mode in (0o644, 0o640, 0o666):
            path = self.write("secret", b"x" * 40, mode)
            with self.subTest(mode=mode), self.assertRaises(validate.Invalid):
                self.read_secret(path)

    def test_symlink_rejected(self):
        target = self.write("secret", b"x" * 40)
        link = self.root / "link"
        link.symlink_to(target)
        with self.assertRaises(validate.Invalid):
            self.read_secret(link)

    def test_repository_secrets_rejected(self):
        path = self.write("secret", b"x" * 40)
        with self.assertRaises(validate.Invalid):
            validate.secret_bytes(str(path), label="TEST_SECRET", owner=os.getuid())

    def test_wrong_owner_rejected(self):
        path = self.write("secret", b"x" * 40)
        with patch.object(validate, "REPOSITORY", self.root / "other-checkout"), self.assertRaises(validate.Invalid):
            validate.secret_bytes(str(path), label="TEST_SECRET", owner=os.getuid() + 1)

    def test_malformed_secret_rejected_without_exposure(self):
        for payload in (b"short", b"x" * 40 + b"\n\n", b"x" * 40 + b"\0", b"x" * 1025):
            path = self.write("secret", payload)
            with self.subTest(size=len(payload)), self.assertRaises(validate.Invalid) as caught:
                self.read_secret(path)
            self.assertNotIn(payload.decode(errors="replace"), str(caught.exception))

    def test_literal_dotenv_never_executes(self):
        for content in (b"PASSWORD=do-not-print-me", b"KEYCLOAK_IMAGE=$(touch bad)",
                        b"KEYCLOAK_IMAGE=x\nKEYCLOAK_IMAGE=y",
                        b"KEYCLOAK_DB_PASSWORD_FILE=/etc/identity/key #suffix",
                        b"KEYCLOAK_DB_PASSWORD_FILE=/etc/identity/key#suffix",
                        b"KEYCLOAK_DB_PASSWORD_FILE=/etc/identity/key name"):
            path = self.write("config", content)
            with self.assertRaises(validate.Invalid) as caught:
                validate.read_env(path)
            self.assertNotIn("do-not-print-me", str(caught.exception))

    def test_runtime_config_and_duplicate_password_checks(self):
        secrets = {
            "POSTGRES_ADMIN_PASSWORD_FILE": b"admin" * 8,
            "KEYCLOAK_DB_PASSWORD_FILE": b"application" * 4,
            "POSTGRES_APP_INIT_PASSWORD_FILE": b"application" * 4,
            "BOOTSTRAP_ADMIN_USERNAME_FILE": b"initial-operator",
            "BOOTSTRAP_ADMIN_PASSWORD_FILE": b"bootstrap" * 5,
        }
        env = valid_env() | {key: key for key in secrets}
        with patch.object(validate, "secret_bytes", side_effect=lambda path, **_: secrets[path]):
            validate.validate_secrets(env, bootstrap=True)
            secrets["POSTGRES_APP_INIT_PASSWORD_FILE"] = b"mismatch" * 6
            with self.assertRaises(validate.Invalid):
                validate.validate_secrets(env, bootstrap=True)

    def test_template_refuses_database_publication(self):
        compose = json.loads((validate.HERE / "compose.json").read_text())
        overlay = (validate.HERE / "compose.bootstrap.json").read_text()
        compose["services"]["postgres"]["ports"] = ["5432:5432"]
        self.write("compose.json", json.dumps(compose).encode())
        self.write("compose.bootstrap.json", overlay.encode())
        with patch.object(validate, "HERE", self.root), self.assertRaises(validate.Invalid):
            validate.validate_template()


if __name__ == "__main__":
    unittest.main()
