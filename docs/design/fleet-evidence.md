# Fleet graph, resource catalogs and native handoff

This additive observation domain implements the passive source portions of
OI-03/OI-06 in the **unpublished 0.8.1a0 candidate**: rig/pod/seat hierarchy,
topology metadata, context summary, explicitly admitted resource catalogs and
safe navigation to their native UI. It preserves
the existing Sentinel and upstream schemas. It does not establish a live
deployment, project-exclusive rig, resource application or mission acceptance.

## Reviewed source and passive read boundary

The inspected OpenRig source is **0.7.21**, immutable commit
[`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`](https://github.com/mvschwarz/openrig/tree/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc).
The companion imports the external exporter already pinned by the original
wrapper: SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
No source files, global harness configuration, live session or checkpoint are
modified. Collection runs as another optional pass in that same existing
exporter process and cadence.

The collector reads only:

| Route | Admitted observation |
|---|---|
| `GET /api/health-summary/version` | Exact supported source version |
| `GET /api/rigs` | Exact immutable rig ID/name pairing |
| `GET /api/telemetry/v1/events?start=latest&rigId=ID` | Source host and boot boundary |
| `GET /api/rigs/ID/graph` | Allowlisted graph metadata; no `full` query |
| `GET /api/skills/library` | Only configured skill IDs; no file reads |
| `GET /api/plugins` | Only configured plugin IDs; no `cwd` query |

The default graph route avoids the per-node fallback capture selected by
`?full=true`. Its response nevertheless contains bindings, resume tokens,
advisors, freeform held/error reasons and current work body excerpts. The
projection drops those fields, graph layout coordinates, private paths, terminal
flags and source activity joins. It retains reviewed identity/hierarchy,
role/runtime/model/effort/spec/profile labels, explicit lifecycle/orientation
metadata, attention flags and context counters.

Source version, boot, host and exact rig ID/name are verified before and after
the domain reads. The original established checkpoint's instance, salt, scope
and source identity must remain unchanged. A boundary change invalidates all
selected domains; an individual graph/catalog failure invalidates that domain
without presenting its prior rows as current. Responses are limited to 512 KiB,
requests to 500 ms without retries, and each collection attempt to 2 seconds.
Known failure reasons are emitted; raw exception strings never are.

`/spec-library` is intentionally not collected: its GET refreshes workflow
cache/events at this pin. The fixed native `/specs` handoff is available when
the current graph and explicitly configured native origin qualify.

Primary source: [graph projection](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/graph-projection.ts),
[rig graph route](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/rigs.ts#L273),
[skill library](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/skills.ts#L76),
[plugin catalog](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/plugins.ts#L110).

## Explicit configuration and contracts

The closed [fleet config](../../contracts/fleet-config.schema.json) binds:

```json
{
  "schema_version": "sentinel.fleet-config/1",
  "project_id": "example-project",
  "namespace": "example-project",
  "instance_id": "REVIEWED-EXISTING-EXPORTER-INSTANCE",
  "rig_id": "REVIEWED-IMMUTABLE-RIG-ID",
  "rig_name": "reviewed-rig-name",
  "native_origin": "https://reviewed-native.example",
  "skill_ids": ["openrig-managed:core/openrig-user"],
  "plugin_ids": ["openrig-core"],
  "ttl_seconds": 60,
  "max_nodes": 128,
  "max_edges": 512,
  "max_catalog": 256
}
```

This is a review template, not a usable runtime configuration. `native_origin`
may be `null` to disable handoffs. When present it is an exact HTTPS origin or
an HTTP loopback origin, with no credentials, path, query or fragment. Each
catalog is disabled when its ID allowlist is empty. The configured maximum
bounds both its admitted rows and its whole source response; over-limit source
arrays fail closed rather than silently claiming complete coverage. Missing
approved resources produce a partial domain with `missing_ids`.

Skill entries retain only admitted ID, name, source category and file count.
Plugin entries retain only admitted ID, name/version/source, declared runtimes,
skill count and `manifest_mtime_ns`. Manifest mtime is not load time or use.
Catalog discovery proves neither installation into a particular seat nor
application, invocation or current runtime support. Rig-cwd plugin IDs and
path-bearing provenance labels are not admitted.

The new scope is `sentinel.openrig.fleet`, version `1`. Each OTLP log envelope
contains one `sentinel.fleet.snapshot` record and one
`sentinel.fleet.payload` JSON attribute. Resources must match the configured
namespace, source instance and exporter service. The payload contract is
[`sentinel.fleet-evidence/1`](../../contracts/fleet-evidence.schema.json).
Its canonical config digest is shared by JavaScript and Python.

Graph nodes have unique source IDs and logical seat identities. A seat may
reference only a present pod group with matching pod ID/namespace. Edges may
reference only present seats. Edges carry `edge_semantics: declared_topology`;
they never imply message traffic, task assignment or accepted custody.

Context `context_fresh` is the source's own flag. There is no context source
timestamp in the pinned graph response, so `context_source_ns` is always null.
The sample's `observed_ns` is the collector's read time, not the time the context
or session state changed. The renderer explicitly labels context age unknown.

## Receiver integration interface

The receiver selects this domain with `serve --fleet-config PATH`, or inline
`fleet_config` in a registry 1.1 entry. Current and historical reads are
`/api/v4/fleet` and `/api/v4/fleet-history`, with equivalent shared namespace
routes. The local `sentinel_fleet` MCP tool and mounted fleet table use the same
snapshots. The wrapper accepts the matching `--fleet-config` in its existing
sampling process. See [operations](../guides/openrig-gap-operations.md).

`tools/fleet_evidence.py` provides:

- `validate_config(value, project_id=None)` and `validate_payload(value, config)`.
- `split_fleet_logs(envelope, config) -> (ordinary_envelope, fleet_payloads)`.
- `FleetStore(path, config, now_ns=...)` with `ingest`, `counters`, `snapshot`
  and bounded `history`.

The owning receiver must reject fleet scopes when no fleet config is bound.
Split/validate all optional scopes before starting the existing ingestion
transaction. `FleetStore.ingest(payload, _connection=connection,
_received_ns=receipt_ns)` joins that already-open transaction; it does not commit
or close the caller's connection. A downstream failure must roll back the
ordinary observation and every evidence domain together. Standalone ingestion
also works, but its success does not acknowledge a multi-domain batch.

The journal has its own `fleet_revision`, immutable config binding, dedupe
identity and boot high-water marks. It rejects a changed config on an existing
journal. Snapshots distinguish future clocks, clock regression, boot changes,
retired boots and unsupported source versions. A newer unavailable observation
supersedes old successful data. History pagination is 1–100 rows, at most
512 KiB of retained payloads, with explicit `next_after`/`has_more`.

The snapshot contract is
[`sentinel.fleet-snapshot/1`](../../contracts/fleet-snapshot.schema.json);
history uses [`sentinel.fleet-history/1`](../../contracts/fleet-history.schema.json).
Snapshots include `ttl_seconds` and `replay`. Historical snapshots qualify at
receipt time for reproducible replay; that does not make their IDs eligible for
current native navigation.

**Remote fleet reads require the separate daemon-wide namespace grant.**
Explicit rig ID/name and resource admission do not prove project-exclusive rig
membership. Do not add these raw endpoints to project-only gateway or remote
MCP allowlists. Local stdio/backend access remains under its existing custody.

## Exporter and renderer integration interface

`exporter/fleet-evidence.mjs` exports `fleetConfig(raw) -> {value, digest}`,
`collectFleet(upstream, config, checkpoint, declared)` and
`exportFleetOnce(upstream, config, declared)`. The owning wrapper invokes the
last function only in its existing seat sampling cadence, after original
pending-batch replay is clear and with matching single-rig logs configuration.
The companion never calls a checkpoint write API or creates a second exporter.
Publication failure preserves original source/checkpoint custody.

Mount `renderFleet(element, snapshot, {nowMs})` from
`web/assets/fleet-view.js` into the existing UI. It builds accessible, safe-text
tables for hierarchy, declared edges, context and admitted catalogs. It does not
fetch sources, create services or add commands. The host owns refresh/re-render
cadence and must re-render as time advances so expired handoffs disappear.

`nativeLink(snapshot, kind, id, nowMs=Date.now())` constructs only:

| Kind | Fixed route and identity |
|---|---|
| `rig` | `/topology/rig/RIG_ID`, matching payload rig ID |
| `pod` | `/topology/pod/RIG_ID/POD_NAMESPACE`, selected graph node ID |
| `seat` | `/topology/seat/RIG_ID/LOGICAL_ID`, selected graph node ID |
| `specs` | `/specs`, an explicit native handoff |

Every segment is encoded and all URLs stay on the configured native origin.
Missing, ambiguous, stale, expired, future or replayed graph IDs produce no
link. The UI never adopts URLs from source data. These anchors open the native
observation surface; opening is not execution, applied configuration, accepted
work or a bypass of the native application's authentication/controls.

## Qualification evidence

The additive test files cover:

- `tests/test_fleet_exporter.mjs`: metadata redaction, resource admission,
  graph lineage, source/rig/boot/checkpoint changes, domain failure and deadline;
  an actual byte-pinned exporter import against throwaway source/receiver HTTP
  servers confirms the new scope and unchanged checkpoint bytes.
- `tests/test_fleet_evidence.py`: closed schema/binding validation, JavaScript
  digest/projection parity, atomic rollback with the existing journal,
  independent revisions, partial/unavailable state, dedupe and replay clocks.
- `tests/test_fleet_view.mjs`: safe literal text, accessible tables, malformed
  source/URL rejection and blocked stale/replay/expired native links.

No tests contact a real OpenRig service or use real accounts. Receiver/wrapper/
UI mounting is implemented in the candidate; combined rendered-browser,
installed-wheel, publication and consumer adoption evidence remains in the
[release record](../guides/release-0.8.1a0.md). These fixtures do not claim that
deployment occurred.
