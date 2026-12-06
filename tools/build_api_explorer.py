#!/usr/bin/env python3
"""Build the offline API explorer from canonical contracts and synthetic projections.

No service is started. Only a temporary, synthetic journal is written. This module
is also callable by the site builder through build(output_asset_directory).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
ORIGIN = "https://sentinel-fixture.invalid"
SHARED_ROUTES = {
    "/api/v1/namespaces/{namespace}/status": "status",
    "/api/v1/namespaces/{namespace}/roster": "roster",
    "/api/v1/namespaces/{namespace}/history": "history",
    "/api/v2/namespaces/{namespace}/snapshot": "snapshot",
    "/api/v3/namespaces/{namespace}/coverage": "coverage",
    "/api/v3/namespaces/{namespace}/binding-state": "binding-state",
}


def bundled_contract() -> dict:
    """Move repository-local references into OpenAPI components, fail closed."""
    spec = json.loads((CONTRACTS / "openapi.json").read_text())
    schemas: dict = {}

    def rewrite(value, source):
        if isinstance(value, list):
            return [rewrite(item, source) for item in value]
        if not isinstance(value, dict):
            return value
        result = {}
        for key, item in value.items():
            if key in {"$schema", "$id"}:
                continue
            if key == "$ref":
                filename, _, fragment = item.partition("#")
                filename = filename or source
                if Path(filename).name != filename or not filename.endswith(".schema.json"):
                    raise ValueError(f"Unpublished API reference: {item}")
                name = filename.removesuffix(".schema.json")
                if filename != source and name not in schemas:
                    schemas[name] = {}  # terminate recursive references
                    schemas[name] = rewrite(json.loads((CONTRACTS / filename).read_text()), filename)
                result[key] = f"#/components/schemas/{name}{fragment}"
            else:
                result[key] = rewrite(item, source)
        return result

    spec = rewrite(spec, "openapi.json")
    spec["components"] = {"schemas": schemas}
    spec["servers"] = [{"url": ORIGIN, "description": "Synthetic fixture only — no network request"}]
    spec["info"]["description"] += (
        "\n\n**Documentation sandbox.** Every Execute result is a deterministic synthetic fixture. "
        "No Sentinel receiver is connected. Source schemas are unchanged; the server URL, "
        "grouping and examples are a documentation overlay. Ingest tests model empty no-record "
        "batches only. SSE tests return one sample frame, then finish. Shared read examples "
        "use only the fictional orbit and harbor namespaces, with separate synthetic journals "
        "and overlapping node IDs. Unknown namespaces never use default fixture data."
    )
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            for parameter in operation.get("parameters",[]):
                if parameter.get("in")=="path" and parameter.get("name")=="namespace":parameter["example"]="orbit"
            operation["tags"] = ["Namespaces" if path in SHARED_ROUTES or path.startswith("/namespaces/") else "Intake" if method == "post" else "Evidence" if "/v3/" in path else "Observation"]
            operation["summary"] = {
                "/api/v1/status": "Journal identity and retained counters",
                "/api/v1/roster": "Declared seats",
                "/api/v1/snapshot": "Observed or replayed seat state",
                "/api/v1/history": "Page retained observations",
                "/api/v2/snapshot": "Observation and native evidence",
                "/api/v2/intake": "Request outcomes, independent of journal rows",
                "/api/v2/events": "Observation invalidation notices",
                "/api/v3/coverage": "Explicit source coverage and limits",
                "/api/v3/evidence": "Independent source revisions",
                "/api/v3/events": "Source evidence invalidation notices",
                "/api/v3/hooks": "Independent hook receipts (development)",
                "/api/v3/binding-state": "Applied mapping and original field evidence (unreleased)",
                "/api/v1/namespaces/{namespace}/status": "One namespace's journal identity and counters",
                "/api/v1/namespaces/{namespace}/roster": "One namespace's declared seats",
                "/api/v1/namespaces/{namespace}/history": "Page one namespace's retained observations",
                "/api/v2/namespaces/{namespace}/snapshot": "One namespace's observation and native projection",
                "/api/v3/namespaces/{namespace}/coverage": "One namespace's identity and source coverage",
                "/api/v3/namespaces/{namespace}/binding-state": "One namespace's applied mapping and field evidence (unreleased)",
                "/namespaces/{namespace}/v1/logs": "Allowlisted OTLP JSON logs for one namespace",
                "/namespaces/{namespace}/v1/metrics": "Allowlisted OTLP JSON metrics for one namespace",
                "/v1/logs": "Allowlisted OTLP JSON logs",
                "/v1/metrics": "Allowlisted OTLP JSON metrics",
            }.get(path, operation.get('summary', 'Read scoped evidence'))
            if method == "post":
                envelope = "resourceLogs" if path.endswith("logs") else "resourceMetrics"
                operation["requestBody"]["content"]["application/json"]["example"] = {envelope: []}
    return spec


def synthetic_examples(version: str) -> dict:
    # Reuse Sentinel's real projection rules instead of implementing a second
    # interpretation of TTL, replay anchoring, or evidence limits in JavaScript.
    sys.path.insert(0, str(ROOT / "tools"))
    import sentinel
    import hook_capture

    config = {
        "version": "1.1.0", "project_id": "fixture", "title": "Synthetic API example",
        "namespace": "fixture", "ttl_seconds": 90,
        "roster": [{"seat": "example.operator", "team": "example", "runtime": "codex"}],
        "bindings": {"fixture-node": "example.operator"},
    }
    observed = 1_000_000_000_000
    examples: dict = {}
    with tempfile.TemporaryDirectory(prefix="sentinel-api-fixture-") as directory:
        hook_dir = Path(directory).resolve() / 'hooks'
        hook_dir.mkdir(mode=0o700)
        (hook_dir / 'setup.json').write_text(json.dumps({'schema_version': '1.0.0',
            'project_id': 'fixture', 'namespace': 'fixture', 'harness': 'claude-code', 'hook_token': '0' * 32}))
        hook_capture.capture(hook_dir, {'hook_event_name': 'PostToolUse', 'session_id': 'synthetic-session',
                                      'tool_name': 'Read'}, now_ns=observed)
        with patch.object(sentinel.time, "time_ns", return_value=observed):
            store = sentinel.Store(Path(directory) / "journal.sqlite", config)
            rows = [
                {"kind": "metric", "namespace": "fixture", "instance": "fixture-exporter",
                 "observed_ns": str(observed), "name": f"openrig.seat.{name}", "value": "1",
                 "data": {"node_id": "fixture-node", "runtime": "codex", "label": label}}
                for name, label in (("presence", "running"), ("activity", "working"))
            ]
            store.ingest(rows)
            native = {
                "schema_version": "1.0.0", "config_digest": "a" * 64,
                "source_version": "0.7.21", "source_boot": "fixture-boot", "observed_ns": str(observed),
                "transport": {"state": "available", "reason": "retained_outbox_window", "truncated": False, "rows": []},
                "health": {"state": "partial", "reason": "native_health_coverage", "scope": "rig",
                           "coverage_scope": "source_global", "evaluated_ns": None,
                           "source_evaluated_ns": None, "truncated": False, "coverage": [], "rows": []},
                "missions": {"state": "partial", "reason": "native_mission_index", "declared_total": 0,
                             "indexed_count": 0, "rows": []},
            }
            kv = lambda key, value: {"key": key, "value": {"stringValue": value}}
            envelope = {"resourceLogs": [{
                "resource": {"attributes": [kv("service.name", "openrig-telemetry-exporter"),
                    kv("openrig.source.namespace", "fixture"), kv("service.instance.id", "fixture-exporter")]},
                "scopeLogs": [{"scope": {"name": sentinel.native_evidence.SCOPE, "version": "1"},
                    "logRecords": [{"body": {"stringValue": sentinel.native_evidence.NAME},
                        "observedTimeUnixNano": str(observed),
                        "attributes": [kv("sentinel.native.payload", json.dumps(native))]}]}],
            }]}
            store.ingest(sentinel.norm("logs", envelope, "fixture"))
        with patch.object(sentinel.time, "time_ns", return_value=observed + 1):
            store.ingest([{"kind": "log", "namespace": "fixture", "instance": "fixture-exporter",
                          "observed_ns": str(observed + 1), "name": "openrig.telemetry.gap",
                          "value": None, "data": {"label": "historical_transitions_not_read"}}])
        for scenario, clock in (("fresh", observed + 2), ("stale", observed + 91_000_000_000)):
            with patch.object(sentinel.time, "time_ns", return_value=clock):
                examples[scenario] = {
                    "/api/v1/status": store.status(), "/api/v1/roster": config["roster"],
                    "/api/v1/snapshot": store.snapshot(), "/api/v2/snapshot": store.snapshot_v2(),
                    "/api/v1/history": store.history(0, 100),
                    "/api/v3/coverage": store.coverage("fixture-epoch", version),
                    "/api/v3/binding-state": store.binding_state("fixture-epoch", version),
                    "/api/v3/hooks": hook_capture.snapshot(hook_dir, 'fixture', 'fixture', now_ns=clock),
                    "/api/v2/intake": {"schema_version": "1.0.0", "epoch": "fixture-epoch",
                                       "since_ns": str(observed), "outcomes": []},
                }
        examples["replays"] = {
            str(at): {"/api/v1/snapshot": store.snapshot(at), "/api/v2/snapshot": store.snapshot_v2(at)}
            for at in range(store.status()["cursor"] + 1)
        }
        (hook_dir / 'setup.json').write_text('{}')
        examples['hook_unavailable'] = hook_capture.snapshot(hook_dir, 'fixture', 'fixture', now_ns=observed + 2)
    return examples


def synthetic_namespace_examples(version: str) -> dict:
    """Exercise actual Registry/Store isolation without starting a server."""
    sys.path.insert(0, str(ROOT / "tools"))
    import namespaces
    import sentinel

    observed = 1_000_000_000_000
    configs = [{
        "id": name, "display_name": f"Synthetic {name.title()}", "config": {
            "version": "1.1.0", "project_id": f"{name}-fixture",
            "title": f"Synthetic {name.title()} project", "namespace": name,
            "ttl_seconds": 90,
            "roster": [{"seat": f"{name}.operator", "team": name, "runtime": "codex"}],
            "bindings": {"shared-fixture-node": f"{name}.operator"},
        },
    } for name in ("orbit", "harbor")]
    examples = {}
    with tempfile.TemporaryDirectory(prefix="sentinel-shared-api-fixture-") as directory:
        registry = namespaces.Registry(Path(directory), {"version": "1.0.0", "namespaces": configs})
        for name, activity in (("orbit", "working"), ("harbor", "idle")):
            store = registry.store(name)
            with patch.object(sentinel.time, "time_ns", return_value=observed):
                store.ingest([
                    {"kind": "metric", "namespace": name, "instance": f"{name}-fixture-exporter",
                     "observed_ns": str(observed), "name": f"openrig.seat.{signal}", "value": "1",
                     "data": {"node_id": "shared-fixture-node", "runtime": "codex", "label": label}}
                    for signal, label in (("presence", "running"), ("activity", activity))
                ])
            with patch.object(sentinel.time, "time_ns", return_value=observed + 1):
                store.ingest([{"kind": "log", "namespace": name, "instance": f"{name}-fixture-exporter",
                    "observed_ns": str(observed + 1), "name": "openrig.telemetry.gap", "value": None,
                    "data": {"label": "historical_transitions_not_read"}}])
            examples[name] = {}
            for scenario, clock in (("fresh", observed + 2), ("stale", observed + 91_000_000_000)):
                with patch.object(sentinel.time, "time_ns", return_value=clock):
                    projections = {"status": store.status(), "roster": store.config["roster"],
                        "history": store.history(0, 100), "snapshot": store.snapshot_v2(),
                        "coverage": store.coverage("shared-fixture-epoch", version),
                        "binding-state": store.binding_state("shared-fixture-epoch", version)}
                    examples[name][scenario] = {route: projections[resource]
                                               for route, resource in SHARED_ROUTES.items()}
            with patch.object(sentinel.time, "time_ns", return_value=observed + 2):
                examples[name]["replays"] = {
                    str(at): {"/api/v2/namespaces/{namespace}/snapshot": store.snapshot_v2(at)}
                    for at in range(store.status()["cursor"] + 1)
                }
    return examples


def validate_examples(examples: dict) -> None:
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource

    registry = Registry().with_resources(
        (path.name, Resource.from_contents(json.loads(path.read_text())))
        for path in CONTRACTS.glob("*.schema.json")
    )
    canonical = json.loads((CONTRACTS / "openapi.json").read_text())
    collections = [examples["fresh"], examples["stale"], *examples["replays"].values(),
                   {'/api/v3/hooks': examples['hook_unavailable']}]
    for scoped in examples["namespaces"].values():
        collections.extend([scoped["fresh"], scoped["stale"], *scoped["replays"].values()])
    for collection in collections:
        for path, value in collection.items():
            schema = canonical["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
            Draft202012Validator(schema, registry=registry).validate(value)


def build(destination: Path | None = None) -> Path:
    destination = destination or ROOT / "site/assets/api"
    destination.mkdir(parents=True, exist_ok=True)
    spec = bundled_contract()
    examples = synthetic_examples(spec["info"]["version"])
    examples["namespaces"] = synthetic_namespace_examples(spec["info"]["version"])
    validate_examples(examples)
    for path in examples["fresh"]:
        spec["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["examples"] = {
            scenario: {"summary": f"Synthetic {scenario} fixture", "value": samples[path]}
            for scenario, samples in (("fresh", examples["fresh"]), ("stale", examples["stale"]))
        }
    for route in SHARED_ROUTES:
        spec["paths"][route]["get"]["responses"]["200"]["content"]["application/json"]["examples"] = {
            f"{namespace}_{scenario}": {"summary": f"Synthetic {namespace}: {scenario}",
                                       "value": scoped[scenario][route]}
            for namespace, scoped in examples["namespaces"].items()
            for scenario in ("fresh", "stale")
        }
    document = {"spec": spec, "examples": examples}
    serialized = json.dumps(document, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    target = destination / "contract.js"
    target.write_text("// Generated by tools/build_api_explorer.py. Do not edit.\nexport default " + serialized + ";\n")
    (destination / "contract.json").write_text(json.dumps(spec, indent=2) + "\n")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("--check", action="store_true", help="Reject stale checked-in contract/examples without changing files")
    args = parser.parse_args()
    if args.check:
        target = args.destination or ROOT / "site/assets/api"
        with tempfile.TemporaryDirectory(prefix="sentinel-api-check-") as directory:
            generated = Path(directory)
            build(generated)
            for name in ("contract.js", "contract.json"):
                if not (target / name).is_file() or (target / name).read_bytes() != (generated / name).read_bytes():
                    parser.exit(1, f"Stale API explorer asset: {name}; run tools/build_api_explorer.py\n")
        print("API explorer contract and synthetic projections match canonical sources")
    else:
        print(build(args.destination))
