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

## Deliberate limits

The source-only MCP compatibility increment adds two bounded read routes using
the same per-namespace stores: `/api/v2/namespaces/<id>/snapshot` retains the
existing v2 wrapper, and `/api/v3/namespaces/<id>/coverage` supplies identity,
process epoch and counters for MCP pre/postflight checks. Existing v1 routes,
registry, ingest paths and journals are unchanged. Namespaced intake, independent
evidence configuration and hook reads are not added. The
[MCP mode reference](../reference/mcp.md#receiver-modes) records the supported
subset; no default namespace, fallback, collector or lifecycle action is added.

The subsequent transport correction adds
`/namespaces/<id>/v1/logs` and `/namespaces/<id>/v1/metrics`, preserving the
original ingest routes as aliases. This keeps the suffix required by the pinned
exporter's endpoint derivation. A synthetic two-journal check used the exact
pinned resource builder and HTTP sender for both signals and verified duplicate
suppression. Source sampling, live adoption and complete task scope remain open.

The shared page now mounts the existing rich dashboard for an explicitly selected
namespace. Its disposable read context clears prior selection, replay cursor,
comparison marks and filters when switching. Five-second polling reads committed
snapshots; it does not treat the one-shot SSE endpoint as a sustained stream.
Source coverage is checked separately every ten seconds. Shared intake and
independent source detail remain visibly unsupported. Browser checks with two
synthetic journals cover selection, keyboard switching and replay/reset; actual
producer collection and full pilot acceptance remain open.

This slice is loopback-only and has no authentication, remote/multi-user mode,
TLS/trusted-proxy support, automatic registration, OpenRig control,
archive tier, or project-local hook application. A UI selector is never an
authorization boundary; routing is enforced server-side. The initial event
endpoint supplies a bounded namespace-specific invalidation snapshot, not a
lossless event history.

No shared server may be launched for real projects until the fixture acceptance
tests pass and a separate reviewed service declaration names its exact command,
data directory, port, owner and rollback procedure.
