"""Local, single-use comparison attempts for the unaccepted witness proposal.

These are pending comparison contexts, never acquired owner authority. No
provider, transport, credential, native grant or runtime action is implemented.
The real owner's peer, grant revocation and current selection remain unavailable.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
import secrets
import threading
import time
import uuid
import weakref
from typing import Mapping

try:
    from . import owner_witness_validation as validation
except ImportError:
    import owner_witness_validation as validation

BUDGET_NS = 5_000_000_000
MAX_CONTEXTS = 128
UINT64_MAX = 18_446_744_073_709_551_615
SAFE_INTEGER = 9_007_199_254_740_991
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}\Z")
_PROJECT = re.compile(r"[a-z][a-z0-9-]{0,62}\Z")
_SEAT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*\.[A-Za-z0-9][A-Za-z0-9._:-]*\Z")
_HEX = re.compile(r"[a-f0-9]{64}\Z")
_CONSTRUCTION_KEY = object()
_LOCK = threading.Lock()
_ATTEMPTS = weakref.WeakKeyDictionary()


class ComparisonError(ValueError):
    """A fixed error code; never disclose candidate or artifact content."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _token(value):
    return type(value) is str and _TOKEN.fullmatch(value) is not None


def _integer(value, maximum=SAFE_INTEGER):
    return type(value) is int and 0 <= value <= maximum


@dataclass(frozen=True, slots=True)
class ComparisonPins:
    """Caller-selected comparison expectations, not acquired ownership facts."""

    project_id: str
    namespace: str
    owner_id: str
    manager_incarnation: str
    receiver_service_id: str
    receiver_origin: str
    mode: str
    receiver_run_id: str
    receiver_epoch: str
    configuration_generation: int
    configuration_digest: str
    exporter_instance_id: str
    receiver_source_commit: str

    def __post_init__(self):
        token_fields = (self.namespace, self.owner_id, self.manager_incarnation,
                        self.receiver_service_id, self.receiver_run_id,
                        self.receiver_epoch, self.exporter_instance_id)
        origin = (re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})",
                              self.receiver_origin)
                  if type(self.receiver_origin) is str else None)
        if (not all(_token(value) for value in token_fields)
                or type(self.project_id) is not str or not _PROJECT.fullmatch(self.project_id)
                or len(self.namespace) > 128 or type(self.mode) is not str
                or self.mode not in {"legacy", "shared"}
                or self.mode == "shared" and not _PROJECT.fullmatch(self.namespace)
                or not origin or int(origin[1]) > 65535
                or not _integer(self.configuration_generation)
                or type(self.configuration_digest) is not str
                or not _HEX.fullmatch(self.configuration_digest)
                or type(self.receiver_source_commit) is not str
                or not re.fullmatch(r"[a-f0-9]{40}", self.receiver_source_commit)
                or not re.fullmatch(r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}",
                                    self.exporter_instance_id)):
            raise ComparisonError("invalid_comparison_pins")


class PendingWitnessContext:
    """Opaque handle. It cannot be copied, serialized, restored or qualified."""

    __slots__ = ("__weakref__",)

    def __init__(self, key=None):
        if key is not _CONSTRUCTION_KEY:
            raise ComparisonError("invalid_context")

    @property
    def request_bytes(self) -> bytes:
        with _LOCK:
            return _attempt(self).request_bytes

    def __reduce_ex__(self, protocol):
        raise TypeError("Pending witness contexts cannot be serialized")

    def __copy__(self):
        raise TypeError("Pending witness contexts cannot be copied")

    def __deepcopy__(self, memo):
        raise TypeError("Pending witness contexts cannot be copied")


@dataclass(slots=True)
class _Attempt:
    pins: ComparisonPins
    request_bytes: bytes
    issued_ns: int
    wall_deadline_ns: int
    monotonic_deadline_ns: int
    last_wall_ns: int
    last_monotonic_ns: int
    state: str = "pending"


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    """Verified comparison checks only; every result lacks owner authority."""

    content: object
    receiver_origin: str
    mode: str
    compared_ns: int

    @property
    def owner_authority(self) -> str:
        return "unavailable"

    @property
    def native_record_lineage(self) -> str:
        return "unavailable"


def _attempt(context):
    if type(context) is not PendingWitnessContext or context not in _ATTEMPTS:
        raise ComparisonError("invalid_context")
    return _ATTEMPTS[context]


def _timely(attempt, wall, monotonic):
    if (not _integer(wall, UINT64_MAX) or wall < attempt.last_wall_ns
            or not _integer(monotonic, UINT64_MAX) or monotonic < attempt.last_monotonic_ns):
        raise ComparisonError("clock_regression")
    if wall >= attempt.wall_deadline_ns or monotonic >= attempt.monotonic_deadline_ns:
        raise ComparisonError("deadline_exceeded")
    attempt.last_wall_ns = wall
    attempt.last_monotonic_ns = monotonic


def begin_comparison(pins: ComparisonPins, declaration_manifest: dict,
                     logical_seats) -> PendingWitnessContext:
    """Generate fresh request bytes and hold a bounded in-memory expectation.

    Pins and artifact references are comparison data supplied by the caller.
    This function neither acquires an owner nor issues a native grant.
    """
    if type(pins) is not ComparisonPins:
        raise ComparisonError("invalid_comparison_pins")
    # Reconstruct, so even mutation through object.__setattr__ on an external
    # frozen instance cannot change the held copy after this boundary.
    pins = ComparisonPins(**{name: getattr(pins, name) for name in pins.__slots__})
    value = declaration_manifest
    if (type(value) is not dict or set(value) != {"artifact_id", "digest", "bytes"}
            or not _token(value["artifact_id"])
            or type(value["digest"]) is not dict
            or set(value["digest"]) != {"domain", "sha256"}
            or value["digest"]["domain"] != "sha256.raw-bytes"
            or type(value["digest"]["sha256"]) is not str
            or not _HEX.fullmatch(value["digest"]["sha256"])
            or not _integer(value["bytes"], 2 * 1024 * 1024)):
        raise ComparisonError("invalid_manifest_reference")
    if (type(logical_seats) not in {tuple, list} or not 1 <= len(logical_seats) <= 64
            or any(type(seat) is not str or len(seat) > 256 or not _SEAT.fullmatch(seat)
                   for seat in logical_seats)
            or len(set(logical_seats)) != len(logical_seats)):
        raise ComparisonError("invalid_requested_seats")
    wall, monotonic = time.time_ns(), time.monotonic_ns()
    if (not _integer(wall, UINT64_MAX - BUDGET_NS)
            or not _integer(monotonic, UINT64_MAX - BUDGET_NS)):
        raise ComparisonError("invalid_clock")
    request = {"schema": "sentinel.owner-witness-proposal/1", "kind": "request",
               "purpose": "binding_witness_read", "request_id": str(uuid.uuid4()),
               "nonce": secrets.token_hex(32),
               "scope": {"project_id": pins.project_id, "namespace": pins.namespace,
                         "kind": "exact_requested_seats", "logical_seats": list(logical_seats)},
               "deadline_ns": str(wall + BUDGET_NS), "declaration_manifest": value,
               "expected_owner": {"owner_id": pins.owner_id,
                                  "manager_incarnation": pins.manager_incarnation,
                                  "receiver_service_id": pins.receiver_service_id}}
    raw = json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(raw) > 64 * 1024:
        raise ComparisonError("request_too_large")
    context = PendingWitnessContext(_CONSTRUCTION_KEY)
    with _LOCK:
        for old, record in list(_ATTEMPTS.items()):
            if record.state not in {"pending", "validating"} or (
                    record.state == "pending" and monotonic >= record.monotonic_deadline_ns):
                del _ATTEMPTS[old]
        if len(_ATTEMPTS) >= MAX_CONTEXTS:
            raise ComparisonError("comparison_capacity")
        _ATTEMPTS[context] = _Attempt(pins, raw, wall, wall + BUDGET_NS,
                                     monotonic + BUDGET_NS, wall, monotonic)
    return context


def _compare_pins(pins, response):
    if response["kind"] == "refusal":
        return  # Only bound refusal content; not an authenticated owner refusal.
    receiver, producer = response["receiver"], response["producer"]
    current = receiver["selection"]["current"]
    actual = (response["scope"]["project_id"], response["scope"]["namespace"],
              response["acquisition"]["owner_id"], response["acquisition"]["manager_incarnation"],
              current["service_id"], receiver["mode"], current["run_id"],
              receiver["receiver_epoch"], receiver["configuration"]["generation"],
              receiver["configuration"]["digest"]["sha256"], producer["instance_id"],
              receiver["implementation"]["source_commit"])
    expected = (pins.project_id, pins.namespace, pins.owner_id, pins.manager_incarnation,
                pins.receiver_service_id, pins.mode, pins.receiver_run_id, pins.receiver_epoch,
                pins.configuration_generation, pins.configuration_digest,
                pins.exporter_instance_id, pins.receiver_source_commit)
    if actual != expected:
        raise ComparisonError("selection_mismatch")


def compare_response(context: PendingWitnessContext, response_bytes: bytes,
                     artifacts: Mapping[str, bytes]) -> ComparisonResult:
    """Consume before parsing; any failure, expiry or cancellation is terminal."""
    with _LOCK:
        attempt = _attempt(context)
        if attempt.state != "pending":
            raise ComparisonError("context_consumed")
        attempt.state = "validating"
    try:
        entry_wall, entry_monotonic = time.time_ns(), time.monotonic_ns()
        _timely(attempt, entry_wall, entry_monotonic)
        result = validation.validate_content(attempt.request_bytes, response_bytes,
                                             artifacts, now_ns=entry_wall)
        response = json.loads(response_bytes)
        _compare_pins(attempt.pins, response)
        with _LOCK:
            if attempt.state == "cancelled":
                raise ComparisonError("context_cancelled")
            wall = time.time_ns()
            _timely(attempt, wall, time.monotonic_ns())
            if response["kind"] == "candidate" and wall >= int(response["acquisition"]["valid_until_ns"]):
                raise ComparisonError("candidate_expired")
            attempt.state = "compared"
        return ComparisonResult(result, attempt.pins.receiver_origin, attempt.pins.mode, wall)
    except BaseException:
        with _LOCK:
            if attempt.state != "cancelled":
                attempt.state = "failed"
        raise


def cancel(context: PendingWitnessContext) -> None:
    """Cancel this local attempt, not an external owner's native grant."""
    with _LOCK:
        attempt = _attempt(context)
        if attempt.state in {"pending", "validating"}:
            attempt.state = "cancelled"


def require_qualified_owner(context: PendingWitnessContext) -> None:
    """No accepted owner bootstrap exists; there is intentionally no true path."""
    raise ComparisonError("owner_interface_unavailable")
