# Observation model

Observed metadata, declared topology, and simulation are separate categories.

## Interpret evidence

| Signal | Establishes | Does not establish |
| --- | --- | --- |
| Roster seat | Intended logical membership | Running agent or exported identity |
| Verified binding | Operator-confirmed node-to-seat association | Current activity |
| Fresh supported sample | Sampled activity under freshness rules | Exact task phase or continuous work |
| Legacy last receipt | Receiver retained a legacy observation | Source reachability, native-only receipt time or complete coverage |
| Queue transition | Exported queue metadata | Message sender/recipient or comprehension |
| Journal cursor | Local receipt order | Source causality or full history |
| Stream change notification | Receiver reported committed journal counters | Fresh evidence, new source activity or complete event history |
| Stream ping | Receiver stream delivered a heartbeat | Exporter/source health or successful intake |
| Receiver intake count | A local POST handler wrote its response to the socket | Client receipt, producer identity, new rows or complete request history |
| Simulation | Illustrative behavior | Actual telemetry |

## Unknown is a result

Missing or unsupported fields remain unknown. Old or future timestamps, stale flags, and insufficient presence evidence can prevent an activity claim. Unmapped nodes are listed neutrally; planned seats remain dim until verified attribution.

The API returns `communication_available: false`. Directed-message particles and coding/testing/review claims require stronger evidence.

### Clock admission and recovery — available since 0.6.0

Legacy metric projection now admits a row only when `observed_ns <= received_ns`
for that row's persisted receipt. The allowance is zero. A row that was ahead at
receipt remains excluded after wall time passes its timestamp; it remains in
raw history and does not become an intake rejection.

For each node and metric field, the latest inserted row at the selected cursor
determines whether the field is blocked. If that row was ahead of its receipt,
the field is unknown instead of showing an older admitted value. A later newly
inserted admissible row clears the block; an exact duplicate clears nothing.
Sequence order determines "latest" even when receiver clocks regress. Normal
source-time selection and TTL still apply to admitted rows, and unknown presence
continues to force activity unknown.

When any field is blocked, `sample_ns` and runtime come from the latest inserted
row among the blocked fields. Those are factual row metadata, not a per-field
reason or a complete clock diagnosis. No new reason field is added to v1/v2.
Replay uses only rows at or before its selected cursor. See the
[clock recovery design and acceptance limits](../design/future-clock-recovery.md).

## Journal semantics

Only allowlisted normalized observations are stored. Prompts, transcripts, message bodies, raw actors, and incidental paths are excluded. Identical normalized observations are deduplicated; distinct source records can collapse, so journal counts are not source event counts.

Metric values, counts, and nanosecond timestamps use decimal strings where specified. Do not coerce large identifiers into JavaScript numbers. Cumulative counters are retained, not summed into inferred performance metrics.

## Replay and continuity

`snapshot?at=N` reconstructs receipt history. A cursor inside a batch can expose incomplete one-hot observations; use end-of-batch cursors for operational comparisons. Cursors are monotonic but may contain holes.

Historical completeness remains unknown across daemon restarts. Keep checkpoint-bound flags stable. Changed configuration or exporter instance is refused by an existing journal. Preserve old data before deliberate migration.

Report process existence, terminal progress, and structured telemetry advancement separately. None establishes the others.

## Receiver notifications and browser state — available since 0.6.0

The `/api/v2/events` stream reports the latest committed legacy cursor and highest
inserted native sample ID. A native-only sample can advance the latter without
moving the former. An inserted sample can be stale or fail admission, so a
notification is a reason to re-read the snapshot, never evidence that activity is
fresh. Pings carry no source observation. The receiver epoch changes on process
restart; it does not identify an OpenRig boot or establish source continuity.

The stream does not replay missed events, and v2 snapshot replay still selects
native evidence using a legacy receipt cursor. A selected legacy cursor cannot
address every later native-only sample. Pause and comparison marks are not a
complete native history. The dashboard's legacy Receipt UTC field likewise does
not advance for native-only receipts.

When reads or rendering fail, the dashboard retains the last view and labels it
unavailable. That retained view is not a current activity claim. Normal Follow
preserves comparison marks within the same namespace and non-regressing history.

The browser re-reads evidence after stream notifications and periodically for age
changes. A stream ping cannot keep old source evidence fresh. A receiver-epoch
change or counter regression clears comparison marks and selected evidence;
routine stream rotation preserves the epoch. Stream notifications never move a
paused replay view. The coverage panel's latest receipt field remains current
receiver metadata while replay shows the selected receipt cursor.

Intake counts in `/api/v2/intake` and the coverage panel are current receiver-local
requests, even during replay. `records_received` includes exact duplicates and
native-only input; `no_record` means accepted input normalized to zero rows.
Neither counts source events. Every local client contributes, and counting starts
anew on receiver restart. A successful socket write does not establish client
receipt; committed telemetry can precede a failed, uncounted response write.
Parser failures, stalled requests and GETs are outside the counts. Saturation is a
lower bound, and regressing wall-clock timestamps cannot identify the latest
rejection type. Diagnostic unavailability leaves observation availability separate.

## Proposed evidence domains

Installed OpenRig 0.7.21 source exposes project-proof metadata with explicit
project/root selection and persisted rig relationship declarations. The
[compatibility refactor plan](../design/openrig-compatibility-refactor-plan.md)
describes separate, unimplemented projections for these surfaces. Current
Sentinel mission collection remains disabled. Project readiness and current
requirement acceptance must not be represented as generic completion or a build
verdict. Declared relationships must not become observed message links or traffic.
