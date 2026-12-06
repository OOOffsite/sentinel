# Bounded task and finite-history evidence

The additive `sentinel.task-evidence/1` contract records a project-configured
queue-root projection independently of the legacy observation schemas. Its
configuration and snapshot contracts are also version 1. The implementation is
in `exporter/task-evidence.mjs` and `tools/task_evidence.py`.

The **published 0.8.1a0 alpha** integrates this domain into the existing
exporter cadence, receiver transaction, scoped API/MCP reads and work UI. See
[integration operations](../guides/openrig-gap-operations.md) for explicit setup
and the [release record](../guides/release-0.8.1a0.md) for qualification limits.

The source boundary is OpenRig 0.7.21, inspected at commit
`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`. The exporter transport verification
uses the exact `openrig-telemetry` module with SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.

## Authoritative observations

The collector uses only these public metadata routes:

- `/api/health-summary/version` and `/api/rigs` bracket each bounded attempt.
- `/api/queue/list?compact=1&limit=...` supplies queue identity, state,
  destination owner, timestamps and `handedOffFrom` relationships.
- `/api/telemetry/v1/events?rigId=...` supplies rig-scoped finite event rows.
- `/api/rigs/{rigId}/nodes` and `/api/telemetry/v1/nodes/{nodeId}/tenures`
  supply the declared rig's finite tenure rows.
- `/api/telemetry/v1/queue-transitions?qitemId=...` supplies transitions for
  admitted queue identities, including source custody provenance and closure
  metadata. A closure target is retained only when also admitted.

Explicit root IDs and observed `handedOffFrom` chains establish membership.
The relation means a queue handoff successor; it is not a generic subtask edge.
Multiple roots remain separate. Cycles, absent parents, depth and row limits,
unproven membership, source errors and changed boot/version/rig identity remain
visible as bounded or unavailable evidence. Addresses and node/generation IDs
are pseudonymized with the pinned exporter's existing keyed helper.

Compact queue rows omit `evidenceRef`. Full queue reads contain private bodies,
so the collector does not use them. Every task reports
`unsupported_by_compact_source` for proof availability. No acceptance status,
message edge, general parent-child hierarchy or complete history is inferred.
The bounded newest queue window can omit even a configured root; that attempt
reports `root_missing`, rather than retaining an old membership claim. Upstream
would need a metadata-only task/root traversal and proof-availability API to
close those remaining source limitations.

## Persistence and integration

Select `serve --task-config PATH`, or inline `task_config` in a registry 1.1
entry. The native wrapper requires matching `--task-config PATH` and private
`--task-state PATH` together, an established upstream checkpoint and matching
single-rig logs/seat sampling. It invokes the task pass in the original
cadence, after pending replay; it creates no second exporter.

Single-project `/api/v4/tasks` and `/api/v4/task-history` have corresponding
`/api/v4/namespaces/ID/...` routes. Snapshot `at` and history `after` refer to
task revisions, not ordinary journal sequences. The local `sentinel_tasks`
MCP tool and scoped work UI read this same domain. The remote gateway/MCP use
separate project-task schemas that remove rig events and tenures.

`split_task_logs(envelope, config)` validates and removes the additive scope
before ordinary ingestion. `TaskStore.ingest(payload, _connection=c,
_received_ns=received)` joins an already active SQLite transaction and leaves
its commit, rollback and lifetime with the caller. The connection's stored
scope must match. Without `_connection`, ingestion owns its transaction.
`snapshot()`, `snapshot(revision)`, `history(after, limit)` and `counters()`
provide current qualification and bounded historical replay.

A changed task configuration requires a new explicitly bound journal; existing
data cannot silently acquire new roots or a new project identity. Boot
retirement, timestamp regression, future clocks, TTL expiry and newer failures
are qualified independently. A newer unavailable sample never revives an older
successful projection.

Finite pages are bounded by configured page budgets and resume private opaque
cursors. A domain failure restores that domain's cursors. `exportTasksOnce`
returns `next_state` only after a zero-rejection, zero-drop exported receipt;
the wrapper persists it through `cursorState.commit` after its batch succeeds.
The cursor sidecar requires a private same-owner directory/file, source/scope/
instance/salt binding, compare-and-swap and atomic replacement.

`metric_details` separately preserves the pinned queue-duration histogram's
count, sum, bucket counts, explicit bounds, units and cumulative interval, and
failure category dimensions. These aggregates remain `source_global`; callers
must not disclose them through project-only authorization.

## Verification scope

`tests/test_task_evidence.py` exercises schema validation, privacy and binding,
membership, replay, clocks, boot changes, restart, atomic rollback and metric
detail preservation. `tests/test_task_exporter.mjs` exercises bounded collection,
partial/error behavior, finite cursor recovery, receipt rejection, sidecar
guards and transport through the exact pinned exporter against isolated local
HTTP fixtures. This is implementation and fixture verification; it does not
establish live daemon activation or consumer rollout.
