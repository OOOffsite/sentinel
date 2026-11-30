# Design proposal: future-clock recovery for the legacy projection

Date: 2026-11-30. Author: `research.sources`. Status: **proposal, not adopted, not implemented.** Requires backend coordination and QA review before integration. Baseline `eb74d06`.

## Defect

`sentinel_metric_heads` keeps, per `(node, name, label)`, the row with the highest source timestamp (`tools/sentinel.py:221-248`). `pick()` then returns `unknown` when that timestamp is ahead of the view time (`:305-314`). A future point therefore wins and later correct samples never replace it.

Reproduced on a temporary synthetic journal: one sample at +24 h and one at the uint64 maximum, then three correct samples. Presence and activity stayed `unknown`. Filtering the existing head at read time is not enough, because the correct rows are not in the heads or winners tables at all.

## Rule

A metric row is **admissible** when

```
observed_ns <= received_ns + 5 000 000 000
```

Both values are already persisted on the row, so admission is a pure function of the journal. It is decided once, from the receipt time, and never changes later. A point that was in the future at receipt stays excluded even after wall time passes it.

| Choice | Value | Reason |
| --- | --- | --- |
| Allowance | 5 s, fixed constant | Zero (the native rule, `tools/native_evidence.py:129`) would permanently hide a seat whose exporter clock runs slightly ahead, for example across a VM boundary. Not configurable, so replay stays deterministic. **Main to confirm the value** |
| Effect of an admitted near-future point | Masks for at most 5 s | The wedge becomes bounded |
| Comparison | Text, ordered by `(LENGTH, value)` | `observed_ns` is uint64; casting it would overflow SQLite's signed integer. Only `received_ns` is cast, which is the receiver's own clock |

```sql
-- limit = CAST(CAST(received_ns AS INTEGER) + 5000000000 AS TEXT)
LENGTH(observed_ns) < LENGTH(limit)
OR (LENGTH(observed_ns) = LENGTH(limit) AND observed_ns <= limit)
```

The predicate was run against the reproduction journal: 6 of 10 rows admissible, the correct rows selected as heads, and no admitted head at a cursor that contains only future rows. The schema and triggers below have **not** been built or tested.

## Unchanged

- Intake: every request accepted today is still accepted, with the same status and `{}`.
- `records` rows, identities, cursors, `/api/v1/history`, status counts.
- Upstream checkpoint, exporter and native tables.
- v1 and v2 response shapes.
- Late, equal-timestamp (later `seq` wins), null-value and TTL-stale behaviour among admitted rows.

## Storage

Add new objects; change none of the existing ones.

| Object | Mirrors |
| --- | --- |
| `sentinel_admitted_winners(node,name,label,seq)` | `sentinel_metric_winners` |
| `sentinel_admitted_heads(node,name,label,seq,observed_ns,first_seq)` | `sentinel_metric_heads` |
| `sentinel_admitted_state(id, version)` | build marker |
| `AFTER INSERT ON records` trigger, with the predicate in its `WHEN` clause | the metric part of `sentinel_record_insert` |

Do **not** bump `sentinel_state.version`: older receivers raise on any value other than 1 (`:181-184`), which would break rollback.

**Migration:** in the same `BEGIN IMMEDIATE` as `Store.__init__` (`:162-168`), create the objects and the trigger, backfill with the existing window query (`:198-211`) plus the predicate, then write the marker. A present marker means skip. A failure rolls back all of it.

**Rollback:** an older receiver ignores the new objects and behaves as 0.5.0, including the wedge. The trigger lives in the database, so rows that an older receiver inserts are still projected for a later upgrade. It adds write cost during rollback.

## Read path

1. Live and replay select values from the admitted tables (same queries as `:286-298`).
2. The **set of listed nodes** still comes from the existing heads, so a node never disappears.
3. A node with no admitted row at that cursor reports `unknown` presence, activity and needs-input. It keeps the raw `sample_ns` and runtime, so the UI still shows the bad source time. Its raw points must not be passed to `pick()`, or they would become valid once wall time passes them.
4. A node with some admitted rows uses only those, including for `sample_ns` and runtime.

## Behaviour change

Snapshots, live or replayed, differ from 0.5.0 only where a journal holds a row more than 5 s ahead of its receipt. For all other journals the output must be byte-identical.

## Limits

- A receiver clock that jumps **forward** can admit a future point.
- A receiver clock more than 5 s **behind** the exporter excludes correct samples until they align; seats read `unknown`. Rows received after alignment recover.
- An excluded row is not announced. A count of excluded rows belongs in the separately reviewed diagnostic contract.
- Log rows are not filtered; the feed shows them as received.

## Tests required

1. Reproduction: future, then correct samples, gives the correct state live.
2. uint64 maximum and 19/20-digit boundaries; exactly +5 s admitted, +5 s + 1 ns excluded.
3. Only-future node stays listed as `unknown`, including with a mocked clock past the bad time.
4. Replay at every cursor is stable across restart.
5. Migrated journal equals a fresh journal fed the same rows.
6. Old receiver opens a migrated journal, inserts, new receiver reopens.
7. Journal without future rows: v1 and v2 bytes unchanged.
8. Interrupted migration leaves no partial objects.
9. `tests/test_store_performance.py`: compare ingest before and after the extra trigger, not only against the budget.
10. Backfill on a large journal: measure startup time, and the exporter's timeouts or 503s while it runs.
11. After an interrupted backfill, the previous behaviour still works (ingest and snapshot), not only that no partial objects remain.

## Backend review (2026-11-30, `dev-backend`)

No objection to the additive tables, keeping `sentinel_state.version`, listing nodes from the old heads, or 5 s (main still to confirm). Open concerns, none measured:

- The backfill runs a window query inside the startup `BEGIN IMMEDIATE`. One consumer journal holds about 1.29 million records, so startup time and writer blocking must be measured before adoption.
- The second trigger is expected to roughly double metric projection writes.

Sequencing agreed with backend: a separate slice after the event-stream work.
