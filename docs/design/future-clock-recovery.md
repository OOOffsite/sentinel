# Future-clock recovery for the legacy projection

Date: 2026-11-30. Author: `research.sources`. Status: **implemented on the unreleased integration branch in `83f8d4b` (backend `ef4c375`); independent acceptance and large-journal performance remain pending.** Zero allowance and the per-field blocked-state rule are adopted. Sixteen independent regression fixtures were integrated in `8427495` and `64a9bba`; the presence of those tests is not a recorded passing run or consumer acceptance. Defect baseline: `eb74d06` (0.5.0).

## Defect

In 0.5.0, `sentinel_metric_heads` keeps, per `(node, name, label)`, the row with the highest source timestamp. `pick()` then returns `unknown` when that timestamp is ahead of the view time. A future point therefore wins and later correct samples never replace it. The implementation in `tools/sentinel.py` now uses a separate admitted projection and per-field receipt checks.

Reproduced on a temporary synthetic journal: one sample at +24 h and one at the uint64 maximum, then three correct samples. Presence and activity stayed `unknown`. Filtering the existing head at read time is not enough, because the correct rows are not in the heads or winners tables at all.

## Rules

**Admission.** A metric row is admissible when its source time is not after its own persisted receipt:

```
observed_ns <= received_ns
```

The allowance is a fixed zero, matching native admission in `tools/native_evidence.py`. Both values are on the row, so admission is a pure function of the journal. It never changes later: a point that was ahead at receipt stays excluded after wall time passes it.

Both are decimal strings, so compare by `(LENGTH, value)`. No cast is needed, and the uint64 maximum cannot overflow:

```sql
LENGTH(observed_ns) < LENGTH(received_ns)
OR (LENGTH(observed_ns) = LENGTH(received_ns) AND observed_ns <= received_ns)
```

**Blocked field.** Per `(node, name)`, if the row with the highest **inserted `seq`** at or before the cursor is inadmissible, that field is `unknown`. Exclusion alone would keep showing the older admitted value until TTL, which presents old evidence as current.

**Clearing.** Only a later **newly inserted** admissible metric row for that field clears it. An exact duplicate of a stored row is dropped by `INSERT OR IGNORE` and clears nothing. A first-time late delivery of a correctly timed row does clear it, and TTL still applies.

**Order.** `received_ns` is sampled before the write lock, so it is not commit order. "Latest" always means `seq`; `received_ns` is used only to judge its own row.

**Value.** Otherwise the value comes from admitted rows only, ordered as today: highest source time, later `seq` on ties. `pick()` and its TTL test are unchanged.

**Decision (main, 2026-11-30 09:00Z):** the newest received metric row being ahead of its receipt forces that field `unknown`; a later valid received row clears it. The exclusion-only alternative was not chosen.

## Unchanged

- Intake: every request accepted today is still accepted, with the same status and `{}`.
- `records` rows, identities, cursors, `/api/v1/history`, status counts.
- Upstream checkpoint, exporter and native tables.
- v1 and v2 response shapes.
- Late, equal-timestamp, null-value and TTL-stale behaviour among admitted rows.

## Storage

`Store._prepare_admission()` adds new objects inside the existing initialization transaction. Existing objects, including `sentinel_state.version` and its trigger, remain intact.

| Object | Purpose |
| --- | --- |
| `record_node_field ON records(node,name,seq) WHERE kind='metric'` | latest per-field row at a cursor: admission and witness, one seek each |
| `sentinel_admitted_winners(node,name,label,seq)` | as `sentinel_metric_winners`, admitted rows only |
| `sentinel_admitted_heads(node,name,label,seq,observed_ns,first_seq)` | as `sentinel_metric_heads`, admitted rows only |
| `sentinel_admitted_state(id, version)` | build marker |
| `sentinel_admitted_insert AFTER INSERT ON records` | maintains the two admitted tables |

The adopted `record_node_field` index replaces the earlier flip-only `clock_changes` design, which could not give a witness for consecutive rejected rows. Admission is computed from the found row, so no admission column or table is needed. Only the three seat gauges carry a node ID, so the blocking check costs at most three index seeks per listed node rather than scanning the journal.

The implementation review's small comparison used 128 nodes and 25,600 rows: the new-index path measured about 2.6 ms versus 9.3 ms for reusing the existing index. This supports retaining the adopted index for further testing; it is not a sustained-capacity or large-journal result. Startup/backfill cost, added storage, ingest cost and performance at the larger consumer journal sizes remain unmeasured here.

`sentinel_state.version` remains 1: older receivers reject other values, which would break rollback.

**Marker:** validate its value. Absent means build; 1 means skip; any other value is refused with a clear error, without changing the journal.

**Migration:** in one `BEGIN IMMEDIATE` (the existing `Store.__init__` transaction), create the index and tables, derive admitted winners in `seq` order, install the trigger, then write the marker. The transaction is intended to roll back all new objects on interruption or full disk; the independent interrupted-migration fixture checks the on-disk contract. Disk-full and large-journal acceptance remain separate checks.

**Rollback:** an older receiver ignores the new objects and behaves as 0.5.0, including the wedge. The trigger and index live in the database, so rows an older receiver inserts are covered when a newer one reopens.

## Read path

All of it runs in the existing snapshot read transaction, with the native projection, and uses only rows with `seq <= cursor`.

1. **Nodes listed:** from the existing heads with `first_seq <= cursor`. A node never disappears and never appears early.
2. **Per field:** seek the latest row. If it is inadmissible, pass no points for that name to `pick()`. Otherwise pass admitted winners at or before the cursor.
3. **`sample_ns` and runtime, no field blocked:** unchanged rule (highest source time) over admitted points.
4. **`sample_ns` and runtime, any field blocked:** take both from one witness row: among the latest rows of the blocked fields, the one with the highest `seq`. Choosing from blocked fields stops a healthy field's newer row from hiding a blocked one.
5. Presence not `running` still forces activity to `unknown`.

**What the view does not explain.** `sample_ns` and runtime are factual metadata of the selected row, not a reason. A rejected source time eventually stops looking future while the row stays permanently inadmissible, and one witness cannot describe several fields. The field reads as plain `unknown`. Saying why needs a separately designed reason projection; the response schema does not change here.

## Behaviour change

Snapshots, live or replayed, change where a journal holds a metric row whose source time is after its receipt. For journals without those rows, byte-identical v1/v2 output remains an acceptance requirement. Intake status, raw retained history and response schemas are unchanged.

## Limits

- **An exporter clock ahead of the receiver by any amount**, even microseconds across a VM or host boundary, blocks the affected field until a correctly timed new row arrives. Blocked presence also forces activity unknown. Unlike 0.5.0, waiting for wall time to pass the bad timestamp never admits that row. Consumers need clock alignment checked before upgrade.
- Journals may already hold slightly-ahead rows. One Atlas backup holds none (below); other consumers are unmeasured.
- Retrying an already stored batch never clears a blocked field.
- A receiver clock that jumps forward can admit a future point.
- No per-field exclusion reason or count is exposed. Existing intake diagnostics count request handling, not clock admission, and must not be relabelled as rejection of these accepted rows.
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

## Implementation and verification status

The earlier `async-reporting/clock-zero-fixture.py` checked the rules against a synthetic temporary journal before production code existed. Its passing result was limited to that query prototype.

The integrated receiver now implements the admitted heads/winners, marker, trigger, index and snapshot selection described above. `tests/test_clock_recovery.py` supplies 16 independent regressions covering equal receipt, permanent future exclusion, recovery, duplicates, per-field blocking, sequence order, witness selection, native replay cutoffs, restart stability, migration parity, interruption and unknown-marker refusal. Test results, independent QA, exact older-artifact rollback and large-journal measurements must be recorded separately before acceptance. No consumer switch or production qualification is established by this code integration.

## Acceptance checklist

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

## Historical backend review (earlier 5 s draft)

The early review had no objection to additive tables, keeping `sentinel_state.version`, or listing nodes from the old heads. It raised startup write-lock duration on a roughly 1.29-million-record consumer journal and added projection writes as unmeasured concerns. The implemented slice now follows the adopted zero-allowance and blocked-field rules; the earlier five-second draft is superseded. Large-journal migration and ingest overhead remain open acceptance work rather than established performance claims.
