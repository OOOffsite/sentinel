# Design proposal: future-clock recovery for the legacy projection

Date: 2026-11-30. Author: `research.sources`. Status: **zero allowance (main, 08:49Z) and blocked-state rule (main, 09:00Z) adopted; amended for the independent design review (09:09Z); not accepted, not implemented.** Baseline `eb74d06`.

## Defect

`sentinel_metric_heads` keeps, per `(node, name, label)`, the row with the highest source timestamp (`tools/sentinel.py:221-248`). `pick()` then returns `unknown` when that timestamp is ahead of the view time (`:305-314`). A future point therefore wins and later correct samples never replace it.

Reproduced on a temporary synthetic journal: one sample at +24 h and one at the uint64 maximum, then three correct samples. Presence and activity stayed `unknown`. Filtering the existing head at read time is not enough, because the correct rows are not in the heads or winners tables at all.

## Rules

**Admission.** A metric row is admissible when its source time is not after its own persisted receipt:

```
observed_ns <= received_ns
```

The allowance is a fixed zero, matching native admission (`tools/native_evidence.py:129`). Both values are on the row, so admission is a pure function of the journal. It never changes later: a point that was ahead at receipt stays excluded after wall time passes it.

Both are decimal strings, so compare by `(LENGTH, value)`. No cast is needed, and the uint64 maximum cannot overflow:

```sql
LENGTH(observed_ns) < LENGTH(received_ns)
OR (LENGTH(observed_ns) = LENGTH(received_ns) AND observed_ns <= received_ns)
```

**Blocked field.** Per `(node, name)`, if the row with the highest **inserted `seq`** at or before the cursor is inadmissible, that field is `unknown`. Exclusion alone would keep showing the older admitted value until TTL, which presents old evidence as current.

**Clearing.** Only a later **newly inserted** admissible metric row for that field clears it. An exact duplicate of a stored row is dropped by `INSERT OR IGNORE` (`tools/sentinel.py:267`) and clears nothing. A first-time late delivery of a correctly timed row does clear it, and TTL still applies.

**Order.** `received_ns` is sampled before the write lock (`:257-259`), so it is not commit order. "Latest" always means `seq`; `received_ns` is used only to judge its own row.

**Value.** Otherwise the value comes from admitted rows only, ordered as today: highest source time, later `seq` on ties. `pick()` and its TTL test are unchanged.

**Decision (main, 2026-11-30 09:00Z):** the newest received metric row being ahead of its receipt forces that field `unknown`; a later valid received row clears it. The exclusion-only alternative was not chosen.

## Unchanged

- Intake: every request accepted today is still accepted, with the same status and `{}`.
- `records` rows, identities, cursors, `/api/v1/history`, status counts.
- Upstream checkpoint, exporter and native tables.
- v1 and v2 response shapes.
- Late, equal-timestamp, null-value and TTL-stale behaviour among admitted rows.

## Storage

Add new objects; change none of the existing ones, including `sentinel_state.version` and its trigger.

| Object | Purpose |
| --- | --- |
| `INDEX ... ON records(node,name,seq) WHERE kind='metric'` | latest per-field row at a cursor: admission and witness, one seek each |
| `sentinel_admitted_winners(node,name,label,seq)` | as `sentinel_metric_winners`, admitted rows only |
| `sentinel_admitted_heads(node,name,label,seq,observed_ns,first_seq)` | as `sentinel_metric_heads`, admitted rows only |
| `sentinel_admitted_state(id, version)` | build marker |
| `AFTER INSERT ON records` trigger | maintains the two admitted tables |

The index replaces the earlier flip-only `clock_changes` table, which could not give a witness for consecutive rejected rows. Admission is computed from the found row, so no admission column or table is needed. Only the three seat gauges carry a node ID, so a snapshot costs at most three seeks per listed node and never scans the journal.

Do **not** bump `sentinel_state.version`: older receivers raise on any value other than 1 (`:181-184`), which would break rollback.

**Marker:** validate its value. Absent means build; 1 means skip; any other value is refused with a clear error, without changing the journal.

**Migration:** in one `BEGIN IMMEDIATE` (the existing `Store.__init__` transaction, `:162-168`), create the index, tables and trigger, backfill in `seq` order, then write the marker. Interruption or a full disk rolls back all of it, leaving the previous projection working.

**Rollback:** an older receiver ignores the new objects and behaves as 0.5.0, including the wedge. The trigger and index live in the database, so rows an older receiver inserts are covered when a newer one reopens.

## Read path

All of it runs in the existing snapshot read transaction, with the native projection, and uses only rows with `seq <= cursor`.

1. **Nodes listed:** as today, from the existing heads with `first_seq <= cursor` (`:298`). A node never disappears and never appears early.
2. **Per field:** seek the latest row. If it is inadmissible, pass no points for that name to `pick()`. Otherwise pass admitted winners at or before the cursor.
3. **`sample_ns` and runtime, no field blocked:** unchanged rule (highest source time) over admitted points.
4. **`sample_ns` and runtime, any field blocked:** take both from one witness row: among the latest rows of the blocked fields, the one with the highest `seq`. Choosing from blocked fields stops a healthy field's newer row from hiding a blocked one.
5. Presence not `running` still forces activity to `unknown`.

**What the view does not explain.** `sample_ns` and runtime are factual metadata of the selected row, not a reason. A rejected source time eventually stops looking future while the row stays permanently inadmissible, and one witness cannot describe several fields. The field reads as plain `unknown`. Saying why needs a separately designed reason projection; the response schema does not change here.

## Behaviour change

Snapshots, live or replayed, differ from 0.5.0 only where a journal holds a row whose source time is after its receipt. For all other journals the output must be byte-identical.

## Limits

- **An exporter clock ahead of the receiver by any amount**, even microseconds across a VM or host boundary, keeps that seat `unknown` until a correctly timed row arrives. Today such a row becomes valid once wall time passes it. Consumers need clock alignment checked before upgrade.
- Journals may already hold slightly-ahead rows. One Atlas backup holds none (below); other consumers are unmeasured.
- Retrying an already stored batch never clears a blocked field.
- A receiver clock that jumps forward can admit a future point.
- An excluded row is not announced. A count belongs in the separately reviewed diagnostic contract.
- Log rows are not filtered; the feed shows them as received.

## Measured impact: one Atlas backup

Read 2026-11-30T09:02:58Z from the static guest journal backup taken for Atlas runtime recovery (file modified 2026-11-25T00:33:50-05:00, 335,663,104 bytes, empty WAL), opened `mode=ro&immutable=1`. `quick_check` ok. Size, modification times and SHA-256 were the same before and after.

| Measure | Count |
| --- | --- |
| Metric rows (log rows: 53) | 448,152 |
| `observed_ns > received_ns` | 0 |
| of which 1 ns to 5 s | 0 |
| of which over 5 s | 0 |
| `(node, name)` series; ever ahead; blocked at end | 17; 0; 0 |

Receipt minus source time, in ms: minimum 9.311, 0.1st percentile 10.826, median 37.944, maximum 263,655.86.

Limits:

- Receipts span 2026-11-24T20:23:49Z to 2026-11-25T05:33:50Z only. This is not the live journal, which runs a later package and has since passed 750,000 rows.
- One consumer. Its exporter and receiver ran in the same container, so they shared a clock. This says nothing about exporters on another host or VM.
- Newer package versions and cross-machine clocks are unmeasured.
- A 9 ms margin means a clock offset of that size or more could start blocking fields in a split deployment.
- A copy into the author's worktree was attempted first and failed for lack of disk space; the partial copy was removed. The backup was read in place instead.
- Scripts and raw count output: `async-reporting/atlas-clock/` (counts only, no identifiers or payloads).

## Fixture

`async-reporting/clock-zero-fixture.py` (synthetic temporary journal, exit 0) computes the rules by query over `records`: equal to receipt admitted; +1 ns, +24 h and uint64 maximum give `unknown` rather than the older value; a correct sample recovers; an only-future node is `unknown`; an exact duplicate does not clear a block; the per-field lookup uses the proposed index without a temporary sort (query plan); results are stable at every earlier cursor. It checks the **rules only**. The tables, trigger and migration are not built or tested.

## Tests required

Large fixtures and temporary databases go on the external volume.

1. Future then correct new sample: `unknown`, then recovery.
2. `observed == received` admitted; `received + 1` excluded; uint64 maximum and 19/20-digit boundaries.
3. Good then future sample: `unknown`, not the older value.
4. Exact duplicate batch after a block: still `unknown`.
5. Insert order differing from receipt order: `seq` decides.
6. One field blocked while another receives newer healthy rows: witness and values follow the read path.
7. Only-future node stays listed, including with a mocked clock past the bad time; no node appears before its `first_seq`.
8. Replay at every cursor, including native projection, is stable across restart.
9. Query plan: index seeks per node and field, no journal scan.
10. Unknown marker version is refused without modifying the journal.
11. Migrated journal equals a fresh journal fed the same rows.
12. Old receiver opens a migrated journal, inserts, new receiver reopens.
13. Journal without ahead-of-receipt rows: v1 and v2 bytes unchanged.
14. Interrupted or disk-full backfill leaves no partial objects, and ingest and snapshot work as before.
15. Measure startup write-lock duration (index plus backfill), exporter timeouts or 503s during it, added database size, writes, and ingest cost before and after.
16. Existing fixtures that stamp samples ahead of receipt are found and reviewed.

## Backend review (2026-11-30, `dev-backend`, of the earlier 5 s draft)

No objection to additive tables, keeping `sentinel_state.version`, or listing nodes from the old heads. Open concerns, none measured: the backfill runs inside the startup write lock (one consumer journal holds about 1.29 million records), and the extra trigger is expected to roughly double metric projection writes. The zero allowance and the blocked-state rule have not been reviewed by backend. Sequencing: a separate slice after the event-stream work.
