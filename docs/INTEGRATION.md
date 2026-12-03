# Integration decision: read-only observability

ADR-S01 was introduced with 0.4.0. This public summary covers **0.8.0a0**; the original decision is preserved in repository history. Package, observation and simulation versions are separate.

## Decision

Sentinel is an independent companion to OpenRig. Reuse OpenRig's supported metadata boundary and the pinned `smota/openrig-telemetry` exporter rather than reading its private database or creating another agent controller. Sentinel validates an allowlisted OTLP JSON subset, commits normalized metadata to SQLite and serves bounded read APIs and a local dashboard.

OpenRig owns agents and queues. The exporter owns native sampling, checkpointing and retry. Sentinel owns retained observation history, derived evidence and presentation. A received observation, a running process, reported work and independently accepted work are distinct facts.

## Implemented capabilities

| Release | Addition | Boundary |
| --- | --- | --- |
| 0.4.0 | Local receiver, journal, roster and replay | Trusted local account; no remote authentication |
| 0.5.0 | Shared UI, bounded native transport/health, optional overlay and project-owned entry | Native addresses do not establish immutable communication edges |
| 0.6.0 | SSE notifications, intake diagnostics, browser recovery and clock admission | Notifications invalidate reads; they are not durable event delivery |
| 0.7.0a0 | Explicit GitHub/desktop sources, independent evidence revisions and coverage | Selected jobs and reported turns do not establish mission acceptance |
| 0.8.0a0 | Explicit local namespaces, guided setup, optional MCP/TUI, specialist resources, identity receipts and offline binding epochs | Shared projections have narrower source coverage; migration requires stopped writers |

See [architecture](wiki/architecture.md), [API](reference/api.md), [contracts](reference/contracts.md) and [release status](STATUS.md) for current interfaces and evidence.

## Compatibility and privacy

The reviewed native source is OpenRig 0.7.21 and exporter commit `1beecce96befec880a93f60b11d83b44d7347620`. Verify the exact source/runtime pairing before deployment. Keep one exporter per journal/namespace and preserve checkpoint-bound identity. Changing an instance, namespace or source binding requires a reviewed migration.

The [source coverage reference](reference/source-coverage.md) inventories what
that pin reads, emits, retains and displays. In particular, `--rig` scopes seat
inventory and optional native evidence; queue transitions remain daemon-wide.
The queue API rejects rig/node filters, and a Sentinel namespace is not proof of
queue-to-project attribution. Duration histograms retain counts only; traces,
finite event history and native mission acceptance are not supported projections.

Observation/configuration 1.1.0, native evidence 1.0.0, snapshot v2 2.0.0 and simulation 1.0.0 remain preserved. Optional evidence-v3 uses a separate source configuration and revision history. No prompt, transcript, tool body or raw message capture is introduced.

The loopback receiver trusts the OS account. Host/Origin guards are browser protections, not tenant authentication. The explicit local registry provides shared namespaces in 0.8.0a0. Automatic remote registration, authenticated remote access and archival storage remain [planned work](wiki/namespace-pilot-acceptance.md).

## Alternatives and remaining work

A custom exporter, second queue, daemon-database reader and inferred message graph were rejected. The optional [OpenRig coverage patch](guides/openrig-companion.md) is separately installed and validated; the Python package does not modify OpenRig. The [MCP adapter](guides/mcp.md) is an optional read client, not a controller.

Project-proof collection, declared relationships and historical endpoint identity require their own reviewed contracts. See the [compatibility roadmap](design/openrig-compatibility-refactor-plan.md) and [transport decision](research/DRTW-async-transport-decision.md).

The [OpenRig UI incorporation plan](wiki/openrig-ui-integration.md) defines the
broader operational target based on a live UI review: work and custody,
attention, proof/artifacts, resources/configuration, audit and verified native
action paths. These planned domains exceed the released exporter's coverage.
Native handoffs preserve OpenRig ownership; direct command integration requires
its own reviewed authorization and result contract.

## Primary references

- [OpenRig telemetry](https://openrig.dev/docs/telemetry): supported metadata boundary.
- [Pinned exporter](https://github.com/smota/openrig-telemetry/tree/1beecce96befec880a93f60b11d83b44d7347620): checkpoint and OTLP behavior.
- [OpenTelemetry OTLP](https://opentelemetry.io/docs/specs/otlp/): protocol vocabulary; Sentinel supports only its documented subset.
- [SQLite WAL](https://www.sqlite.org/wal.html): durability and local concurrency constraints.
