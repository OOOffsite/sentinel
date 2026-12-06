"""Bounded, read-only access to Sentinel's existing loopback projections.

This module has no MCP dependency. It reuses public JSON contracts rather than
the receiver's private store, source readers or lifecycle controls.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import http.client
import json
from pathlib import Path
import re
import socket
import threading
import time
from typing import Any
from urllib.parse import urlencode, urlsplit

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"
SCHEMA_BASE = "https://sentinel.invalid/contracts/"
MAX_INTEGER = 9007199254740991
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
CALL_TIMEOUT_SECONDS = 5.0

ERRORS = {
    "invalid_arguments": ("Arguments do not match the tool contract.", False),
    "unknown_tool": ("This tool is not available.", False),
    "receiver_unavailable": ("The configured receiver is temporarily unavailable.", True),
    "deadline_exceeded": ("The receiver read exceeded its deadline.", True),
    "endpoint_unavailable": ("This receiver endpoint is unavailable or not configured.", False),
    "receiver_rejected": ("The receiver rejected this read.", False),
    "invalid_response": ("The receiver response does not match its contract.", False),
    "response_too_large": ("The receiver response exceeds the adapter byte limit.", False),
    "identity_mismatch": ("The receiver does not match the configured project and namespace.", False),
    "receiver_changed": ("The receiver changed during this read; retry explicitly.", True),
    "busy": ("The adapter has reached its concurrent read limit.", True),
}


class AdapterError(Exception):
    """A fixed public error; never include a response body or local exception."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(ERRORS[code][0])

    def payload(self) -> dict[str, Any]:
        message, retryable = ERRORS[self.code]
        return {"code": self.code, "message": message, "retryable": retryable}


@dataclass(frozen=True)
class Receiver:
    port: int
    project_id: str
    namespace: str
    mode: str = "legacy"

    def __post_init__(self) -> None:
        if self.mode not in {"legacy", "shared"}:
            raise ValueError("Receiver mode must be legacy or shared")
        # Unlike the legacy exporter namespace, the shared registry ID is a
        # single lowercase path segment. Never decode or normalize this value.
        if self.mode == "shared" and not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", self.namespace):
            raise ValueError("Shared namespace must be an exact namespace registry ID")

    @classmethod
    def from_url(cls, url: str, project_id: str, namespace: str, *, mode: str = "legacy") -> Receiver:
        # Exact numeric IPv4 avoids DNS, proxy/environment resolution and URL
        # normalization surprises. The receiver itself binds IPv4 loopback.
        if not re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}/?", url):
            raise ValueError("URL must be http://127.0.0.1:PORT with no path or credentials")
        port = urlsplit(url).port
        if port is None or not 1 <= port <= 65535:
            raise ValueError("Receiver port must be between 1 and 65535")
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", project_id):
            raise ValueError("Invalid project ID")
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,256}", namespace):
            raise ValueError("Invalid namespace")
        return cls(port, project_id, namespace, mode)


@dataclass(frozen=True)
class ReadTool:
    path: str
    contract: str
    description: str
    parameters: tuple[str, ...] = ()
    max_limit: int = 500

    def receiver_path(self, receiver: Receiver) -> str:
        """Route a fixed tool contract; API versions never downgrade by mode."""
        if receiver.mode == "legacy":
            return self.path
        _, api, version, resource = self.path.split("/")
        return f"/{api}/{version}/namespaces/{receiver.namespace}/{resource}"

    def input_schema(self) -> dict[str, Any]:
        properties = {
            name: {"type": "integer", "minimum": 1 if name == "limit" else 0,
                   "maximum": self.max_limit if name == "limit" else MAX_INTEGER}
            for name in self.parameters
        }
        return {"type": "object", "properties": properties, "additionalProperties": False}


TOOLS = {
    "sentinel_status": ReadTool("/api/v1/status", "status.schema.json", "Read receiver journal status; liveness is not agent progress."),
    "sentinel_roster": ReadTool("/api/v1/roster", "roster.schema.json", "Read declared seats; declared membership is not observed activity."),
    "sentinel_snapshot": ReadTool("/api/v2/snapshot", "snapshot-v2.schema.json", "Read observed and native projections. Optional at is the legacy observation cursor, not an evidence revision.", ("at",)),
    "sentinel_history": ReadTool("/api/v1/history", "history.schema.json", "Read retained observations after a cursor. Defaults: after=0, limit=100; maximum limit=500. History completeness remains unknown.", ("after", "limit")),
    "sentinel_intake": ReadTool("/api/v2/intake", "intake.schema.json", "Read receiver intake diagnostics; counters are not retained observations."),
    "sentinel_coverage": ReadTool("/api/v3/coverage", "coverage-v3.schema.json", "Read project-bound source coverage. Current wrapper state does not prove source freshness or agent progress."),
    "sentinel_evidence": ReadTool("/api/v3/evidence", "evidence-v3.schema.json", "Read optional GitHub/Desktop evidence. Optional at is its independent evidence revision. Unconfigured sources stay unavailable.", ("at",)),
    "sentinel_hooks": ReadTool("/api/v3/hooks", "hook-evidence.schema.json", "Read current project hook receipts. Invocations are not agent liveness, native identity or task acceptance; these are not replay-anchored. Defaults: limit=100, maximum=250.", ("limit",), 250),
    "sentinel_fleet": ReadTool("/api/v4/fleet", "fleet-snapshot.schema.json", "Read explicitly configured rig topology and admitted resource metadata. Rig scope is not project attribution or native control.", ("at",)),
    "sentinel_recovery": ReadTool("/api/v4/recovery", "recovery-history-snapshot.schema.json", "Read retained manager receipts with independent revisions. These do not establish process liveness, health or task success.", ("at",)),
    "sentinel_tasks": ReadTool("/api/v4/tasks", "task-evidence-snapshot.schema.json", "Read explicit task-root evidence with its independent revision. Queue done is not accepted proof. Finite events/tenures remain rig-scoped; this local adapter trusts the local OS account.", ("at",)),
}


@lru_cache(maxsize=1)
def _schemas() -> tuple[dict[str, Any], Registry]:
    schemas = {p.name: json.loads(p.read_text()) for p in CONTRACTS.glob("*.schema.json")}
    registry = Registry().with_resources(
        (SCHEMA_BASE + name, Resource.from_contents(schema)) for name, schema in schemas.items()
    )
    return schemas, registry


def contract_schema(name: str) -> dict[str, Any]:
    """Return a detached schema from the fixed installed contract directory."""
    return json.loads(json.dumps(_schemas()[0][name]))


def validate_payload(name: str, payload: Any, module_version: str | None = None) -> None:
    schemas, registry = _schemas()
    schema = schemas[name]
    if name == "status.schema.json" and module_version is not None:
        # The published status schema pins its distribution's version. Keep its
        # wire structure strict while binding this value to receiver coverage.
        schema = {**schema, "properties": {**schema["properties"], "version": {"const": module_version}}}
    validator = Draft202012Validator({**schema, "$id": SCHEMA_BASE + name}, registry=registry)
    if not validator.is_valid(payload):
        raise AdapterError("invalid_response")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _invalid_constant(_: str) -> None:
    raise ValueError("non-finite number")


def _remaining(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise AdapterError("deadline_exceeded")
    return left


def _shutdown(sock: socket.socket) -> None:
    # Hard wall deadline also interrupts a peer dribbling HTTP header bytes.
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def get_json(receiver: Receiver, path: str, deadline: float) -> Any:
    """Fixed-path direct HTTP. No proxies, redirects, credentials or retries."""
    connection = http.client.HTTPConnection("127.0.0.1", receiver.port, timeout=_remaining(deadline))
    timer = None
    try:
        connection.connect()
        assert connection.sock is not None
        timer = threading.Timer(_remaining(deadline), _shutdown, (connection.sock,))
        timer.daemon = True
        timer.start()
        connection.request("GET", path, headers={"Accept": "application/json", "Connection": "close"})
        with connection.getresponse() as response:
            _remaining(deadline)
            if response.status == 404:
                raise AdapterError("endpoint_unavailable")
            if response.status in {429, 502, 503, 504}:
                raise AdapterError("receiver_unavailable")
            if response.status != 200:
                raise AdapterError("receiver_rejected")
            if response.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                raise AdapterError("invalid_response")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise AdapterError("invalid_response")
            length = response.getheader("Content-Length")
            if length is not None:
                if not re.fullmatch(r"[0-9]{1,16}", length):
                    raise AdapterError("invalid_response")
                if int(length) > MAX_RESPONSE_BYTES:
                    raise AdapterError("response_too_large")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            _remaining(deadline)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise AdapterError("response_too_large")
            if length is not None and len(raw) != int(length):
                raise AdapterError("invalid_response")
            return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    except AdapterError:
        raise
    except (TimeoutError, socket.timeout):
        raise AdapterError("deadline_exceeded") from None
    except (OSError, http.client.HTTPException):
        code = "deadline_exceeded" if time.monotonic() >= deadline else "receiver_unavailable"
        raise AdapterError(code) from None
    except (ValueError, UnicodeError, RecursionError):
        raise AdapterError("invalid_response") from None
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()


def _check_identity(receiver: Receiver, coverage: dict[str, Any]) -> None:
    if (coverage["project_id"], coverage["namespace"]) != (receiver.project_id, receiver.namespace):
        raise AdapterError("identity_mismatch")


def _check_payload_identity(receiver: Receiver, data: Any) -> None:
    # Existing contracts reserve these identity keys at multiple nesting levels.
    if isinstance(data, dict):
        if "project_id" in data and data["project_id"] != receiver.project_id:
            raise AdapterError("identity_mismatch")
        if "namespace" in data and data["namespace"] != receiver.namespace:
            raise AdapterError("identity_mismatch")
        for value in data.values():
            _check_payload_identity(receiver, value)
    elif isinstance(data, list):
        for value in data:
            _check_payload_identity(receiver, value)


def read_tool(receiver: Receiver, name: str, arguments: Any) -> dict[str, Any]:
    """One bounded read with coverage pre/postflight; no persistent state."""
    tool = TOOLS.get(name)
    if tool is None:
        raise AdapterError("unknown_tool")
    arguments = {} if arguments is None else arguments
    if not Draft202012Validator(tool.input_schema()).is_valid(arguments):
        raise AdapterError("invalid_arguments")
    # JSON Schema integers include mathematical integral floats; require actual
    # JSON integers for unambiguous URL/cursor handling.
    if any(type(value) is not int for value in arguments.values()):
        raise AdapterError("invalid_arguments")
    deadline = time.monotonic() + CALL_TIMEOUT_SECONDS

    def coverage() -> dict[str, Any]:
        # Shared receivers must expose this same identity/epoch contract. Older
        # namespace servers return 404, which remains unavailable with no
        # discovery, legacy fallback or manufactured coverage/epoch.
        result = get_json(receiver, TOOLS["sentinel_coverage"].receiver_path(receiver), deadline)
        validate_payload("coverage-v3.schema.json", result)
        _check_identity(receiver, result)
        return result

    before = coverage()
    if name == "sentinel_coverage":
        data = before
    else:
        query = {"after": 0, "limit": 100} if name == "sentinel_history" else {}
        query.update(arguments)
        path = tool.receiver_path(receiver) + ("?" + urlencode(query) if query else "")
        data = get_json(receiver, path, deadline)
        validate_payload(tool.contract, data, before["module_version"])
        _check_payload_identity(receiver, data)
        after = coverage()
        if (before["receiver_epoch"], before["module_version"]) != (after["receiver_epoch"], after["module_version"]):
            raise AdapterError("receiver_changed")
        if name == "sentinel_intake" and data["epoch"] != before["receiver_epoch"]:
            raise AdapterError("receiver_changed")
    _remaining(deadline)
    return {
        "schema_version": "1.0.0",
        "receiver": {"project_id": receiver.project_id, "namespace": receiver.namespace,
                     "epoch": before["receiver_epoch"], "module_version": before["module_version"]},
        "data": data,
    }
