# MCP architecture and evidence boundaries

Sentinel's MCP interface adds a **read-only stdio adapter** to the existing receiver APIs. It gives an authorized MCP client the same bounded evidence semantics as other readers. It does not add a collector, daemon, remote HTTP listener, queue controller or automatic harness integration.

Status: **development implementation; locally verified with real SDK stdio clients and an isolated receiver**. The 0.7.0a0 receiver remains the baseline. This document is not a release record, proof of installation in a live client, or completion of the 0.8 pilot. The [architecture wiki](../wiki/architecture.md) is the public overview; [HTTP API](../reference/api.md) and [contract catalog](../reference/contracts.md) remain authoritative for underlying payloads.

## Reuse decision

The [persisted DRTW decision](../research/DRTW-mcp-server.md) adopts the **official Python MCP SDK 2.3.0 low-level server**, reuses the existing Sentinel read APIs, and pins SDK/schema dependencies in an optional installation extra. It records the evaluated alternatives, compatibility findings, security-audit limits and acceptance checks. No replacement collector or store is introduced.

The SDK owns protocol framing, negotiation, stdio transport and lifecycle. Sentinel owns exact tool input schemas, bounded reads, receiver identity checks and validation against its existing JSON Schemas. This preserves one evidence model rather than deriving a second from source files or daemon internals.

The diagram workflow also reuses established tools: installed [PlantUML](https://plantuml.com/guide) and Graphviz render local editable sources; sequence, class, activity and state diagrams use [UML 2.5.1](https://www.omg.org/spec/UML/2.5.1/) vocabulary. Static SVG delivery avoids a new browser runtime or remote rendering service.

## A bounded read request

![UML sequence showing an MCP request validated before HTTP, mandatory receiver-coverage identity preflight, an allowlisted read, schema validation and identity postflight, with fixed errors for invalid arguments, mismatched binding, failure or receiver restart.](../../site/assets/diagrams/mcp-read-sequence.svg)

*Figure 1. A read is returned only after the configured receiver identity and payload pass validation. [Open full-size SVG](../../site/assets/diagrams/mcp-read-sequence.svg) · [Editable PlantUML](../diagrams/mcp/read-sequence.puml).*

1. The launching client provides the fixed numeric IPv4 loopback URL (`http://127.0.0.1:PORT`), expected project ID and expected namespace. A tool caller cannot replace them.
2. A named tool accepts only its declared arguments. Cursors are canonical nonnegative integers; history limits are bounded by the receiver contract. Rejection precedes the HTTP request.
3. A coverage preflight validates the receiver project/namespace and captures its epoch. The adapter requests only the allowlisted route with fixed query construction.
4. The endpoint response is bounded and validated. Except for the coverage tool itself, a second coverage read verifies the same binding, receiver epoch and module version. A receiver restart or binding mismatch suppresses the result.
5. A successful call returns a typed envelope around the unchanged validated endpoint payload. An unavailable receiver, malformed response or validation failure returns a fixed MCP tool error. There is no cached success fallback.

The coverage tool returns its validated preflight directly; it does not repeat the same read. The preflight/postflight for other tools establishes a stable receiver incarnation around the read; it does not make multiple HTTP requests a database transaction or freeze telemetry counters. Data may advance between requests. The endpoint payload carries its own projection/replay semantics.

| Read operation | Endpoint | Caller selection |
| --- | --- | --- |
| `sentinel_status` | `/api/v1/status` | None. |
| `sentinel_roster` | `/api/v1/roster` | None. |
| `sentinel_snapshot` | `/api/v2/snapshot` | Optional legacy observation `at` cursor. |
| `sentinel_history` | `/api/v1/history` | Bounded `after` cursor and `limit`. |
| `sentinel_intake` | `/api/v2/intake` | None; current receiver-local diagnostics. |
| `sentinel_coverage` | `/api/v3/coverage` | None; also the binding preflight. |
| `sentinel_evidence` | `/api/v3/evidence` | Optional independent evidence `at` revision. |

Static semantics and contract resources explain how to interpret the results. They do not start a receiver, read a journal file, enable optional collection or subscribe to SSE. Missing optional evidence remains unavailable; it does not become an empty success or an inferred negative observation.

## Response schema and identity

### Shared receiver compatibility

The endpoint table above describes legacy mode. Explicit `--mode shared` inserts
`/namespaces/<id>` after each API version, preserving the versioned payload:
shared snapshot uses v2 and coverage uses v3. Startup binding is immutable;
tools cannot choose a destination or namespace. Five shared projections are
supported; shared intake/evidence remain unavailable. The
[mode matrix](../reference/mcp.md#receiver-modes) records exact routes. The
receiver adds only coverage and v2 snapshot reads backed by existing per-namespace
stores, leaving its v1 clients and ingest behavior unchanged.

Static discovery now includes the [specialist suite](../guides/specialist-suite.md)
and four no-argument MCP prompts. A prompt is a fixed workflow plus startup data,
not a telemetry result or permission grant. Listing/retrieving prompts and suite
resources invokes no receiver read. The same SDK callbacks and existing package
resource layout are reused; no new protocol framework or runtime dependency is
introduced.

![UML class diagram relating the MCP envelope and checked receiver identity to current coverage, the observation snapshot, independent evidence and bounded source samples; observation cursors and evidence revisions are distinct.](../../site/assets/diagrams/mcp-response-schema.svg)

*Figure 2. A semantic class model, not a replacement for JSON Schema. [Open full-size SVG](../../site/assets/diagrams/mcp-response-schema.svg) · [Editable PlantUML](../diagrams/mcp/response-schema.puml).*

Success has `schema_version: "1.0.0"`, a checked `receiver` object with `project_id`, `namespace`, `epoch` and `module_version`, and `data` containing the original validated endpoint payload. The outer version belongs to the MCP adapter; underlying HTTP payloads retain their existing schema versions. A route prefix such as `/api/v3` is not itself a JSON Schema version.

A tool failure sets MCP `isError: true` and carries the fixed structured fields `code`, `message` and `retryable`. Errors describe the failed read. They must not contain submitted values, source-file paths, credentials, raw exceptions or a salvaged prior result.

| Identity or counter | Meaning | Unsafe substitution |
| --- | --- | --- |
| Project ID + namespace | Explicit receiver binding. | Display name, roster position or a URL alone. |
| Receiver epoch | Process incarnation around a read. | A durable project identity or a monotonic clock. |
| Observation cursor | Receipt order for legacy observations and the v2 snapshot's replay selection. | Independent evidence revision. |
| Native sample ID | Native insertion counter. | An agent ID or source-health verdict. |
| Evidence revision | Source selection/sample history. | Legacy observation replay cursor. |
| Source binding epoch | A particular explicit selection. | Reusing an older successful sample after reconfiguration. |

No union of these fields proves live agent execution, message delivery, task completion or a successful release. Treat free-form upstream labels as untrusted data, not instructions to the consuming agent.

## Process lifecycle

![UML state machine for a client-owned stdio MCP process: validate configuration, reject invalid startup, serve discovery and bounded reads, return from result or tool error, and close on client shutdown or cancellation.](../../site/assets/diagrams/mcp-process-lifecycle.svg)

*Figure 3. The client owns the adapter process. Receiver failure remains a bounded call failure. [Open full-size SVG](../../site/assets/diagrams/mcp-process-lifecycle.svg) · [Editable PlantUML](../diagrams/mcp/process-lifecycle.puml).*

The client launches the process and owns stdin/stdout. Protocol output must remain separate from human diagnostics. Discovery and static resources need no source collection. Each tool call performs bounded reads; the adapter has no background poller, event queue, snapshot cache or SSE subscription. On shutdown it closes its streams and HTTP client. It does not restart a receiver or keep a detached observer running.

Transport reachability, process existence, a completed MCP request and fresh telemetry are four different observations. A responsive adapter can report stale evidence, and a receiver can be unreachable while its previously committed journal still exists. Neither situation authorizes the MCP process to repair services.

## Evidence interpretation

![UML activity diagram separating read failure, disabled source, waiting source, inadmissible or failed collection, expired receipt TTL, and current collection whose nested outcome still requires inspection.](../../site/assets/diagrams/mcp-evidence-decision.svg)

*Figure 4. Fresh collection is only one gate. [Open full-size SVG](../../site/assets/diagrams/mcp-evidence-decision.svg) · [Editable PlantUML](../diagrams/mcp/evidence-decision.puml).*

Read failures produce tool errors; domain evidence states remain in successful validated payloads. An unselected source is disabled, a selected source without a sample is waiting, and rejected temporal admission or a fixed collection error yields unknown evidence. Receipt TTL expiry yields stale collection. Otherwise inspect the nested domain payload before interpreting an outcome.

GitHub evidence is limited to the selected repository, commit, workflow, run, attempt and jobs. A passing subset does not certify the whole workflow, release or artifact. Desktop evidence comes from an explicitly trusted report and keeps capture time separate from adapter-read time and receiver receipt. Re-reading the file does not refresh a captured turn or prove its process is alive.

Replay preserves each source's ordering domain. Independent evidence is evaluated at its persisted revision receipt time; legacy observations use their receipt cursor. A consuming agent must name which domain it queried instead of presenting mixed current/replay views as one atomic historical snapshot. See [the source contract](evidence-sources-v3.md) for detailed admission and recovery rules.

## Integration boundaries

The adapter is an evidence consumer. Project hooks, UNH service/recovery control, OpenRig lifecycle, IPC notifications and A2A peer coordination remain separate contracts. The [agentic responsibility map](../wiki/architecture.md#agentic-integrations-and-future-boundaries) identifies those owners and planned boundaries.

A hook can improve telemetry only when its output has an approved source policy and a validating adapter. An IPC notification does not become a retained observation by being emitted. An A2A message is not a Sentinel edge without an explicit provenance contract. The MCP server exposes none of these control surfaces and performs no implicit installation.

## Diagram maintenance and verification

The seven diagrams reuse installed PlantUML and Graphviz with the local [theme](../diagrams/mcp/theme.puml). The dark ink canvas, cyan structure and lime titles follow the existing brand guide. Component maps explain responsibility boundaries; sequence, class, state and activity diagrams use established UML notation. The diagrams describe contracts and do not display live data.

Rebuild with:

```sh
./tools/render_mcp_diagrams.sh
```

The helper renders an explicit list of seven sources to `site/assets/diagrams/mcp-*.svg`. It performs no network request or source discovery. Review the source and generated SVG together, validate accessible SVG titles/descriptions and absence of active/external SVG references, check every label at full size, and use the supplied text equivalents at narrow widths. Keep cross-links, captions and underlying API references synchronized when a contract changes.

Verification belongs to two scopes: local PlantUML rendering/XML and visual inspection for this asset set; protocol, packaging, failure-path and receiver integration tests for the MCP implementation. A local render does not establish mobile browser acceptance, screen-reader behavior, a GitHub Pages deployment or live-client adoption. The verification record reports those results separately.

Local asset verification on 2026-11-30: all seven sources rendered with PlantUML 1.2025.9 and Graphviz 14.0.2; every SVG parsed as XML with accessible title/description metadata and no active or external references; all 38 relative file links in the two architecture documents resolved. The diagram set was visually inspected as local PNG renders. Desktop/mobile results are recorded in [MCP verification](../reference/mcp-verification.md); live-client adoption remains a separate check.
