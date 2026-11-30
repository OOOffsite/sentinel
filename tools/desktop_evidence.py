"""Opt-in read-only desktop metadata. No controller imports or legacy metrics."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time

MAX_BYTES = 128 * 1024
UUID = re.compile(r"^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$")
TOKEN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
HASH = re.compile(r"^[a-f0-9]{64}$")
TURN_STATES = {"inProgress", "completed", "failed", "interrupted"}
CLAIMS = {"task_execution": "unverified", "worker_process_liveness": "unknown",
          "automatic_wake": "unverified", "independent_task_acceptance": "unverified"}


class EvidenceError(ValueError):
    """Fixed safe reason only; never include source values or paths."""


def _expect(condition, reason="invalid_source_contract"):
    if not condition:
        raise EvidenceError(reason)


def _object(pairs):
    result = {}
    for key, value in pairs:
        _expect(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _keys(obj, required, optional=()):
    _expect(isinstance(obj, dict) and set(required) <= set(obj) <= set(required) | set(optional))


def _ns(value):
    _expect(isinstance(value, str) and re.fullmatch(r"[0-9]{1,20}", value) is not None)
    _expect(int(value) <= 18446744073709551615)
    return int(value)


def _number(value):
    _expect(value is None or (type(value) in {int, float} and math.isfinite(value) and value >= 0))
    return value


@dataclass(frozen=True)
class Binding:
    project_id: str
    host_id: str
    epoch_id: str
    policy_sha256: str
    thread_ids: tuple
    ttl_seconds: int = 90

    def __post_init__(self):
        _expect(isinstance(self.project_id, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,62}", self.project_id), "invalid_binding")
        _expect(all(isinstance(x, str) and TOKEN.fullmatch(x) for x in (self.host_id, self.epoch_id)), "invalid_binding")
        _expect(isinstance(self.policy_sha256, str) and HASH.fullmatch(self.policy_sha256), "invalid_binding")
        _expect(isinstance(self.thread_ids, tuple) and 1 <= len(self.thread_ids) <= 2 and len(set(self.thread_ids)) == len(self.thread_ids), "invalid_binding")
        _expect(all(isinstance(x, str) and UUID.fullmatch(x) for x in self.thread_ids), "invalid_binding")
        _expect(type(self.ttl_seconds) is int and 10 <= self.ttl_seconds <= 600, "invalid_binding")


def _project(data, binding, now_ns):
    _keys(data, {"schema", "project_id", "host_id", "epoch_id", "policy_sha256", "observations", "observations_sha256"})
    _expect(data["schema"] == "sentinel.desktop-evidence-source/1")
    _expect(all(data[k] == getattr(binding, k) for k in ("project_id", "host_id", "epoch_id", "policy_sha256")), "source_binding_changed")
    observations = data["observations"]
    _expect(isinstance(observations, list) and len(observations) <= 2)
    canonical = json.dumps(observations, sort_keys=True, separators=(",", ":"), allow_nan=False)
    _expect(data["observations_sha256"] == hashlib.sha256(canonical.encode()).hexdigest(), "source_integrity_failure")
    threads = []
    seen = set()
    for observation in observations:
        _keys(observation, {"schema", "source", "host_id", "collector_observed_ns", "timestamp_precision", "snapshot"},
              {"observed_at", "observation_semantics"})
        _expect(observation["schema"] == "lily.codex-host-observation/1" and observation["source"] == "codex.wait_threads")
        _expect(observation["host_id"] == binding.host_id, "source_binding_changed")
        for optional, maximum in (("observed_at", 64), ("observation_semantics", 300)):
            _expect(optional not in observation or (isinstance(observation[optional], str) and len(observation[optional]) <= maximum))
        captured = observation["collector_observed_ns"]
        precision = observation["timestamp_precision"]
        _expect(precision in {"unknown", "one_second", "nanosecond"})
        _expect((captured is None) == (precision == "unknown"))
        age = None if captured is None else now_ns - _ns(captured)
        freshness = "unknown" if age is None else "future" if age < 0 else "stale" if age > binding.ttl_seconds * 1_000_000_000 else "fresh"
        snap = observation["snapshot"]
        _keys(snap, {"schemaVersion", "thread", "latestTurn"}, {"cursor"})
        _expect(type(snap["schemaVersion"]) is int and snap["schemaVersion"] == 1)
        _expect("cursor" not in snap or (isinstance(snap["cursor"], str) and len(snap["cursor"]) <= 2048))
        thread = snap["thread"]
        _keys(thread, {"id", "hostId"}, {"status"})
        _expect(thread["hostId"] == binding.host_id and thread["id"] in binding.thread_ids, "source_binding_changed")
        _expect(thread["id"] not in seen, "duplicate_thread")
        seen.add(thread["id"])
        turn = snap["latestTurn"]
        _keys(turn, {"id", "status"}, {"error", "startedAt", "completedAt", "durationMs"})
        _expect(isinstance(turn["id"], str) and UUID.fullmatch(turn["id"]) and turn["status"] in TURN_STATES)
        threads.append({"thread_id": thread["id"], "turn_id": turn["id"], "reported_turn_status": turn["status"],
                        "turn_started_at": _number(turn.get("startedAt")), "turn_completed_at": _number(turn.get("completedAt")),
                        "collector_observed_ns": captured, "timestamp_precision": precision,
                        "collector_age_ns": str(age) if age is not None and age >= 0 else None, "freshness": freshness})
    return threads


class DesktopEvidence:
    """Pin path directory identities and binding; each snapshot is a bounded read."""
    def __init__(self, snapshot_path, binding, receiver_project_id):
        _expect(isinstance(binding, Binding) and binding.project_id == receiver_project_id, "receiver_project_mismatch")
        path = Path(snapshot_path)
        _expect(path.anchor == "/" and len(path.parts) > 1 and ".." not in path.parts, "invalid_source_path")
        _expect(all(getattr(os, name, 0) for name in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK"))
                and os.open in os.supports_dir_fd, "secure_traversal_unsupported")
        self.path = path
        self.binding = binding
        self._directory_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_NONBLOCK
        self._leaf_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            with self._parent() as (_, identities):
                self._directories = identities
        except OSError:
            raise EvidenceError("source_unavailable") from None

    @contextmanager
    def _parent(self, expected=None):
        # Keep ancestors open until the consumer finishes, including on errors.
        # Never resolve/reopen an absolute leaf path after validating its parents.
        with ExitStack() as stack:
            parent_fd = None
            identities = []
            for index, component in enumerate(("/", *self.path.parts[1:-1])):
                parent_fd = os.open(component, self._directory_flags, dir_fd=parent_fd)
                stack.callback(os.close, parent_fd)
                info = os.fstat(parent_fd)
                _expect(stat.S_ISDIR(info.st_mode), "source_directory_changed")
                identity = (info.st_dev, info.st_ino)
                if expected is not None:
                    _expect(identity == expected[index], "source_directory_changed")
                identities.append(identity)
            yield parent_fd, tuple(identities)

    def _read(self):
        try:
            with self._parent(self._directories) as (parent_fd, _), ExitStack() as stack:
                leaf_fd = os.open(self.path.name, self._leaf_flags, dir_fd=parent_fd)
                stack.callback(os.close, leaf_fd)
                # Separate FD ownership also closes it if fdopen/fstat/read fails.
                with os.fdopen(leaf_fd, "rb", closefd=False) as stream:
                    before = os.fstat(leaf_fd)
                    _expect(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_BYTES, "source_size_or_type")
                    raw = stream.read(MAX_BYTES + 1)
                    after = os.fstat(leaf_fd)
                    _expect(len(raw) <= MAX_BYTES and
                            (before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                            (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "source_changed_during_read")
                # A parent renamed/replaced after traversal cannot redirect the
                # descriptor read. Refuse the result if the path no longer binds.
                with self._parent(self._directories):
                    pass
        except OSError:
            raise EvidenceError("source_unavailable") from None
        try:
            data = json.loads(raw, object_pairs_hook=_object,
                              parse_constant=lambda _: (_ for _ in ()).throw(EvidenceError("invalid_source_contract")))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise EvidenceError("invalid_source_contract") from None
        return data, hashlib.sha256(raw).hexdigest()

    def snapshot(self, now_ns=None):
        now_ns = time.time_ns() if now_ns is None else now_ns
        _expect(type(now_ns) is int and now_ns >= 0, "invalid_observation_clock")
        b = self.binding
        result = {"schema": "sentinel.desktop-evidence/1", "project_id": b.project_id, "host_id": b.host_id,
                  "epoch_id": b.epoch_id, "policy_sha256": b.policy_sha256, "adapter_read_ns": str(now_ns),
                  "state": "unavailable", "reason": None, "source_sha256": None, "threads": [],
                  "coverage": {"basis": "explicit_parent_successor_binding", "configured": len(b.thread_ids),
                               "observed": 0, "history_completeness": "unknown"},
                  "source": "codex.wait_threads", "ttl_seconds": b.ttl_seconds, "claims": dict(CLAIMS)}
        try:
            data, source_hash = self._read()
            threads = _project(data, b, now_ns)
        except (EvidenceError, KeyError, TypeError, OverflowError, RecursionError, ValueError) as exc:
            result["reason"] = str(exc) if isinstance(exc, EvidenceError) else "invalid_source_contract"
            return result
        result.update(threads=threads, source_sha256=source_hash)
        result["coverage"]["observed"] = len(threads)
        freshness = {t["freshness"] for t in threads}
        result["state"] = "waiting" if not threads else "observed" if freshness == {"fresh"} else "stale" if freshness == {"stale"} else "unknown"
        return result
