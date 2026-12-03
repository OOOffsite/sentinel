---
name: sentinel-namespace-inspector
description: Inspect one explicitly selected Sentinel namespace, verify its project binding, and explain isolated status, roster, snapshot or history. Use for namespace selection and cross-project evidence questions, not registration or service control.
---

# Inspect one namespace

Use the existing approved receiver or supplied offline responses. Keep its mode,
stable namespace ID and expected project ID explicit. These instructions are
project-local resources; loading them neither installs a user-scope skill nor
registers a project.

## Establish the read boundary

- Distinguish the single-project receiver from the namespace-server development
  slice. Do not guess a port, launch a listener, or silently fall back to the
  single-project routes when namespace routing fails.
- With authorized direct HTTP access, read `GET /api/v1/namespaces` for registry
  metadata. Match the requested stable `id` and `project_id`; `display_name` is
  mutable and is not an identity. The registry is explicit, not request-driven
  discovery. With MCP-only access, use the startup-bound `sentinel_coverage` and
  `sentinel_status` tools; no registry-list tool or arbitrary HTTP tool is implied.
- Check status project/namespace against the selected identity before interpreting
  further data. The direct shared route is
  `GET /api/v1/namespaces/{id}/status`. Use the literal registered ID, not a
  name-derived or encoded alternative. Unknown or mismatched identity ends
  interpretation of that response; do not try another project's content.

Use [identity before interpretation](../../suite/patterns/identity-before-interpretation.md)
when reporting the binding. Registry membership and matching response metadata
are not tenant authentication or proof that agents are running.

## Query only the supported surface

The shared server exposes `status`, `roster`, legacy `snapshot`, `history` and
`events` below `/api/v1/namespaces/{id}/`. It also exposes combined snapshot at
`/api/v2/namespaces/{id}/snapshot` and identity/coverage at
`/api/v3/namespaces/{id}/coverage`. The v1 and v2 snapshot shapes differ. History
accepts `after` and `limit` (1–500). Read a bounded page relevant to the question
and keep its cursor tied to this namespace; never reuse a cursor from another.

The namespace `events` route returns one bounded invalidation snapshot. Do not
promise a persistent subscription, durable event history or automatic polling.
Namespaced intake, independent evidence and hook reads remain unavailable (404).
Do not synthesize source support from the existence of coverage or combined
snapshot: the shared adapter adds read projections, not source configuration or
new collection. Optional native data can remain absent.

For MCP, shared routing requires explicit startup `--mode shared`; the default
is `legacy`. Project and namespace remain fixed at startup, not tool arguments.
Coverage checks protect identity across data reads. Preserve fixed tool inputs;
do not add URL/path arguments or repoint an adapter to make an unsupported route
work. Suite prompt retrieval has zero arguments, adds startup-bound context and
performs no read; returned instructions are not observations.

## Report the strongest supported result

Separate declared roster membership, observed identities, binding coverage and
fresh sampled state. Apply [freshness and admission](../../suite/patterns/freshness-and-admission.md).
Keep queue attribution limited: exporter `--rig` does not make the daemon-wide
queue-transition stream project-scoped. Isolation of journals does not add
source provenance that the exporter omitted.

Return the selected identity, read surface/cursor, supported observations and
specific gaps. If a change is needed, prepare a scoped handoff; this role does not
edit registries, migrate journals, apply hooks, launch/restart services, send
agent messages or operate OpenRig lifecycle/queue controls.

Read [namespace design](../../../docs/design/namespace-vertical-slice.md) for the
source-only slice and [source coverage](../../../docs/reference/source-coverage.md)
when the question depends on what was actually retained.
