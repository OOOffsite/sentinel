#!/usr/bin/env python3
"""Offline, read-only admission checks. Never starts Docker or prints secrets."""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


def source_root(directory: Path) -> Path:
    """Exclude the checkout when present, or only a standalone stack directory."""
    directory = directory.resolve()
    return next((parent for parent in (directory, *directory.parents)
                 if (parent / ".git").exists()), directory)


REPOSITORY = source_root(HERE)
KEYS = frozenset({
    "KEYCLOAK_BASE_IMAGE", "KEYCLOAK_IMAGE", "POSTGRES_IMAGE",
    "KEYCLOAK_HOSTNAME", "KEYCLOAK_HTTP_PORT", "TRUSTED_PROXY_CIDRS",
    "POSTGRES_UID", "POSTGRES_ADMIN_PASSWORD_FILE", "KEYCLOAK_DB_PASSWORD_FILE",
    "POSTGRES_APP_INIT_PASSWORD_FILE", "BOOTSTRAP_ADMIN_USERNAME_FILE",
    "BOOTSTRAP_ADMIN_PASSWORD_FILE",
})
DIGEST = r"sha256:[0-9a-f]{64}"
IMAGE = rf"[a-z0-9][a-z0-9._:/-]*@{DIGEST}"


class Invalid(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Invalid(message)


def read_env(path: Path) -> dict[str, str]:
    """Small literal dotenv subset, intentionally no interpolation or shell."""
    result: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        require(bool(sep) and key in KEYS, f"Unsupported configuration key on line {number}")
        require(key not in result, f"Duplicate configuration key on line {number}")
        require(not any(c in value for c in "\"'$`\\#\0") and not any(c.isspace() for c in value),
                f"Use a plain literal value on line {number}")
        result[key] = value
    return result


def validate_values(env: dict[str, str]) -> None:
    def value(key: str) -> str:
        require(bool(env.get(key)), f"{key} is required")
        return env[key]

    base = value("KEYCLOAK_BASE_IMAGE")
    require(bool(re.fullmatch(rf"quay\.io/keycloak/keycloak:26\.8\.2@{DIGEST}", base)),
            "KEYCLOAK_BASE_IMAGE must pin official Keycloak 26.8.2 and its reviewed digest")
    optimized = value("KEYCLOAK_IMAGE")
    require(bool(re.fullmatch(rf"(?:{IMAGE}|{DIGEST})", optimized)),
            "KEYCLOAK_IMAGE must be an optimized image digest or immutable local image ID")
    require(optimized != base and "quay.io/keycloak/keycloak" not in optimized,
            "KEYCLOAK_IMAGE must identify the built optimized image, not the upstream base")
    require(bool(re.fullmatch(rf"(?:docker\.io/library/)?postgres:17\.\d+-bookworm@{DIGEST}",
                              value("POSTGRES_IMAGE"))),
            "POSTGRES_IMAGE must pin an official PostgreSQL 17 patch/bookworm tag and digest")
    for key in ("KEYCLOAK_BASE_IMAGE", "KEYCLOAK_IMAGE", "POSTGRES_IMAGE"):
        digest = env[key].rsplit("sha256:", 1)[1]
        require(len(set(digest)) > 1, f"{key} contains an obvious placeholder digest")
    try:
        parsed = urlsplit(value("KEYCLOAK_HOSTNAME"))
        valid_port = parsed.port in (None, 443)
    except ValueError:
        raise Invalid("KEYCLOAK_HOSTNAME is not a valid HTTPS origin") from None
    host = parsed.hostname or ""
    require(parsed.scheme == "https" and valid_port and bool(host) and "." in host
            and parsed.path == "" and not parsed.query and not parsed.fragment
            and parsed.username is None and parsed.password is None
            and bool(re.fullmatch(r"[a-z0-9.-]+", host))
            and not host.endswith((".example.net", ".example.com", ".example.org", ".invalid", ".localhost"))
            and host not in {"example.net", "example.com", "example.org"},
            "KEYCLOAK_HOSTNAME must be the approved real HTTPS DNS origin, with no path")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise Invalid("KEYCLOAK_HOSTNAME must use the approved DNS hostname")
    require(value("KEYCLOAK_HTTP_PORT").isdigit()
            and 1024 <= int(env["KEYCLOAK_HTTP_PORT"]) <= 65535,
            "KEYCLOAK_HTTP_PORT must be an explicitly reviewed unprivileged port")
    peers = value("TRUSTED_PROXY_CIDRS").split(",")
    require(1 <= len(peers) <= 4, "Use at most four verified proxy peers")
    try:
        networks = [ipaddress.ip_network(peer, strict=True) for peer in peers]
    except ValueError:
        raise Invalid("TRUSTED_PROXY_CIDRS must contain literal CIDRs") from None
    require(all(net.prefixlen == net.max_prefixlen and not net.network_address.is_unspecified
                and not net.network_address.is_multicast for net in networks),
            "Trust only verified exact proxy peer /32 or /128 CIDRs, never a broad subnet")
    require(value("POSTGRES_UID").isdigit() and 1 <= int(env["POSTGRES_UID"]) <= 65535,
            "POSTGRES_UID must be the verified non-root UID from the pinned database image")


def secret_bytes(path_text: str, *, label: str, owner: int, minimum: int = 32) -> bytes:
    require(bool(path_text), f"{label} is required")
    path = Path(path_text)
    require(path.is_absolute() and path.resolve() == path,
            f"{label} must be an absolute path without symlinks")
    require(not path.is_relative_to(REPOSITORY), f"{label} must be outside the repository")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as handle:
            meta = os.fstat(handle.fileno())
            require(stat.S_ISREG(meta.st_mode), f"{label} must be a regular file")
            require(stat.S_IMODE(meta.st_mode) in {0o400, 0o600},
                    f"{label} must have owner-only mode 0400 or 0600")
            require(meta.st_uid == owner, f"{label} must be owned by its container UID")
            require(meta.st_size <= 1024, f"{label} exceeds the secret size limit")
            payload = handle.read(1025)
    except OSError:
        raise Invalid(f"{label} cannot be read safely; run preflight with authorized file access") from None
    if payload.endswith(b"\n"):
        payload = payload[:-1]
    require(minimum <= len(payload) <= 512 and not any(c in payload for c in (b"\n", b"\r", b"\0")),
            f"{label} must contain one line of {minimum}–512 bytes")
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid(f"{label} must be UTF-8 text") from None
    return payload


def validate_secrets(env: dict[str, str], bootstrap: bool) -> None:
    pg_uid = int(env["POSTGRES_UID"])
    admin = secret_bytes(env.get("POSTGRES_ADMIN_PASSWORD_FILE", ""),
                         label="POSTGRES_ADMIN_PASSWORD_FILE", owner=pg_uid)
    app = secret_bytes(env.get("KEYCLOAK_DB_PASSWORD_FILE", ""),
                       label="KEYCLOAK_DB_PASSWORD_FILE", owner=1000)
    require(admin != app, "Use distinct database administrator and application credentials")
    if bootstrap:
        init = secret_bytes(env.get("POSTGRES_APP_INIT_PASSWORD_FILE", ""),
                            label="POSTGRES_APP_INIT_PASSWORD_FILE", owner=pg_uid)
        require(init == app, "Bootstrap app-password copy must match the Keycloak database password")
        username = secret_bytes(env.get("BOOTSTRAP_ADMIN_USERNAME_FILE", ""),
                                label="BOOTSTRAP_ADMIN_USERNAME_FILE", owner=1000, minimum=1)
        require(bool(re.fullmatch(rb"[A-Za-z0-9_.@-]{1,128}", username)),
                "Bootstrap administrator name contains unsupported characters")
        password = secret_bytes(env.get("BOOTSTRAP_ADMIN_PASSWORD_FILE", ""),
                                label="BOOTSTRAP_ADMIN_PASSWORD_FILE", owner=1000)
        require(password not in (admin, app), "Use a distinct temporary administrator password")


def validate_template() -> None:
    compose = json.loads((HERE / "compose.json").read_text())
    overlay = json.loads((HERE / "compose.bootstrap.json").read_text())
    services = compose["services"]
    require(set(services) == {"keycloak", "postgres"}, "Unexpected deployment service")
    require(compose["networks"]["database"].get("internal") is True, "Database network must be internal")
    require(not services["postgres"].get("ports") and services["postgres"]["networks"] == ["database"],
            "Database must have no published ports or frontend network")
    kc = services["keycloak"]
    require(len(kc["ports"]) == 1 and kc["ports"][0].startswith("127.0.0.1:${KEYCLOAK_HTTP_PORT:?")
            and kc["ports"][0].endswith(":8080"), "Only the loopback application port may be published")
    require(kc["command"] == ["start", "--optimized"] and kc["user"] == "1000:0",
            "Use optimized production mode and the official non-root Keycloak user")
    require(kc["environment"]["KC_HOSTNAME_STRICT"] == "true"
            and kc["environment"]["KC_PROXY_HEADERS"] == "xforwarded"
            and kc["environment"]["KC_PROXY_TRUSTED_ADDRESSES"].startswith("${TRUSTED_PROXY_CIDRS:?"),
            "Strict hostname and explicit proxy trust are mandatory")
    for service in services.values():
        require(service["pull_policy"] == "never" and service["restart"] == "no",
                "Staging must never pull images or restart automatically")
        require(service.get("mem_limit") and service.get("healthcheck"), "Memory cap and healthcheck required")
        require(not service.get("privileged") and not service.get("network_mode"), "No privileged/host-network services")
    require("bootstrap_admin_password" not in compose["secrets"]
            and overlay["services"]["keycloak"]["environment"] == {"IDENTITY_BOOTSTRAP": "1"},
            "Temporary administrator credentials must remain bootstrap-only")
    require(services["postgres"]["volumes"] == ["postgres_data:/var/lib/postgresql/data"],
            "Use a dedicated durable PostgreSQL volume")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-template", action="store_true", help="Only inspect checked-in structure")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--bootstrap", action="store_true")
    args = parser.parse_args()
    try:
        validate_template()
        if args.check_template:
            require(args.env_file is None and not args.bootstrap, "Template-only check cannot qualify runtime config")
            print("PASS: scaffold structure only; no runtime, image, ingress, or capacity qualification")
            return 0
        require(args.env_file is not None, "Supply --env-file or --check-template")
        require(not args.env_file.resolve().is_relative_to(REPOSITORY), "Runtime configuration must be outside the checkout")
        env = read_env(args.env_file)
        validate_values(env)
        validate_secrets(env, args.bootstrap)
        print("PASS: offline configuration and secret-file checks; activation and live qualification remain manual")
        return 0
    except (Invalid, OSError, ValueError, KeyError) as error:
        # JSON/env parse errors may include values; only our own messages are safe.
        message = str(error) if isinstance(error, Invalid) else "Cannot read or validate scaffold/configuration"
        print(f"FAIL: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
