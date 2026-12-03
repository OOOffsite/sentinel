# Architecture

Sentinel retains evidence about a fleet without becoming its execution controller. OpenRig owns native agent lifecycle and queue state; the pinned exporter owns native-source collection. Sentinel validates the supported metadata, commits a journal, and exposes bounded projections to its dashboard and other read clients.

This page describes the **0.8.0a0 implementation**, including explicit local
namespaces, optional MCP, project-local setup/hooks and one-shot recovery
inspection. These bounded features do not complete the full namespace pilot,
remote deployment or automatic recovery integration. Consult the
[release guide](../guides/release-0.8.0a0.md), [status](../STATUS.md) and
[MCP verification](../reference/mcp-verification.md) for publication and evidence.
Package availability does not certify a running consumer.

## Current evidence architecture

![Component diagram showing OpenRig metadata through the pinned exporter and receiver into SQLite, optional GitHub and Desktop source samples entering a separate revision domain, and read APIs serving the observed dashboard.](../../site/assets/diagrams/mcp-current-system.svg)

*Figure 1. The original single-project observation/MCP baseline. Arrows describe component data flow, not messages between agents. This retained diagram does not depict the later shared namespace registry, independent hooks or one-shot recovery reader. [Open full-size SVG](../../site/assets/diagrams/mcp-current-system.svg) · [Editable PlantUML](../diagrams/mcp/current-system.puml).*

The native path is OpenRig's supported metadata API → pinned `smota/openrig-telemetry` exporter → Sentinel's allowlisted OTLP HTTP JSON receiver → SQLite metadata journal. The receiver does not read OpenRig's daemon database or run a second native-source poller. The exporter retains responsibility for its cursor, coverage, retry, checkpoint and sampling behavior.

The optional, explicitly configured source coordinator is a separate
single-project-mode path. It serially gathers bounded **selected GitHub
build-job evidence** and a **separately trusted local Desktop report**, then
retains independently versioned source samples. Shared mode does not configure
or expose this domain. Read handlers consume retained data; they do not invoke
providers, read Desktop source files, or collect terminal, screen, prompt or
transcript content. Re-reading a stale Desktop report does not make its captured
turn evidence fresh.

The single-project browser reads projections and listens for SSE invalidations.
A notification means “read the snapshot again”; it is not a durable event log
or evidence of source health. The shared dashboard instead polls the selected
namespace's committed snapshots and coverage; its one-frame event endpoint is
not a sustained stream. The [HTTP API](../reference/api.md) and
[namespace design](../design/namespace-vertical-slice.md) define these distinct
readback rules. Simulation remains separate from the observed journal.

## Durable intake and bounded reads

![UML sequence diagram showing request guards and normalization, a transactional journal write, rollback on failure, HTTP acknowledgment only after commit, and receiver-local outcome counting after the socket response write.](../../site/assets/diagrams/mcp-intake-sequence.svg)

*Figure 2. Commit and acknowledgment are distinct steps. [Open full-size SVG](../../site/assets/diagrams/mcp-intake-sequence.svg) · [Editable PlantUML](../diagrams/mcp/intake-sequence.puml).*

A supported intake request passes local request guards, body limits, envelope validation, allowlisting, normalization and deduplication before the journal transaction commits. The receiver acknowledges only after that commit. Exact duplicates and empty supported batches can succeed without adding a journal row. Intake counters describe successfully written server responses, not proof of client receipt; retained rows, accepted requests and source events are different quantities.

| Read surface | Scope and ordering |
| --- | --- |
| Status and roster | Journal status and declared configuration; neither proves source reachability or a live process. |
| Observation snapshot and history | Bounded observations selected by the legacy receipt cursor. The v2 snapshot adds separately identified native evidence. |
| Coverage | Compact current project/namespace identity, receiver epoch, counters and source summaries; no aggregate fleet-health verdict. |
| Independent evidence | Single-project-mode GitHub/Desktop samples, ordered by their own evidence revision and binding epoch; unavailable in shared mode. |
| SSE | Single-project invalidation hints followed by readback; shared mode supplies one frame. Receiver restart changes the epoch; `Last-Event-ID` does not replay notifications. |
| Optional MCP adapter | Read-only, client-owned stdio process over an explicit legacy/shared mode; retains the endpoint's identity and evidence semantics. |

Observation cursors and independent evidence revisions are not interchangeable. A browser replaying legacy observations can still show explicitly labeled current source evidence. An outer source state of `current` means temporal admission and receipt TTL passed; nested build outcomes can remain failed, partial or unavailable, and Desktop captures can remain stale or unknown. See the [observation model](observation-model.md), [v3 source contract](../design/evidence-sources-v3.md), and [MCP decision diagram](../design/mcp-architecture.md#evidence-interpretation).

## Responsibilities and trust boundaries

| Component | Owns | Does not establish |
| --- | --- | --- |
| OpenRig | Agent lifecycle, queue authority, native metadata. | A Sentinel source-to-seat join merely because names match. |
| Pinned exporter | Native-source cursor, retry, checkpoint, sampling and retained coverage. | Complete historical events or directed agent communication. |
| Receiver and SQLite | Supported-envelope validation, durable metadata, replay and receipt identity. | Source authentication from a digest or a local browser guard. |
| Optional source coordinator | Bounded, configured source acquisition and admission. | Workflow/release success from selected jobs; process liveness from a reported turn. |
| Read API and dashboard | Explicit scope, identity, unknown states, freshness and receipt history. | Source reachability from a successful local read. |
| MCP adapter | Typed, bounded reads of one explicitly bound receiver. | New collection, service control, automatic hook installation or an A2A endpoint. |
| Preparation CLI | Reviewable project declarations and explicitly applied isolated resources. | Agent launch or verified adoption merely because files were prepared. |

The receiver trusts the local OS account. Host, Origin and Fetch Metadata guards constrain browser access; **they are not authentication** and do not make remote exposure safe. The MCP adapter uses an explicitly configured loopback endpoint and expected project/namespace binding. Tool arguments cannot select an arbitrary URL, filesystem path or receiver. Its stdio transport is owned by its launching client. The [MCP architecture](../design/mcp-architecture.md) describes preflight/postflight identity checks and bounded failures.

## Identity and isolation

Single-project mode serves one project/namespace. Shared mode uses an explicit
registry of two through eight unique project/namespace bindings and separate
SQLite journals, with no inferred default namespace or automatic registration.
Use one exporter/checkpoint per journal and namespace; configuration and
exporter instance remain journal-bound. Immutable source identifiers require
authoritative bindings. Roster order, display names, a listening port and a
recent file are not identity or liveness evidence.

The [private identity receipt](../design/exporter-identity-receipts.md) supplies
a separate mapping candidate under producer custody; it requires corroborating
receiver history. [Offline binding epochs](../design/configuration-epochs.md)
preserve raw history and original replay interpretation while applying reviewed
mapping changes. Neither interface changes exporter checkpoint identity,
discovers a source or proves live activity.

OpenRig queue transitions are daemon-wide at the reviewed pin, even when the
exporter filters seats with `--rig`; that source route rejects rig/node filters.
A dedicated daemon may be needed for strict project isolation. The
[source coverage map](../reference/source-coverage.md) separates this path from
rig-bound inventory/native reads and identifies each retained field and missing
projection. The implemented local registry makes journal routing explicit;
it is not tenant authorization. Authenticated remote access, automatic
registration and full pilot qualification remain separate work.

## Agentic integrations and future boundaries

![Component responsibility map separating OpenRig authority, Sentinel observation and SSE, read-only MCP consumption, and future project-hook, UNH daemon, IPC and A2A integration contracts.](../../site/assets/diagrams/mcp-agent-boundaries.svg)

*Figure 3. The original MCP responsibility map, not observed agent traffic. Its future-hook/recovery labels predate the bounded additions below; the diagram is retained as the original design scope, not a current feature inventory. [Open full-size SVG](../../site/assets/diagrams/mcp-agent-boundaries.svg) · [Editable PlantUML](../diagrams/mcp/agent-boundaries.puml).*

| Mechanism | Architectural role | Current boundary |
| --- | --- | --- |
| Project-local harness hooks | Retain explicitly allowed lifecycle/tool-category metadata. | Optional Claude Code setup preserves existing hooks and owns separate bounded receipts. Native Codex hooks are unavailable; MCP installs and reads no hooks. |
| UNH daemon and service registry | Own reviewed service commands, dependencies, restart and continuity controls. | Sentinel's one-shot recovery reader inspects explicitly bound compatible state/receipts; no polling, receiver/UI registration, persistence or recovery control. |
| SSE | Notify a local UI that retained projections changed. | Bounded single-project invalidations; shared event snapshot only. No message history or orchestration channel. |
| IPC | Carry local workflow notifications under their own contract. | A documentation notification is not a committed Sentinel telemetry observation. |
| A2A | Coordinate peer agents through an explicit protocol. | No Sentinel A2A server is shipped here. Delivery is not acknowledgment, comprehension or task completion. |
| MCP stdio | Let an authorized model/harness client query retained Sentinel evidence. | Optional adapter with read tools and static contract resources; no write or session-control tools. |

The [local namespace slice](../design/namespace-vertical-slice.md),
[guided onboarding](../guides/guided-setup.md) and
[one-shot recovery guide](../guides/recovery-evidence.md) describe implemented
scope and remaining adoption checks. Full pilot acceptance, authenticated remote
access and automatic registration remain open. No published UNH release pin or
live recovery is established here. Redis, a broker, remote storage and a cold
archive are not part of the current SQLite implementation or these diagrams.

## Publication and adaptable diagrams

The Python package serves the local dashboard and API. GitHub Pages serves static marketing, guides, wiki and reference documents. It does not connect to a fleet. The Pages build excludes journals, checkpoints, private configuration, runtime dashboard pages and agent sessions.

Diagram sources live in `docs/diagrams/mcp/` and render locally through `tools/render_mcp_diagrams.sh`. They reuse PlantUML and Graphviz, the existing [Sentinel brand palette](../brand/style-guide.md), and a shared local theme. Sequence, activity, state and class views use their corresponding UML notation; the component maps use simple responsibility boundaries inspired by C4, not a claim of formal C4 conformance. No remote diagram service, JavaScript renderer, external font or screenshot is required.

Text equivalents and captions accompany each image. Full-size SVG and editable-source links support zooming, review and adaptation. The [MCP architecture](../design/mcp-architecture.md#diagram-maintenance-and-verification) records rendering and verification expectations. A source file or a local render is not proof that GitHub Pages has deployed it.


## Project setup and independent hooks

The [guided initializer](../guides/guided-setup.md) shares one preview/apply/verify
engine across CLI, optional Textual TUI and a setup skill. It creates local
configuration and optionally merges Claude Code command hooks while preserving
existing project hooks and permission controls. OpenRig continues to own native
agent activity hooks and lifecycle.

Independent events enter a separate bounded SQLite hook buffer through a
metadata-only runner, then become available through `sentinel-project hooks` or
the explicitly enabled `/api/v3/hooks` read. This source has its own identity and
limits; it does not enter the OpenRig OTLP intake, advance the native journal
cursor, create fleet nodes or emit SSE invalidations. Read its
[contract](../../contracts/hook-evidence.schema.json) and the illustrated
[OpenRig foundation](../guides/openrig-foundation.md).
