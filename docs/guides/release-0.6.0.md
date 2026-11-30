# Sentinel 0.6.0: asynchronous reporting repairs

This minor alpha release adds server-sent update notifications, receiver intake diagnostics, browser recovery and future-clock recovery. It preserves observation/configuration 1.1.0, simulation 1.0.0 and the native snapshot envelope. Public package versioning is separate from these data contracts.

## What changes

- Visible Follow mode refreshes on committed observation or native-sample changes. Four receiver stream slots are shared by tabs; refused, unavailable or silent streams fall back to polling. Age refreshes continue, and replay retains its selected cursor.
- `GET /api/v2/intake` reports bounded, process-local request outcome counts. The coverage panel shows current rejected requests and rejection types, including during replay. Counts include all local clients and duplicates; they do not prove producer delivery, inserted records or successful browser receipt.
- Failed reads show safe, fixed reasons. Browser timeouts and retries are bounded; missing startup assets return explicit failures and running receivers pin their asset bytes.
- User-activated HTML navigation and reload work under the narrow document-entry exception. API and asset request guards remain enforced; document responses separate opener windows.
- A metric ahead of its own receipt no longer permanently masks later correctly timed metrics. The latest inserted inadmissible row makes that field unknown until a newly inserted admissible row arrives. Exact duplicate retries do not clear it.

## Upgrade preflight

Install the reviewed wheel into a separate project environment. Back up SQLite consistently and retain the original configuration, exporter checkpoint and source instance. Consumer service owners select the cutover and verify their own browser, entry file, optional overlay and exporter afterward. Publication does not update a running process.

Check clock alignment before opening an existing journal. The new admission rule is `observed_ns <= received_ns`, with no allowance: even a slightly fast source clock remains unknown until a correctly timed sample arrives. On a consistent journal copy, count affected rows without converting uint64 strings to signed integers:

```sql
SELECT COUNT(*) FROM records
WHERE kind = 'metric' AND (
  LENGTH(observed_ns) > LENGTH(received_ns)
  OR (LENGTH(observed_ns) = LENGTH(received_ns) AND observed_ns > received_ns)
);
```

Determine whether exporter and receiver share a clock. A clean result from another consumer is not evidence for yours. Stored rows, history and cursors remain unchanged; snapshots containing previously admitted future-at-receipt samples intentionally differ. See the [clock decision and verification](../design/future-clock-recovery.md).

First open adds an index, admitted heads/winners and an insert trigger in one transaction. Reserve database, WAL and temporary-file space and allow startup backfill to finish. The existing projection marker remains version 1; the new admission marker is independently versioned. Interrupted migration rolls back. An older receiver can still open the journal, with its original clock behavior, while the additive trigger keeps new projections current.

## Verification and remaining work

The release process checks complete source and installed-wheel suites against the exact pinned exporter, independent wire/browser tests, migration and old-package compatibility, and an isolated real OpenRig source-to-browser path. Final run links and artifact digests belong in the [publication record](releasing.md) after publication; a prepared candidate is not a published artifact.

The [capability matrix](../design/async-capability-matrix.md) distinguishes implemented repairs from missing sources. GitHub Actions build evidence and a separate opt-in desktop evidence domain are follow-on integration work, outside this core repair release. Directed seat-to-seat edges, cross-pod traffic and accepted mission outcomes still require authoritative identity and semantics. This release does not infer them from transport receipts or synthetic data.

Scale measurements are bounded synthetic evidence, not sustained production capacity. Retention, remote authentication, complete native delivery guarantees and deployment-specific adoption remain separate concerns. Python 3.11+, OpenRig, Node.js 22/24 and the exact exporter pin remain the [documented requirements](../../README.md#requirements).
