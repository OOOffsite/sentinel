"""One-shot, read-only UNH recovery evidence. Import and config checks perform no IO."""
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import PurePosixPath
import re
import stat
import time

CONFIG_SCHEMA = "sentinel.recovery-evidence-config/1"
SCHEMA = "sentinel.recovery-evidence/1"
UPSTREAM = {
    "receipt_schema_sha256": "8fa54ccaeec48d658d9f652dafc11e1a98fc4fc591d71a08b791865b6011da3e",
    "continuity_spec_sha256": "f096910a76c5e523c24daabc21dd1d2a3cfc1e2502fdaab2d583b6afe7bbe54c",
    "manager_source_sha256": "b0d9f4f0d0a122b1b5cae335d7f52d0e2d1c56098c68d412984b68017af682a6",
    "declaration_schema_sha256": "77630bf1b8f283e6dd425493aec58f6e90d0d7606835e8f1f71544c088cb1807",
}
MAX_STATE_BYTES = 1024 * 1024
MAX_TAIL_BYTES = 2 * 1024 * 1024
MAX_LINE_BYTES = 32 * 1024
MAX_RECORDS = 2048
MAX_SAFE_INT = 9007199254740991
ID = re.compile(r"[A-Za-z0-9_.-]{1,120}")
HASH = re.compile(r"[a-f0-9]{64}")
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
REASONS = {"automatic-resume", "reviewed-recovery", "recovery-disabled", "no-prior-ownership",
           "explicit-stop", "legacy-incomplete-identity", "declaration-changed", "process-exists",
           "circuit-open", "declaration-invalid", "launch-started", "launch-exited", "launch-ownership-unverified"}
CLAIMS = {"process_liveness": "unknown", "listener_liveness": "unknown", "health": "unknown",
          "progress": "unknown", "task_outcome": "unknown", "verification": "unknown",
          "controls": "unavailable"}


class RecoveryEvidenceError(ValueError):
    """Messages are fixed reason codes; never source values or file paths."""


def _expect(condition, reason="invalid_source_contract"):
    if not condition:
        raise RecoveryEvidenceError(reason)


def _keys(value, required, optional=()):
    _expect(type(value) is dict and set(required) <= value.keys() <= set(required) | set(optional))


def _int(value, low=0, high=MAX_SAFE_INT):
    _expect(type(value) is int and low <= value <= high)


def _match(value, pattern):
    _expect(type(value) is str and pattern.fullmatch(value) is not None)


def _enum(value, choices):
    _expect(type(value) is str and value in choices)


def _timestamp(value):
    _match(value, ISO)
    try:
        date = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
        delta = date - datetime(1970, 1, 1, tzinfo=timezone.utc)
        result = (delta.days * 86400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1000
        _expect(0 <= result <= 18446744073709551615)
        return result
    except (ValueError, OverflowError):
        raise RecoveryEvidenceError("invalid_source_contract") from None


def _path(value):
    _expect(type(value) is str and 1 < len(value) <= 4096 and not any(ord(c) < 32 for c in value))
    value.encode("utf-8", errors="strict")
    path = PurePosixPath(value)
    _expect(path.anchor == "/" and str(path) == value and ".." not in path.parts and len(path.parts) <= 64)
    return path


def validate_config(value, project_id=None):
    """Validate explicit bindings without opening any files; return a defensive copy."""
    try:
        _keys(value, {"schema", "project_id", "state_path", "receipts_path", "services", "ttl_seconds"})
        _expect(value["schema"] == CONFIG_SCHEMA)
        _match(value["project_id"], ID)
        _expect(project_id is None or value["project_id"] == project_id)
        state, receipts = _path(value["state_path"]), _path(value["receipts_path"])
        _expect(state.name == "state.json" and receipts.name == "recovery-receipts.jsonl" and state.parent == receipts.parent)
        _int(value["ttl_seconds"], 10, 600)
        _expect(type(value["services"]) is list and 1 <= len(value["services"]) <= 64)
        seen = set()
        for service in value["services"]:
            _keys(service, {"service_id", "declaration_sha256"})
            _match(service["service_id"], ID)
            _match(service["declaration_sha256"], HASH)
            _expect(service["service_id"] not in seen)
            seen.add(service["service_id"])
    except (ValueError, TypeError, OverflowError):
        raise RecoveryEvidenceError("invalid_recovery_config") from None
    return {**value, "services": [dict(s) for s in value["services"]]}


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _expect(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _bounded(value, depth=0, budget=None):
    # Bound ignored private state too: it is parsed, never projected as evidence.
    budget = [100000] if budget is None else budget
    budget[0] -= 1
    _expect(depth <= 16 and budget[0] >= 0, "source_structure_limit")
    if type(value) is dict:
        for key, item in value.items():
            _expect(len(key) <= 256, "source_structure_limit")
            key.encode("utf-8", errors="strict")
            _bounded(item, depth + 1, budget)
    elif type(value) is list:
        for item in value:
            _bounded(item, depth + 1, budget)
    elif type(value) is str:
        _expect(len(value) <= 8192 and "\0" not in value, "source_structure_limit")
        value.encode("utf-8", errors="strict")
    elif type(value) in (int, float):
        _expect(math.isfinite(value) and abs(value) <= MAX_SAFE_INT, "source_structure_limit")
    else:
        _expect(value is None or type(value) is bool)


def _json(raw):
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=lambda _: _expect(False))
        _bounded(value)
        return value
    except RecoveryEvidenceError:
        raise
    except (ValueError, RecursionError, OverflowError):
        raise RecoveryEvidenceError("invalid_source_contract") from None


@contextmanager
def _parent(path, expected=None):
    with ExitStack() as stack:
        parent = None
        identities = []
        for index, component in enumerate(("/", *path.parts[1:-1])):
            parent = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            stack.callback(os.close, parent)
            info = os.fstat(parent)
            identity = (info.st_dev, info.st_ino)
            _expect(stat.S_ISDIR(info.st_mode), "source_directory_changed")
            _expect(expected is None or identity == expected[index], "source_directory_changed")
            identities.append(identity)
        yield parent, tuple(identities)


def _signature(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _read(path_value, maximum, tail=False):
    _expect(all(getattr(os, name, 0) for name in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK"))
            and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd, "secure_traversal_unsupported")
    path = _path(path_value)
    try:
        with _parent(path) as (parent, identities), ExitStack() as stack:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            stack.callback(os.close, fd)
            before = os.fstat(fd)
            _expect(stat.S_ISREG(before.st_mode) and (tail or before.st_size <= maximum), "source_size_or_type")
            offset = max(0, before.st_size - maximum) if tail else 0
            os.lseek(fd, offset, os.SEEK_SET)
            with os.fdopen(fd, "rb", closefd=False) as stream:
                raw = stream.read(maximum + 1)
            after = os.fstat(fd)
            _expect(len(raw) <= maximum and _signature(before) == _signature(after), "source_changed_during_read")
            # Keep the original ancestors open; detect both ancestor and leaf swaps.
            with _parent(path, identities) as (current_parent, _):
                current = os.stat(path.name, dir_fd=current_parent, follow_symlinks=False)
                _expect(stat.S_ISREG(current.st_mode) and _signature(before) == _signature(current), "source_changed_during_read")
            return raw, offset > 0, _signature(before)
    except OSError:
        raise RecoveryEvidenceError("source_unavailable") from None


def load_config(path, project_id=None):
    """Read at most 64 KiB of strict JSON through no-follow directory descriptors."""
    try:
        raw, _, _ = _read(os.path.abspath(os.fspath(path)), 64 * 1024)
        return validate_config(_json(raw), project_id)
    except (ValueError, TypeError):
        raise RecoveryEvidenceError("invalid_recovery_config") from None


def _owner(value, project_id, service_id):
    _keys(value, {"serviceId", "projectId", "pid", "pgid", "startedAt", "cwd", "stdout", "stderr",
                  "runId", "requestId", "createdAt", "definitionFingerprint"}, {"bootId", "stoppedAt"})
    _expect(value["projectId"] == project_id and value["serviceId"] == service_id, "source_binding_changed")
    for key in ("pid", "pgid"):
        _int(value[key], 2)
    _expect(value["startedAt"] is None or (type(value["startedAt"]) is str and len(value["startedAt"]) <= 128))
    for key in ("cwd", "stdout", "stderr"):
        _path(value[key])
    _match(value["runId"], UUID)
    _match(value["requestId"], ID)
    _match(value["definitionFingerprint"], HASH)
    _timestamp(value["createdAt"])
    if "bootId" in value:
        _match(value["bootId"], HASH)
    if "stoppedAt" in value:
        _timestamp(value["stoppedAt"])


def _state(raw, config):
    state = _json(raw)
    _keys(state, {"version", "managerIncarnation", "receiptSequence", "owned", "subscriptions", "requests", "recovery", "audit"})
    _expect(type(state["version"]) is int and state["version"] == 2, "unsupported_state_version")
    _match(state["managerIncarnation"], UUID)
    _int(state["receiptSequence"])
    for key in ("owned", "subscriptions", "requests", "recovery"):
        _expect(type(state[key]) is dict and len(state[key]) <= 4096)
    _expect(type(state["audit"]) is list and len(state["audit"]) <= 1000)
    for binding in config["services"]:
        service_id = binding["service_id"]
        if service_id in state["owned"]:
            _owner(state["owned"][service_id], config["project_id"], service_id)
    return state


def _receipt(value):
    _keys(value, {"schema", "receiptId", "source", "observedAt", "observationPrecision", "stateSequence", "requestId",
                  "serviceId", "projectId", "declarationDigest", "phase", "outcome", "reasonCode", "attempt", "policy",
                  "dependencies", "ports", "evidenceAxes"}, {"delayMs", "ownerIdentity"})
    _expect(value["schema"] == "unh.service-recovery-receipt/1" and value["observationPrecision"] == "milliseconds")
    _match(value["receiptId"], UUID)
    source = value["source"]
    _keys(source, {"manager", "incarnation", "sequence"})
    _expect(source["manager"] == "unh.service-control")
    _match(source["incarnation"], UUID)
    _int(source["sequence"], 1)
    _int(value["stateSequence"], 1)
    _expect(source["sequence"] == value["stateSequence"])
    _timestamp(value["observedAt"])
    for key in ("requestId", "serviceId", "projectId"):
        _match(value[key], ID)
    _match(value["declarationDigest"], HASH)
    _enum(value["phase"], {"assessment", "attempt", "outcome"})
    _enum(value["outcome"], {"eligible", "ineligible", "attempting", "process-started", "failed"})
    _enum(value["reasonCode"], REASONS)
    _int(value["attempt"], 0, 10)
    if "delayMs" in value:
        _int(value["delayMs"], 0, 300000)
    phase, outcome, reason = value["phase"], value["outcome"], value["reasonCode"]
    allowed = (phase == "assessment" and ((outcome == "eligible" and reason == "automatic-resume") or
                (outcome == "ineligible" and reason in REASONS - {"automatic-resume", "reviewed-recovery", "launch-started", "launch-exited", "launch-ownership-unverified"}))) or (
        phase == "attempt" and outcome == "attempting" and reason == "reviewed-recovery") or (
        phase == "outcome" and ((outcome == "process-started" and reason == "launch-started") or
                (outcome == "failed" and reason in {"launch-exited", "launch-ownership-unverified"})))
    _expect(allowed and (phase == "assessment" or value["attempt"] >= 1))
    policy = value["policy"]
    _keys(policy, {"enabled", "automatic", "maxAttempts", "windowMs", "backoffMs"})
    _expect(type(policy["enabled"]) is bool and type(policy["automatic"]) is bool)
    for key, low, high in (("maxAttempts", 1, 10), ("windowMs", 1000, 86400000), ("backoffMs", 0, 300000)):
        _int(policy[key], low, high)
    owner = value.get("ownerIdentity")
    if owner is not None:
        _keys(owner, {"pid", "bootId", "startToken", "cwdDigest"})
        _int(owner["pid"], 2)
        _match(owner["bootId"], HASH)
        _match(owner["cwdDigest"], HASH)
        _expect(type(owner["startToken"]) is str and len(owner["startToken"]) <= 128)
    for key, id_key, statuses in (("dependencies", "serviceId", {"owned", "unverified"}),
                                   ("ports", "port", {"pending", "occupied", "free", "unavailable", "unverified"})):
        _expect(type(value[key]) is list and len(value[key]) <= 64)
        seen = set()
        for item in value[key]:
            _keys(item, {id_key, "status"})
            if id_key == "serviceId":
                _match(item[id_key], ID)
            else:
                _int(item[id_key], 1, 65535)
            _expect(item[id_key] not in seen)
            seen.add(item[id_key])
            _enum(item["status"], statuses)
    axes = value["evidenceAxes"]
    _keys(axes, {"process", "listener", "health", "progress", "taskOutcome", "verification"})
    _enum(axes["process"], {"pending", "observed-separately", "verified-owned", "unverified"})
    _enum(axes["listener"], {"pending", "observed-separately", "observed", "unverified"})
    _expect(all(axes[key] == "unknown" for key in ("health", "progress", "taskOutcome", "verification")))
    _expect(axes["process"] != "verified-owned" or owner is not None)
    return value


def _lines(raw, prefix):
    incomplete = bool(raw) and not raw.endswith(b"\n")
    if prefix:
        # The first suffix line may be a fragment. Conservatively omit it even
        # when a byte-limit boundary happens to fall exactly on a line boundary.
        raw = raw.partition(b"\n")[2]
    lines = raw.split(b"\n")[:-1]
    _expect(all(0 < len(line) <= MAX_LINE_BYTES for line in lines), "receipt_line_limit")
    limited = len(lines) > MAX_RECORDS
    return lines[-MAX_RECORDS:], {"prefix_omitted": prefix, "incomplete_tail": incomplete,
                                "record_limit_applied": limited, "partial": prefix or incomplete or limited,
                                "cross_invocation_continuity": "not_tracked"}


def _reconciliation(receipt, state):
    if receipt["source"]["incarnation"] != state["managerIncarnation"]:
        return "manager_restarted"
    owner = state["owned"].get(receipt["serviceId"])
    if owner and "stoppedAt" in owner:
        return "explicitly_stopped"
    if state["receiptSequence"] > receipt["stateSequence"]:
        return "state_newer"
    identity = receipt.get("ownerIdentity")
    if identity is not None:
        # JS hashes JSON.stringify(cwd); ensure_ascii=False matches its UTF-8.
        cwd_hash = None if owner is None else hashlib.sha256(json.dumps(owner["cwd"], ensure_ascii=False).encode()).hexdigest()
        if not owner or owner["pgid"] != owner["pid"] or (identity["pid"], identity["bootId"], identity["startToken"], identity["cwdDigest"]) != (
                owner["pid"], owner.get("bootId"), owner["startedAt"], cwd_hash):
            return "ownership_changed"
    return "same_watermark"


def _project(receipt, state, now_ns, ttl):
    observed = _timestamp(receipt["observedAt"])
    age = now_ns - observed
    axes = receipt["evidenceAxes"]
    return {"receipt_id": receipt["receiptId"], "manager_incarnation": receipt["source"]["incarnation"],
            "sequence": receipt["source"]["sequence"], "observed_at_ns": str(observed), "observation_precision": "milliseconds",
            "age_ns": str(age) if age >= 0 else None,
            "freshness": "future" if age < 0 else "stale" if age > ttl * 1_000_000_000 else "fresh",
            "reconciliation": _reconciliation(receipt, state), "phase": receipt["phase"], "outcome": receipt["outcome"],
            "reason_code": receipt["reasonCode"], "attempt": receipt["attempt"], "delay_ms": receipt.get("delayMs"),
            "policy": dict(receipt["policy"]),
            "manager_reported_axes": {"process": axes["process"], "listener": axes["listener"], "health": "unknown",
                                      "progress": "unknown", "task_outcome": "unknown", "verification": "unknown"}}


def collect(config, *, now_ns=None):
    """Read only the bound files once (state twice for consistency); never persist."""
    config = validate_config(config)
    now_ns = time.time_ns() if now_ns is None else now_ns
    _expect(type(now_ns) is int and 0 <= now_ns <= 18446744073709551615, "invalid_observation_clock")
    result = {"schema": SCHEMA, "project_id": config["project_id"], "read_at_ns": str(now_ns),
              "status": "unavailable", "reason": None, "upstream_contracts": dict(UPSTREAM),
              "manager": None, "coverage": None, "claims": dict(CLAIMS),
              "services": [{**binding, "receipt": None} for binding in config["services"]]}
    try:
        state_raw, _, signature = _read(config["state_path"], MAX_STATE_BYTES)
        state = _state(state_raw, config)
        raw, prefix, _ = _read(config["receipts_path"], MAX_TAIL_BYTES, tail=True)
        lines, coverage = _lines(raw, prefix)
        state_after, _, after_signature = _read(config["state_path"], MAX_STATE_BYTES)
        _expect(signature == after_signature and state_raw == state_after, "state_changed_during_collection")
        bindings = {s["service_id"]: s["declaration_sha256"] for s in config["services"]}
        seen, sequences, latest = {}, {}, {}
        incarnation_order = []
        for line in lines:
            receipt = _receipt(_json(line))
            rid, source = receipt["receiptId"], receipt["source"]
            if rid in seen:
                _expect(seen[rid] == receipt, "conflicting_receipt_id")
                continue
            seen[rid] = receipt
            incarnation, sequence = source["incarnation"], source["sequence"]
            _expect(sequence > sequences.get(incarnation, 0), "receipt_sequence_regressed")
            if not incarnation_order or incarnation_order[-1] != incarnation:
                _expect(incarnation not in incarnation_order, "manager_incarnation_reentered")
                incarnation_order.append(incarnation)
            sequences[incarnation] = sequence
            _expect(receipt["stateSequence"] <= state["receiptSequence"], "receipt_ahead_of_state")
            sid = receipt["serviceId"]
            if receipt["projectId"] != config["project_id"] or sid not in bindings:
                continue
            latest[sid] = receipt
        _expect(state["managerIncarnation"] not in incarnation_order or incarnation_order[-1] == state["managerIncarnation"],
                "manager_state_mismatch")
        # Old declaration revisions remain valid history in an unrotated file.
        # Bind the latest scoped receipt, never fall back to an older match.
        for sid, receipt in latest.items():
            _expect(receipt["declarationDigest"] == bindings[sid], "declaration_binding_changed")
        result.update(status="observed", manager={"incarnation": state["managerIncarnation"], "state_sequence": state["receiptSequence"]},
                      coverage=coverage)
        for service in result["services"]:
            receipt = latest.get(service["service_id"])
            if receipt is not None:
                service["receipt"] = _project(receipt, state, now_ns, config["ttl_seconds"])
    except RecoveryEvidenceError as error:
        result.update(status="unavailable", reason=str(error), manager=None, coverage=None)
        for service in result["services"]:
            service["receipt"] = None
    return result
