"""Closed, reloadable namespace policy. No network, identity inference or secrets.

Browser identities bind exact issuer/provider/subject tuples. Teams are server-owned;
IdP email/group claims never create membership. Credentials contain hashes only.
Every request and stream checkpoint reloads this file; invalid updates fail shut.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import threading
import time
from urllib.parse import urlsplit

VERSION = "sentinel.access-policy/2"
LEGACY_VERSION = "sentinel.access-policy/1"
MAX_POLICY = 512 * 1024
SLUG = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
TOKEN = re.compile(r"^[A-Za-z0-9._:-]{1,256}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def text(value, maximum=256):
    if not isinstance(value, str) or not 1 <= len(value) <= maximum or any(ord(c) < 32 for c in value):
        raise ValueError("invalid text")
    return value


def strings(value, allowed=None, maximum=128):
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError("invalid list")
    if any(not isinstance(x, str) for x in value) or len(set(value)) != len(value):
        raise ValueError("invalid list")
    if allowed is not None and not set(value) <= set(allowed):
        raise ValueError("unknown grant")
    return set(value)


def _grants(value, namespaces):
    granted = strings(value["namespaces"], namespaces)
    strings(value["daemon_namespaces"], granted)


def validate_legacy(value):
    """Validate the unchanged /1 contract, solely for explicit offline migration."""
    try:
        if not isinstance(value, dict) or set(value) != {"schema_version", "revision", "namespaces", "users", "teams", "credentials"}:
            raise ValueError()
        if value["schema_version"] != LEGACY_VERSION or type(value["revision"]) is not int or not 1 <= value["revision"] <= 9007199254740991:
            raise ValueError()
        namespaces = strings(value["namespaces"])
        if not namespaces or any(not SLUG.fullmatch(x) for x in namespaces):
            raise ValueError()
        teams = value["teams"]
        if not isinstance(teams, dict) or len(teams) > 128:
            raise ValueError()
        for name, team in teams.items():
            if not SLUG.fullmatch(name) or not isinstance(team, dict) or set(team) != {"namespaces", "daemon_namespaces"}:
                raise ValueError()
            _grants(team, namespaces)
        if not isinstance(value["users"], list) or len(value["users"]) > 1024:
            raise ValueError()
        seen = set()
        for user in value["users"]:
            if not isinstance(user, dict) or set(user) != {"provider", "subject", "enabled", "session_version", "namespaces", "daemon_namespaces", "teams", "admin"}:
                raise ValueError()
            if not SLUG.fullmatch(user["provider"]):
                raise ValueError()
            text(user["subject"])
            identity = (user["provider"], user["subject"])
            if identity in seen:
                raise ValueError()
            seen.add(identity)
            if type(user["enabled"]) is not bool or type(user["admin"]) is not bool or type(user["session_version"]) is not int or user["session_version"] < 1:
                raise ValueError()
            _grants(user, namespaces)
            strings(user["teams"], teams)
        # At least one explicitly admitted recovery administrator is retained.
        if not any(u["enabled"] and u["admin"] for u in value["users"]):
            raise ValueError()
        credentials = value["credentials"]
        if not isinstance(credentials, list) or len(credentials) > 1024:
            raise ValueError()
        seen_ids, seen_hashes = set(), set()
        for credential in credentials:
            if not isinstance(credential, dict) or set(credential) != {"id", "kind", "sha256", "expires_at", "revoked", "namespaces", "daemon_namespaces", "source_instance", "signals"}:
                raise ValueError()
            if not SLUG.fullmatch(credential["id"]) or credential["id"] in seen_ids or not SHA256.fullmatch(credential["sha256"]) or credential["sha256"] in seen_hashes:
                raise ValueError()
            seen_ids.add(credential["id"]); seen_hashes.add(credential["sha256"])
            if credential["kind"] not in {"producer", "reader"} or type(credential["revoked"]) is not bool or type(credential["expires_at"]) is not int or not 1 <= credential["expires_at"] <= 4102444800:
                raise ValueError()
            _grants(credential, namespaces)
            if not credential["namespaces"]:
                raise ValueError()
            if credential["kind"] == "producer":
                if len(credential["namespaces"]) != 1 or credential["daemon_namespaces"] or not isinstance(credential["source_instance"], str) or not TOKEN.fullmatch(credential["source_instance"]):
                    raise ValueError()
                if not strings(credential["signals"], {"logs", "metrics"}):
                    raise ValueError()
            elif credential["source_instance"] is not None or credential["signals"]:
                raise ValueError()
        return json.loads(canonical(value))
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise ValueError("invalid access policy") from None


def exact_issuer(value):
    """Validate without normalizing: spelling is part of the trust binding."""
    text(value, 2048)
    parsed = urlsplit(value)
    if (not value.startswith("https://") or parsed.scheme != "https" or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or any(c.isspace() for c in value) or any(c in value for c in "\\?#")
            or value.endswith("/") or any(part in {".", ".."} for part in parsed.path.split("/"))):
        raise ValueError("invalid issuer binding")
    # Accessing port rejects malformed or out-of-range authorities.
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("invalid issuer binding")
    return value


def issuer_bindings(providers, *, configured=False):
    """Copy alias→issuer evidence; membership-only sets are never evidence."""
    try:
        if not isinstance(providers, dict) or not 1 <= len(providers) <= 128:
            raise ValueError()
        bindings = {}
        for alias, provider in providers.items():
            if not isinstance(alias, str) or not SLUG.fullmatch(alias):
                raise ValueError()
            issuer = provider.get("issuer") if configured and isinstance(provider, dict) else provider
            bindings[alias] = exact_issuer(issuer)
        return bindings
    except (TypeError, ValueError, AttributeError):
        raise ValueError("invalid provider issuer bindings") from None


def validate(value, providers=None):
    if isinstance(value, dict) and value.get("schema_version") == LEGACY_VERSION:
        raise ValueError("legacy access policy requires explicit offline issuer migration")
    try:
        if (not isinstance(value, dict) or value.get("schema_version") != VERSION
                or set(value) != {"schema_version", "revision", "namespaces", "users", "teams", "credentials", "provider_issuers"}):
            raise ValueError()
        bindings = issuer_bindings(value["provider_issuers"])
        if providers is not None and bindings != issuer_bindings(providers, configured=True):
            raise ValueError()
        legacy = dict(value, schema_version=LEGACY_VERSION)
        del legacy["provider_issuers"]
        checked = validate_legacy(legacy)
        if any(user["provider"] not in bindings for user in checked["users"]):
            raise ValueError()
        return dict(checked, schema_version=VERSION, provider_issuers=bindings)
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise ValueError("invalid access policy or issuer bindings") from None


class Policy:
    def __init__(self, value, providers=None):
        self.value = validate(value, providers)
        self.revision = self.value["revision"]

    def human(self, provider, subject, session_version=None, *, issuer=None):
        if not isinstance(provider, str) or issuer is None or self.value["provider_issuers"].get(provider) != issuer:
            return None
        for user in self.value["users"]:
            if (user["provider"], user["subject"]) == (provider, subject) and user["enabled"]:
                if session_version is not None and user["session_version"] != session_version:
                    return None
                identity = canonical([provider, issuer, subject]).encode()
                result = dict(user, kind="human", issuer=issuer, key="human:" + hashlib.sha256(identity).hexdigest())
                names = set(user["namespaces"]); daemon = set(user["daemon_namespaces"])
                for team in user["teams"]:
                    names.update(self.value["teams"][team]["namespaces"])
                    daemon.update(self.value["teams"][team]["daemon_namespaces"])
                result["namespaces"] = sorted(names); result["daemon_namespaces"] = sorted(daemon)
                return result
        return None

    def bearer(self, secret, now=None):
        if not isinstance(secret, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", secret):
            return None
        fingerprint = hashlib.sha256(secret.encode()).hexdigest()
        matched = None
        for credential in self.value["credentials"]:
            if hmac.compare_digest(credential["sha256"], fingerprint):
                matched = credential
        if matched is None or matched["revoked"] or matched["expires_at"] <= (time.time() if now is None else now):
            return None
        return dict(matched, key="credential:" + matched["id"], admin=False)

    def permits(self, principal, namespace, action, daemon=False):
        if not principal or namespace not in principal["namespaces"]:
            return False
        if action == "ingest":
            return principal["kind"] == "producer"
        return principal["kind"] in {"human", "reader"} and (not daemon or namespace in principal["daemon_namespaces"])


def private_read(path, maximum=MAX_POLICY):
    """Reject symlinks and group/world access; bound reads before JSON parsing."""
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("private file must have an absolute nonsymlink path")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os,"O_NONBLOCK",0))
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077 or st.st_uid != os.getuid() or st.st_size > maximum:
            raise ValueError("private file ownership or permissions invalid")
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("private file too large")
    return data


class PolicyFile:
    def __init__(self, path, providers=None):
        self.path = Path(path)
        self._bindings = None if providers is None else issuer_bindings(providers, configured=True)
        self.lock = threading.RLock()
        self.revision = 0
        self.fingerprint = None
        self.load()

    def load(self):
        with self.lock:
            data = private_read(self.path)
            value = json.loads(data, object_pairs_hook=strict_object)
            policy = Policy(value, self._bindings)
            fingerprint = hashlib.sha256(canonical(policy.value).encode()).hexdigest()
            if policy.revision < self.revision or (policy.revision == self.revision and fingerprint != self.fingerprint):
                raise ValueError("policy revision must advance")
            if self._bindings is None:
                self._bindings = dict(policy.value["provider_issuers"])
            self.revision = policy.revision; self.fingerprint = fingerprint
            return policy

    def replace(self, value, expected_revision):
        """Atomic operator update; stale edits and deletion of last admin fail."""
        with self.lock:
            current = self.load()
            if current.revision != expected_revision:
                raise ValueError("policy revision conflict")
            policy = Policy(value, self._bindings)
            if policy.revision != current.revision + 1:
                raise ValueError("policy revision must increment by one")
            body = (canonical(policy.value) + "\n").encode()
            if len(body) > MAX_POLICY:
                raise ValueError("policy too large")
            fd, temp = tempfile.mkstemp(prefix=".policy-", dir=self.path.parent)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(body); stream.flush(); os.fsync(stream.fileno())
                os.replace(temp, self.path)
                dfd = os.open(self.path.parent, os.O_RDONLY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
            finally:
                if os.path.exists(temp): os.unlink(temp)
            return self.load()
