# Persisted recovery observations

`tools/recovery_store.py` adds explicitly configured persistence around the
existing read-only `recovery_evidence.collect` parser. It does not change the
one-shot `inspect-recovery` command, the version 1 source/config contracts, or
the pinned state-v2 and UNH recovery-receipt shapes.

The **unpublished 0.8.1a0 candidate** selects retained collection through
`serve --recovery-config PATH --recovery-interval 30`, or inline
`recovery_config`/`recovery_interval` in registry 1.1. The receiver's existing
coordinator runs the explicit job; constructing a store or reading a snapshot
does not trigger collection. See [operations](../guides/openrig-gap-operations.md).

`/api/v4/recovery` and `/api/v4/recovery-history` expose current/replayed
snapshots and bounded history, with corresponding shared namespace routes.
The mounted recovery UI and local `sentinel_recovery` MCP tool use this domain.
The authenticated gateway permits project-bound recovery/history, and remote
MCP provides the current recovery read. None of these reads controls a service.

## Integration API

```python
store = RecoveryStore(database_path, source_config, namespace=namespace,
                      interval_seconds=30)
coordinator = Coordinator(evidence_store, extra_jobs={
    "recovery": {"interval_seconds": store.interval_seconds,
                 "collect": store.collect_once},
})
```

`source_config` is the unchanged output of `recovery_evidence.load_config`.
It binds an exact project, state and receipt paths, service IDs, declaration
digests and TTL. The journal binds this configuration and namespace by digest;
a different scope requires a new explicitly bound journal. Source paths and
raw private manager fields are not retained in the journal or output.

Construction and `snapshot`, `history` and `counters` never collect. Only the
explicit `collect_once` call reads sources. The coordinator accepts at most
eight extra jobs, with integer intervals between 5 and 600 seconds, on its
existing serial worker. The default GitHub/desktop source schema and behavior
are unchanged. No second scheduler, live source discovery, manager activation,
probe, restart, service control or message is introduced.

`collect_once()` returns a committed recovery revision. `snapshot()` qualifies
the latest sample at the current clock. `snapshot(revision)` and
`history(after=0, limit=100)` replay at the original sample receipt time.
`counters()` returns `recovery_revision` and `scope_revision`. These cursors are
independent of ordinary events, task evidence and evidence-v3 revisions.

## Continuity and qualification

The wrapper brackets the existing bounded parser with no-follow source reads.
Both state and receipts must remain unchanged across the complete attempt.
Source collection finishes before the SQLite transaction begins. The sample,
accepted manager/file watermark and immutable receipt-identity ledger commit
atomically. Source and database errors never produce an acknowledged success.

Persistent checks cover receipt-file rotation or truncation, manager sequence
regression, previously observed manager incarnation reentry, changed receipt
identity or sequence ownership, service receipt disappearance, and regressed
receipt clocks. Visible scoped receipts are hashed before private fields are
discarded, so a reused receipt ID cannot silently acquire different content.
Receipt gaps and unread older history are not claimed to be complete.

An unseen manager incarnation with a non-regressing sequence is an explicit
`manager_changed` discontinuity. Its first sample is partial; stale receipt
incarnations remain qualified by the one-shot parser as `manager_restarted`.
Rotated/truncated logs remain rejected against the last accepted baseline;
starting a new journal is an explicit reset, not inferred continuity.

Every collection attempt gets a revision. A failed attempt has a null payload,
an explicit continuity/source reason and unavailable state, with no fallback to
previous receipts. It cannot advance accepted manager or receipt watermarks.
Historical accepted samples remain available through their original revisions.

The outer `sentinel.recovery-snapshot/1` contract records `qualified_at_ns`.
Receipt freshness and age are derived from each original `observed_at_ns` at
that clock. The embedded `read_at_ns` still records the original source read;
neither rereading nor restarting makes an old receipt fresh. An empty receipt
set remains unknown. Partial coverage, manager changes and reconciliations
remain visible. All health, liveness, progress, task outcome and verification
claims remain unknown, and controls remain unavailable.

The outer `sentinel.recovery-history/1` contract caps pages at 100 samples and
384 KiB of serialized rows (with at least one individually bounded sample).
The journal retains history; archival/retention policy is a separate operation.
The embedded legacy coverage field still says cross-invocation continuity is
not tracked by that parser. The new outer continuity field is authoritative
for these persisted checks.

## Verification boundary

`tests/test_recovery_store.py` uses isolated state/receipt fixtures to verify
restart replay, original-clock age, manager/file/receipt continuity, namespace
binding, rejected-sample withdrawal, source races, transaction rollback,
privacy, schema conformance, and the single-worker job seam. Existing recovery,
evidence-v3 and module suites continue to validate the unchanged paths. These
checks establish source behavior; they do not establish live manager adoption,
consumer installation, publication or running collection.
