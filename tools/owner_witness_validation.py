"""Pure, bounded comparison of proposed witness content; never owner authority.

Uses the existing optional ``project``/``mcp`` JSON Schema dependency. No network,
artifact fetch, process inspection or owner acquisition occurs here. Opaque owner,
declaration and native artifact formats remain explicit unresolved checks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

try:
    from . import binding_state, config_epochs, sentinel
except ImportError:
    import binding_state, config_epochs, sentinel

ROOT = Path(__file__).resolve().parents[1]
UINT64 = 18446744073709551615
SAFE_INTEGER = 9007199254740991
MAX_REQUEST = 64 * 1024
MAX_CANDIDATE = 1024 * 1024
MAX_REFUSAL = 8 * 1024
MAX_ARTIFACT = 2 * 1024 * 1024
MAX_ARTIFACT_TOTAL = 16 * 1024 * 1024
MAX_ARTIFACTS = 320
RECEIPT_TTL_NS = 30_000_000_000
UPSTREAM_SHA256 = "c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7"
UNRESOLVED = (
    "declaration_manifest_source_map_interpretation_and_completeness",
    "native_topology_readback_interpretation",
    "original_current_owner_invocation_and_loaded_code_custody",
    "current_owner_grant_generation_revocation_and_acquisition",
    "exact_receiver_origin_selection_and_frame_acquisition",
    "exporter_configuration_preimage_and_checkpoint_selection",
    "native_record_specific_source_lineage",
)


class WitnessValidationError(ValueError):
    """Fixed classification without supplied bytes, paths or exception details."""

    def __init__(self, code: str):
        self.code = code
        super().__init__("Witness content refused: " + code)


@dataclass(frozen=True, slots=True)
class ContentValidation:
    """Immutable comparison result, including the exact untrusted response bytes."""

    kind: str
    request_sha256: str
    response_sha256: str
    response_bytes: bytes = field(repr=False)
    artifact_digests: tuple[tuple[str, str, int], ...] = field(repr=False)
    unresolved_checks: tuple[str, ...]

    @property
    def comparison_only(self) -> bool:
        return True

    @property
    def qualified(self) -> bool:
        return False

    @property
    def native_record_lineage(self) -> str:
        return "unavailable"


def _refuse(code: str) -> None:
    raise WitnessValidationError(code)


def _require(condition, code="semantic_mismatch"):
    if not condition:
        _refuse(code)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        try:
            key.encode("utf-8", errors="strict")
        except UnicodeError:
            _refuse("invalid_json")
        if key in result:
            _refuse("invalid_json")
        result[key] = value
    return result


def _no_number(_):
    _refuse("invalid_json")


def _integer(text):
    # Bound the token before Python's arbitrary-precision decimal conversion.
    _require(len(text) <= 17, "unsafe_integer")
    value = int(text)
    _require(-SAFE_INTEGER <= value <= SAFE_INTEGER, "unsafe_integer")
    return value


def _integers(value):
    if type(value) is int:
        _require(-SAFE_INTEGER <= value <= SAFE_INTEGER, "unsafe_integer")
    elif isinstance(value, dict):
        for key, child in value.items():
            if key.endswith("_ns") and child is not None:
                _stamp(child)
            _integers(child)
    elif isinstance(value, list):
        for child in value:
            _integers(child)
    elif isinstance(value, str):
        # Lone surrogates survive json.loads but are not UTF-8 scalar values.
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeError:
            _refuse("invalid_json")


def _load(raw, limit):
    _require(type(raw) is bytes and len(raw) <= limit, "byte_bound")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
                           parse_constant=_no_number, parse_float=_no_number, parse_int=_integer)
        _integers(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        _refuse("invalid_json")


def _stamp(value):
    _require(type(value) is str and re.fullmatch(r"0|[1-9][0-9]{0,19}", value)
             and int(value) <= UINT64, "invalid_timestamp")
    return int(value)


@lru_cache(maxsize=8)
def _validator(name, fragment=None):
    try:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
    except ImportError:
        _refuse("schema_dependency_unavailable")
    paths = list((ROOT / "contracts").glob("*.schema.json"))
    paths.append(ROOT / "docs/design/owner-witness-proposal.schema.json")
    schemas = {p.name: json.loads(p.read_text()) for p in paths}
    registry = Registry().with_resources((key, Resource.from_contents(value))
                                         for key, value in schemas.items())
    schema = schemas[name]
    if fragment:
        schema = {"$schema": schema["$schema"], "$defs": schema["$defs"],
                  "$ref": "#/$defs/" + fragment}
    return Draft202012Validator(schema, registry=registry)


def _shape(name, value, fragment=None):
    _require(_validator(name, fragment).is_valid(value), "schema_mismatch")


def _refs(value, result):
    if isinstance(value, dict):
        if set(value) == {"artifact_id", "digest", "bytes"}:
            identity = value["artifact_id"]
            _require(identity not in result or result[identity] == value, "artifact_alias_conflict")
            result[identity] = value
        else:
            for child in value.values():
                _refs(child, result)
    elif isinstance(value, list):
        for child in value:
            _refs(child, result)


def _artifacts(request, candidate, artifacts):
    _require(type(artifacts) is dict and len(artifacts) <= MAX_ARTIFACTS, "artifact_bound")
    refs = {}
    _refs(request, refs)
    _refs(candidate, refs)
    _require(len(refs) <= MAX_ARTIFACTS and set(artifacts) == set(refs), "artifact_set_mismatch")
    total = 0
    for identity, ref in refs.items():
        raw = artifacts[identity]
        _require(type(raw) is bytes and len(raw) <= MAX_ARTIFACT, "artifact_bound")
        total += len(raw)
        _require(total <= MAX_ARTIFACT_TOTAL, "artifact_bound")
        _require(ref["digest"]["domain"] == "sha256.raw-bytes" and
                 ref["bytes"] == len(raw) and ref["digest"]["sha256"] == _sha(raw),
                 "artifact_integrity")
    return refs


def _artifact_json(ref, artifacts):
    return _load(artifacts[ref["artifact_id"]], MAX_ARTIFACT)


def _selection(selection, expected_owner, acquisition, receiver=False):
    original, current = selection["original"], selection["current"]
    _require(current["owner_id"] == acquisition["owner_id"] == expected_owner["owner_id"]
             and current["manager_incarnation"] == acquisition["manager_incarnation"]
             == expected_owner["manager_incarnation"], "owner_claim_mismatch")
    _require(original["owner_id"] == current["owner_id"]
             and original["service_id"] == current["service_id"], "selection_mismatch")
    if receiver:
        _require(current["service_id"] == expected_owner["receiver_service_id"], "selection_mismatch")
    same = selection["runtime_lineage"]["kind"] == "same_run"
    _require((original == current) if same else (original != current), "runtime_lineage_mismatch")
    return not same


def _configuration(request, candidate, artifacts):
    entries = candidate["declaration"]["artifacts"]
    paths = [entry["relative_path"] for entry in entries]
    _require(len(paths) == len(set(paths)), "declaration_path_conflict")
    for path in paths:
        p = PurePosixPath(path)
        _require(str(p) == path and not p.is_absolute() and ".." not in p.parts
                 and "." not in p.parts, "declaration_path_conflict")
    _require(candidate["declaration"]["manifest"] == request["declaration_manifest"],
             "declaration_manifest_mismatch")
    generated_ref = next(entry["content"] for entry in entries if entry["role"] == "generated_config")
    generated = _artifact_json(generated_ref, artifacts)
    operational = _artifact_json(candidate["receiver"]["operational_config"], artifacts)
    for config in (generated, operational):
        _shape("module-config.schema.json", config)
        try:
            sentinel.validate_config(config)
        except (ValueError, TypeError, KeyError):
            _refuse("configuration_mismatch")
        _require(config["project_id"] == request["scope"]["project_id"]
                 and config["namespace"] == request["scope"]["namespace"], "scope_mismatch")
    _require(not generated["bindings"], "generated_bindings_not_empty")
    _require({k: v for k, v in generated.items() if k != "bindings"}
             == {k: v for k, v in operational.items() if k != "bindings"}, "configuration_mismatch")
    applied = candidate["receiver"]["configuration"]
    _require(sentinel.digest(operational) == applied["digest"]["sha256"]
             and operational["bindings"] == applied["applied_bindings"], "configuration_mismatch")
    _require(set(request["scope"]["logical_seats"]).issubset(
        {seat["seat"] for seat in generated["roster"]}), "scope_mismatch")
    return operational


def _migration(candidate, config, artifacts):
    current = candidate["receiver"]["configuration"]
    lineage = current["lineage"]
    if lineage["kind"] == "startup_baseline":
        return
    plan = _artifact_json(lineage["reviewed_plan"], artifacts)
    receipt = _artifact_json(lineage["operation_receipt"], artifacts)
    _shape("journal-config-migration.schema.json", receipt, "receipt")
    try:
        config_epochs._validate_plan(plan)
        expected_receipt = config_epochs._receipt(plan)
    except (ValueError, TypeError, KeyError):
        _refuse("migration_mismatch")
    _require(receipt == expected_receipt and plan["new_config"] == config
             and receipt["operation_id"] == lineage["operation_id"]
             and receipt["generation"] == current["generation"]
             and receipt["start_seq"] == current["effective_from_seq"]
             and receipt["new_digest"] == current["digest"]["sha256"]
             and receipt["old_digest"] == lineage["previous_digest"]["sha256"]
             and plan["rollback_of"] == lineage["inverse_of_operation_id"], "migration_mismatch")


def _receipt(request, candidate, artifacts, now):
    mapping, producer, native = (candidate[k] for k in ("identity_mapping", "producer", "native"))
    receipt = _artifact_json(mapping["receipt"], artifacts)
    _shape("exporter-identity-receipt-v1.1.schema.json", receipt)
    _require(receipt["state"] == "available" and receipt["reason"] == "inventory_sample"
             and receipt["source_version"] == native["source_version"] == "0.7.21",
             "mapping_unavailable")
    for key in ("schema_version", "receipt_id", "started_ns", "completed_ns", "valid_until_ns", "completeness"):
        _require(receipt[key] == mapping[key], "receipt_mismatch")
    started, completed, until = (_stamp(receipt[k]) for k in ("started_ns", "completed_ns", "valid_until_ns"))
    _require(started <= completed <= now < until and until == completed + RECEIPT_TTL_NS,
             "receipt_time_mismatch")
    inventory = receipt["inventory_source"]
    _require(inventory["contract"] == mapping["inventory_contract"] and
             inventory["reviewed_source_commit"] == mapping["reviewed_source_commit"] and
             inventory["response_count"] == mapping["inventory_count"] == len(receipt["mappings"]),
             "inventory_mismatch")
    expected_producer = {"version": producer["version"],
        "wrapper_sha256": producer["wrapper_code"]["digest"]["sha256"],
        "helper_sha256": producer["helper_code"]["digest"]["sha256"],
        "upstream_commit": producer["upstream"]["commit"], "upstream_sha256": UPSTREAM_SHA256}
    _require(receipt["producer"] == expected_producer, "producer_mismatch")
    expected_binding = {"config_sha256": producer["configuration_digest"]["sha256"],
        "source_endpoint": native["source_endpoint"], "rig_id": native["rig_id"],
        "instance_id": producer["instance_id"], "namespace": producer["namespace"],
        "pseudonymize_seats": producer["pseudonymize_seats"],
        "source_host_id": native["source_host_id"], "source_boot_epoch": native["source_boot_epoch"]}
    _require(receipt["binding"] == expected_binding and
             producer["namespace"] == request["scope"]["namespace"], "producer_mismatch")
    raw_ids = [row["raw_node_id"] for row in receipt["mappings"]]
    exported = [row["exported_node_id"] for row in receipt["mappings"]]
    _require(len(raw_ids) == len(set(raw_ids)) and len(exported) == len(set(exported)), "mapping_conflict")
    for raw, exported_id in zip(raw_ids, exported):
        _require(len(raw) <= 128 and (bool(re.fullmatch(r"[0-9a-f]{32}", exported_id))
                 if producer["pseudonymize_seats"] else raw == exported_id), "mapping_conflict")
    full = dict(zip(raw_ids, exported))
    rows = mapping["requested_mappings"]
    for field in ("source_node_id", "logical_seat", "native_node_id", "exported_node_id"):
        _require(len({row[field] for row in rows}) == len(rows), "mapping_conflict")
    _require({row["logical_seat"] for row in rows} == set(request["scope"]["logical_seats"]),
             "scope_mismatch")
    applied = candidate["receiver"]["configuration"]["applied_bindings"]
    for row in rows:
        _require(full.get(row["native_node_id"]) == row["exported_node_id"] and
                 applied.get(row["exported_node_id"]) == row["logical_seat"], "mapping_mismatch")
    return until


def _frame(candidate, config, artifacts):
    receiver, producer = candidate["receiver"], candidate["producer"]
    frame = _artifact_json(receiver["binding_state_frame"], artifacts)
    _shape("binding-state.schema.json", frame)
    current = receiver["configuration"]
    for key in ("receiver_epoch", "module_version", "observation_cursor", "captured_ns"):
        _require(frame[key] == receiver[key], "frame_mismatch")
    _require(frame["project_id"] == config["project_id"] and frame["namespace"] == config["namespace"],
             "scope_mismatch")
    expected = {"schema_version": "1.1.0", "generation": current["generation"],
        "digest": current["digest"]["sha256"], "effective_from_seq": current["effective_from_seq"],
        "origin": "startup_baseline" if current["generation"] == 0 else "receiver_migration",
        "operation_id": current["lineage"].get("operation_id"), "ttl_seconds": config["ttl_seconds"]}
    _require(frame["configuration"] == expected, "frame_configuration_mismatch")
    _require(frame["producer"]["state"] == "journal_pinned" and
             frame["producer"]["instance"] == producer["instance_id"], "frame_producer_mismatch")
    if receiver["mode"] == "shared":
        _require(bool(re.fullmatch(r"[a-z][a-z0-9-]{0,62}", frame["namespace"])), "scope_mismatch")
    rows = frame["bindings"]
    _require(len({row["node_id"] for row in rows}) == len(rows) and
             {row["node_id"]: row["seat"] for row in rows} == config["bindings"], "frame_mapping_mismatch")
    roster = {row["seat"]: row for row in config["roster"]}
    used_sequences = set()
    for row in rows:
        points, blocked = [], {}
        for field in binding_state.FIELDS:
            view = row["fields"][field]
            support = view["support"]
            _require(len({p["label"] for p in support}) == len(support), "cohort_mismatch")
            _require(len({p["observed_ns"] for p in support}) <= 1, "cohort_mismatch")
            for point, is_blocker in [(p, False) for p in support] + ([(view["blocker"], True)] if view["blocker"] else []):
                seq = point["seq"]
                _require(seq <= frame["observation_cursor"] and seq not in used_sequences,
                         "record_identity_conflict")
                used_sequences.add(seq)
                observed, received = _stamp(point["observed_ns"]), _stamp(point["received_ns"])
                _require(received <= _stamp(frame["captured_ns"]), "record_clock_inadmissible")
                _require(point["instance"] == producer["instance_id"] and
                         point["received_under_current_config"] == (seq >= current["effective_from_seq"]),
                         "record_provenance_mismatch")
                _require((observed > received) if is_blocker else (observed <= received), "record_admission_mismatch")
                if point["value"] is not None:
                    _stamp(point["value"])
                record = {"name": binding_state.PREFIX + field, "observed_ns": point["observed_ns"],
                    "value": point["value"], "data": {"node_id": row["node_id"],
                    "label": point["label"], "runtime": point["runtime"]}}
                if is_blocker:
                    _require(not support or seq > max(p["seq"] for p in support), "blocker_mismatch")
                    blocked[record["name"]] = (seq, record)
                else:
                    points.append(record)
        points.sort(key=lambda p: (p["name"], p["data"]["label"] or ""))
        projected = binding_state.reduce_seat(row["node_id"], points, blocked, config["bindings"],
            roster, frame["captured_ns"], config["ttl_seconds"] * 1_000_000_000)
        _require(all(row[key] == value for key, value in projected.items()) and
                 row["declared_runtime"] == roster[row["seat"]]["runtime"] and
                 row["observed"] == bool(points or blocked), "projection_mismatch")
        for field in binding_state.FIELDS:
            view = row["fields"][field]
            projected_field = binding_state.reduce_field(points, binding_state.PREFIX + field,
                frame["captured_ns"], config["ttl_seconds"] * 1_000_000_000,
                binding_state.PREFIX + field in blocked)
            for key in ("reason", "support_freshness", "source_ns"):
                _require(view[key] == projected_field[key], "projection_mismatch")
            _require(view["value"] == row[field] and view["suppressed_by_presence"] ==
                     (field == "activity" and row["presence"] != "running"), "projection_mismatch")
    return frame


def validate_content(request_bytes: bytes, response_bytes: bytes, artifacts: dict[str, bytes],
                     *, now_ns: int) -> ContentValidation:
    """Check available byte/content joins; unresolved custody is always explicit.

    ``now_ns`` is a caller's comparison clock, not trusted acquisition evidence.
    Supplied artifacts are an exact in-memory dictionary, never locators or lazy
    resolvers. Refusals require an empty dictionary and remain unqualified claims.
    """
    _require(type(now_ns) is int and 0 <= now_ns <= UINT64, "invalid_timestamp")
    _require(type(artifacts) is dict and len(artifacts) <= MAX_ARTIFACTS, "artifact_bound")
    artifacts = artifacts.copy()  # stable dictionary; byte values are immutable
    _require(all(type(key) is str and type(value) is bytes for key, value in artifacts.items()),
             "artifact_bound")
    request = _load(request_bytes, MAX_REQUEST)
    response = _load(response_bytes, MAX_CANDIDATE)
    _shape("owner-witness-proposal.schema.json", request, "request")
    _shape("owner-witness-proposal.schema.json", response)
    _require(response["kind"] in {"candidate", "refusal"}, "response_kind")
    _require(now_ns < _stamp(request["deadline_ns"]), "expired")
    expected_correlation = {"request_id": request["request_id"], "nonce": request["nonce"],
        "request_digest": {"domain": "sha256.raw-bytes", "sha256": _sha(request_bytes)}}
    _require(response["correlation"] == expected_correlation, "correlation_mismatch")
    if response["kind"] == "refusal":
        _require(len(response_bytes) <= MAX_REFUSAL, "byte_bound")
        _require(type(artifacts) is dict and not artifacts, "artifact_set_mismatch")
        return ContentValidation("refusal", _sha(request_bytes), _sha(response_bytes), response_bytes, (),
            ("qualified_refusal_peer_and_request_acquisition",))
    _require(response["scope"] == request["scope"], "scope_mismatch")
    refs = _artifacts(request, response, artifacts)
    acquisition = response["acquisition"]
    captured, until = _stamp(acquisition["captured_ns"]), _stamp(acquisition["valid_until_ns"])
    _require(captured <= now_ns < until <= _stamp(request["deadline_ns"]), "expired")
    successor = _selection(response["receiver"]["selection"], request["expected_owner"], acquisition, True)
    successor |= _selection(response["producer"]["selection"], request["expected_owner"], acquisition)
    config = _configuration(request, response, artifacts)
    _migration(response, config, artifacts)
    receipt_until = _receipt(request, response, artifacts, now_ns)
    _require(until <= receipt_until and _stamp(response["identity_mapping"]["completed_ns"]) <= captured,
             "receipt_time_mismatch")
    frame = _frame(response, config, artifacts)
    _require(_stamp(frame["captured_ns"]) <= captured and
             _stamp(response["native"]["captured_ns"]) <= captured, "acquisition_time_mismatch")
    unresolved = UNRESOLVED + (("owner_authorized_successor_relation",) if successor else ())
    if response["receiver"]["configuration"]["generation"]:
        unresolved += ("current_non_superseded_migration_and_owner_selected_configuration",)
    return ContentValidation("candidate", _sha(request_bytes), _sha(response_bytes), response_bytes,
        tuple(sorted((key, value["digest"]["sha256"], value["bytes"]) for key, value in refs.items())), unresolved)
