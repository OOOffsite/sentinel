# Namespace vertical slice — 0.8.0a0

This design record scopes the first shared-server implementation checkpoint.
See the [0.8.0a0 release record](../guides/release-0.8.0a0.md) for qualification
and publication state. A design or package does not establish project adoption
or authorize a service transition.

## Decision

One local Sentinel process accepts a closed registry with two through eight
explicit namespaces. Every namespace has a stable identifier, a mutable display
name and an embedded, closed Sentinel configuration. Sentinel requires the
stable identifier to equal the configured exporter namespace and rejects
duplicate project bindings before it opens a journal or a listener.

Each namespace has its own SQLite journal beneath the server data directory.
The registry routes only an explicit namespace path to that journal; it has no
default namespace or request-driven project discovery. This makes records,
cursors, dedupe identities, exporter instance binding and restart recovery
independent by construction.

The registry schema is
[`namespace-registry.schema.json`](../../contracts/namespace-registry.schema.json).
[`two-project-registry.json`](../../examples/namespaces/two-project-registry.json)
is a fictional fixture with intentionally overlapping node identifiers to test
isolation. It is not a real project registration template.

## Acceptance mapping

| Requirement | 0.8.0a0 evidence |
| --- | --- |
| SA-01 — stable registered namespaces | Two fixture configurations, unique project bindings, display-name rename and restart tests. |
| SA-02 — accessible selector | The served namespace view presents `SENTINEL //`, a true monospace namespace selector, visible bottom-border/hover/focus treatment and keyboard/mobile tests. |
| SA-03 — request and stream isolation | Every data route names a namespace; missing, unknown, encoded or stale identifiers fail closed. Separate journals and adversarial A/B route, cursor and initial-SSE tests show no cross-namespace record projection. |

## Unreleased source parity increment

This heading preserves the development record's link anchor. The increment now
ships in the **published 0.8.1a0 alpha**. See the
[release record](../guides/release-0.8.1a0.md) for packaged qualification;
consumer adoption and real-source pilot acceptance remain separate.

Registry `1.0.0` remains accepted and closed. The additive
[`1.1.0` registry](../../contracts/namespace-registry-v1.1.schema.json) permits
`evidence_config` and `hook_directory` on each namespace. Both are explicit,
project-bound operator inputs, validated before journals open. Evidence uses the
existing GitHub and desktop coordinator, selection digests, TTLs, failure states
and independent revision journal. Each configured namespace gets one coordinator;
constructing a registry does not collect. Public discovery omits these private
configurations and filesystem paths. The
[fictional source registry](../../examples/namespaces/two-project-sources.json)
illustrates the shape; its placeholder paths are not initialized projects.

The existing native-aware `/api/v2/namespaces/<id>/snapshot` keeps native sample
and legacy observation identities separate. The new bounded reads are:

| Route | Scope and semantics |
| --- | --- |
| `/api/v2/namespaces/<id>/intake` | Completed, routed POST outcomes for that namespace in the current process epoch. |
| `/api/v3/namespaces/<id>/evidence` | Independently configured GitHub and desktop evidence; optional `at` selects its own revision. |
| `/api/v3/namespaces/<id>/hooks` | Current metadata receipts from an already initialized project-local hook directory; optional `limit` is 1–250. |
| `/api/v2/namespaces/<id>/events` | Sustained invalidation for observation/native counters. |
| `/api/v3/namespaces/<id>/events` | Sustained invalidation including independent evidence revision. |

Evidence and its v3 stream return 404 when no independent source is enabled.
Hooks return 404 without an explicit directory and fail closed if its project or
namespace binding changes. Hooks establish neither agent liveness nor acceptance;
they are current reads, not legacy-cursor replay. No new hook ingestion endpoint,
collector daemon or OpenRig control surface is introduced.

Streams rotate within five minutes, ping every five seconds, and carry the exact
namespace and process epoch. They have no replay queue or delivery guarantee;
clients re-read committed projections after invalidation or reconnection. The
original v1 one-frame event route stays unchanged. The shared server caps request
threads at 32, simultaneous streams at 16 overall and eight per namespace, and
socket reads/writes at ten seconds. Saturation returns 503; disconnected streams
release capacity. Every route uses the existing loopback Host/Origin guards.

The shared dashboard reuses the rich live components with a disposable read
context. A switch cancels reads/streams and clears selection, replay and marks;
late replies and notices cannot cross that context. It follows v2/v3 events with
two-second polling fallback, independent ten-second evidence/hook reads, explicit
source failure labels and current-source labels during legacy replay. Metadata
hooks have their own filter and inspector; they never populate native seat status.
MCP now reads intake, configured evidence and hooks through the same namespace
routes. The original seven tools remain; 0.8.1a0 adds `sentinel_hooks`,
`sentinel_tasks`, `sentinel_fleet` and `sentinel_recovery`, for eleven tools.

Qualification uses two synthetic namespaces and actual source coordinators with
fixture GitHub transport and bounded desktop files. Tests cover source-to-HTTP
and MCP reads, native ingestion, independent revisions, hooks, binding failures,
disabled sources, sustained changes, disconnects, saturation, request timeouts,
namespace switching and late responses. No real source was polled or service
activated. The [release record](../guides/release-0.8.1a0.md) records subsequent
browser, installed-wheel and publication checks. Installed consumer adoption and
real-source pilot acceptance remain separate from this fixture result.

## Operational limits

The exporter-compatible intake paths are `/namespaces/<id>/v1/logs` and
`/namespaces/<id>/v1/metrics`; the original ingest paths remain aliases. Namespace
routing isolates journals, but does not prove the upstream payload is project
scoped. Legacy queue, native health and outbox evidence may describe the daemon.
A remote authorization layer must exclude those domains for a project-only viewer;
the shared registry alone grants no tenant authorization.

The shared backend remains loopback-only, with no automatic registration or
project-local hook application. The original 0.8.0a0 slice had no archive tier;
0.8.1a0 adds a separately configured [local archive](../guides/tiered-archive.md),
without automatically migrating any journal. No real shared server may be
launched without the separate reviewed service declaration naming its command,
data directory, port, owner and rollback procedure.
