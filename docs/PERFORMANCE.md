# Journal query performance and migration

Large journals previously made status and snapshot requests scan accumulated history. Status combined `COUNT`, maximum sequence and maximum receipt time in one full scan; snapshots ranked every metric record and could sort every log. The receiver now maintains additive SQLite projections and reads the selected records by index.

The original optimization was developed in commit `ae6840295d3d6b3c5b168e0343a700dfc0690234` and shipped with **0.5.0**. Its measurements and semantics are preserved below as that release's baseline. The separate [0.6.0 clock-recovery measurement](#060-clock-recovery-measurement) records the cost of the new admitted projection; it does not replace or reuse the older benchmark results. Observation/configuration remains **1.1.0** and the original internal projection version remains **1**. Neither change implements retention or authorizes deployment.

## Stored projections

The first `Store` opening of a compatible journal creates these objects:

| Object | Purpose |
| --- | --- |
| `sentinel_state` | Actual stored record count, highest stored sequence, and lexical maximum receipt timestamp. |
| `sentinel_metric_heads` | Current winning record and first sequence for each node/name/label series. |
| `sentinel_metric_winners` | Historical record-high references, allowing indexed replay at a receipt cursor. |
| `sentinel_receipt_highs` | Receipt-time highpoints, preserving replay's original `MAX(received_ns)` behavior. |
| `record_log_seq` | Partial sequence index for the most recent 40 log records. |
| `sentinel_record_insert` | An `AFTER INSERT` trigger that maintains all projections in the inserting transaction. |

Status reads one summary row. Live snapshots read series heads; replay seeks the latest eligible historical winner for each known series. Recent logs explicitly use the partial log index, avoiding a planner choice that otherwise scans and sorts all logs. Snapshot queries use one explicit read transaction so concurrent ingestion cannot leak data beyond the captured high watermark.

The original `records` rows are neither rewritten nor deleted. Source timestamps remain decimal uint64 strings ordered by length, then text, then sequence; there is no signed-integer or floating-point conversion. Equal source timestamps prefer the later sequence. Receipt timestamps deliberately retain the original **TEXT** maximum semantics, including clock regressions. In the 0.5.0 optimization, duplicate suppression, sequence holes, partial one-hot observations, null values, TTL, future timestamps, runtime tie ordering, unmapped nodes and unknown states retained their existing behavior. Version 0.6.0 intentionally changes future-at-receipt metric selection as described in the [clock design](design/future-clock-recovery.md). The cursor remains the maximum **stored** sequence, not `sqlite_sequence`.

## Controlled rollout

The designated service owner must authorize and perform rollout. Do not start a second receiver or change OpenRig, agent sessions, namespace, configuration, bindings or exporter instance to apply this performance change.

1. Verify the reviewed source hash and the existing configuration/instance binding. Preserve the receiver command, configuration, exporter checkpoint and source preimage.
2. Make a consistent SQLite backup with the online backup API, or quiesce the owned service and preserve the complete database/WAL state. A bare copy of a database being written is not a consistent backup. Verify the backup and keep it separate from the live journal.
3. Allocate space for the backup, new indexes/projections, WAL and temporary sorting files. If the system volume is constrained, set **both `TMPDIR` and `SQLITE_TMPDIR`** to a writable directory on the external volume in the receiver's actual startup environment.
4. Use the existing service supervisor and the exact reviewed source. Coordinate the owned exporter/receiver maintenance window. Migration obtains a write lock; concurrent writers can block or hit their existing timeout while backfill runs. Preserve the original exporter checkpoint for retries and recovery.
5. Opening the journal runs `BEGIN IMMEDIATE`, verifies the configuration binding, backfills the projections, installs the insert trigger and writes the internal marker in one transaction. A failed migration rolls back those additions. Successful later openings reuse the projections.
6. Verify endpoint responses, original record/meta preservation, and subsequent cursor advancement and sample ages. Check these as separate facts. A healthy receiver does not prove a healthy exporter; fresh source samples with `unknown` activity do not prove agent execution.

The existing `serve --config ... --db ... --port ...` interface is unchanged. Its default port is **8766**; preserve the configured port of the owned deployment. Run the reviewed checkout or its deliberately updated distribution, not an older installed entry point by accident. This runbook does not install, launch or restart a service automatically.

## Rollback compatibility

The original receiver can read the migrated journal and insert records using its original SQL. SQLite's committed insert trigger maintains the new projections even during that source rollback. The older queries regain their previous performance characteristics. The unchanged configuration and exporter instance bindings still apply.

Keep the additive tables, index and trigger when reverting receiver source. Do not manually reset a projection marker, drop projection objects, delete the exporter checkpoint, or edit historical records as a routine rollback. Direct `UPDATE`/`DELETE` of journal rows or tampering with projection tables is outside the append-only contract. A deliberate backup restore must account for observations received since that backup; otherwise it discards them. Preserve current state and use the authorized recovery procedure before restoring a full journal.

## Bounded verification

The pre-change six-test suite passed before mutation. The expanded [maintained suite](https://github.com/OOOffsite/sentinel/blob/main/tests/test_module.py) has 12 tests. Seven separate review fixtures checked exhaustive small-journal replay parity, old-writer compatibility, failed-batch/config/migration rollback, migration/writer serialization, snapshot high-watermark consistency, and a fresh 12,000-log query under a SQLite VM instruction budget. The independent fixtures and their outputs are retained with the review receipt; they are not part of the maintained test command.

The opt-in [performance fixture](https://github.com/OOOffsite/sentinel/blob/main/tests/test_store_performance.py) generated **780,000 normalized metadata records across 64 nodes**, including late source samples, nulls and receipt clock regressions. It compared the complete journal-row digest before and after migration; compared legacy and candidate snapshots live and at cursors 0, 1, 390000, 779999 and 780000; exercised an additional 640-record ingest; and timed a temporary loopback HTTP receiver. No production journal or model was used by this fixture.

Measured on Python 3.12 / SQLite 3.49.1:

| Operation | Legacy median | Candidate median |
| --- | ---: | ---: |
| Status | 355.03 ms | 0.94 ms |
| Live snapshot | 6,676.65 ms | 3.06 ms |
| Mid-journal replay | 3,430.60 ms | 6.10 ms |

The maximum candidate HTTP timings in this run were **5.34 ms** for status and **12.73 ms** for snapshot. The 640-record ingest took **462.31 ms**. Migration took **11.04 seconds** under its write lock. Journal-row digests matched exactly. Database size went from **440,754,176 bytes** to **483,676,160 bytes** after migration plus the additional 640-record ingest; the 42,921,984-byte increase is not an exact migration-only or production sizing guarantee.

These are warm, sequential measurements, with the baseline measured first. They do not prove cold-cache performance, sustained ingestion, production contention, unbounded distinct-node/series capacity, or retention readiness. Snapshot cost scales with known series; the append-only journal and historical winner references continue to grow. Deployment-specific migration time, temporary space, freshness and runtime compatibility require their own evidence. Historical completeness and directed communication availability remain unknown/unavailable under the existing contract.

## 0.6.0 clock-recovery measurement

The completed synthetic comparison used **1,291,336 metric rows across 128 nodes**,
Python **3.12.11**, baseline `eb74d06` and clock implementation `ef4c375` (integrated
as `83f8d4b`). This measured the additional admitted heads/winners, insert trigger
and `record_node_field` index. Full numeric evidence is included in the
[0.6.0 release provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.6.0/PROVENANCE.json).

| Operation | 0.5.0 baseline median / maximum | Clock-recovery median / maximum |
| --- | ---: | ---: |
| Ingest 1,271 rows | 1,196.17 / 2,193.73 ms | 2,865.41 / 4,654.69 ms |
| Live snapshot | 4.75 / 15.19 ms | 45.59 / 283.23 ms |

| Migration measure | Result |
| --- | ---: |
| First open with admission backfill | 31.818 s |
| Subsequent open | 0.002 s |
| Reported database size before | 734,380,032 bytes |
| Reported database size after | 859,140,096 bytes |
| Reported file growth | 124,760,064 bytes |

The latest-field query used the adopted index seek, and three replay cutoffs
showed no seat differences for the comparison fixture. An independent bounded
check with the actual PyPI-installed 0.5.0 package also passed no-future snapshot
and raw-row parity, opening the migrated journal, appending records, and reopening
with the new projection. The older package retains its older future-clock behavior.

The new projection increased both ingest and snapshot cost. The largest measured
ingest, **4.655 seconds**, approached the pinned exporter's **five-second request
timeout**. This was one sequential synthetic run on a loaded shared host, not a
concurrent exporter timeout test. Do not infer timeout frequency, sustained
throughput or 128-seat capacity from it.

Peak WAL and temporary-file space, concurrent writer/exporter timeouts and
sustained contention were not measured. The initial fixture construction timed
out; the successful run bulk-loaded the fixture before building baseline
projections. These limits belong with the result, rather than treating the final
run as a deployment sizing guarantee. Keep a consistent backup, reserve storage
headroom, and measure first-open and steady-state costs for each consumer.

## Reproduce the 0.5.0 fixture without touching a live journal

Use a development Python environment that already supplies the `jsonschema` test dependency. Run the maintained suite with temporary files on the chosen volume:

```sh
TMPDIR=/path/to/external/test-tmp \
SQLITE_TMPDIR=/path/to/external/test-tmp \
PYTHONDONTWRITEBYTECODE=1 \
python tests/test_module.py
```

For the large benchmark, preserve the pre-change `tools/sentinel.py` from the source checkpoint or recovery preimage. The tested baseline SHA-256 is `9ed1eb224641d6f3518ae7624ca9de88c7ef1f980acae922ad00f019f16474b6`. Supply a **new** work directory on the external volume, with at least 2 GiB free:

```sh
PYTHONDONTWRITEBYTECODE=1 python tests/test_store_performance.py \
  --baseline /path/to/preserved/pre-change-sentinel.py \
  --work-dir /path/to/external/new-benchmark \
  --rows 780000
```

The benchmark refuses an existing work directory and intentionally sets its `TMPDIR` and `SQLITE_TMPDIR` to that per-run directory. Its synthetic journal and `performance.json` remain there for inspection. It starts and stops only its own temporary HTTP fixture. Never substitute a live database path for a synthetic fixture.
