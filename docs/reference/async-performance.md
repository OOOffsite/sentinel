# Asynchronous reporting performance follow-up

**Decision: keep the existing `record_node_field` index.** The no-new-index
experiment showed no repeatable ingest benefit from dropping it, and read
latencies increased in the measured rounds. No production index removal follows
from this experiment. Trigger or batch-write optimization remains unmeasured work.

These results concern the clock-recovery projection introduced for 0.6.0. They
are not a benchmark of the 0.7.0a0 GitHub/desktop coordinator or a capacity claim.
The [original performance report](../PERFORMANCE.md) and
[clock design](../design/future-clock-recovery.md) describe the retained journal
and admission boundaries.

## Experiment and provenance

The backend follow-up compared baseline `eb74d06`, clock implementation `ef4c375`
with its index, and an external experimental copy of `ef4c375` that omitted the
new index. The variant used the existing covering `record_series` index for one
latest-row seek per label, then selected the newest sequence per field. The query
plan confirmed those covering seeks; this was not an unindexed full-journal scan.

The synthetic journal contained **1,291,336 metric rows across 128 nodes**,
including an all-future node and a node missing fields. Python was **3.12.11**.
Each measurement ran on a fresh journal copy. Two rounds alternated variant order
on the same heavily loaded shared host, whose reported one-minute load average
ranged roughly **66–94**. Differences below about **1.5×** were treated as
unresolved by the experiment author.

The source evidence is the backend's `clock_perf_noindex.out.txt` and the
no-new-index section of its accompanying report. The numerical summary below
omits private workstation paths. The experimental variant passed the 16 clock
regressions and returned the same seats as both comparison versions at three
replay cutoffs. That establishes bounded semantic parity for this fixture, not
qualification to remove an index from a live journal.

## Direct ingest measurements

Cells show **median / maximum milliseconds**. These are `Store.ingest` timings.

| Batch / round | 0.5.0 baseline | Clock recovery with index | Experimental no-new-index variant |
| --- | ---: | ---: | ---: |
| 1,271 rows / 1 | 1,325.3 / 2,174.8 | 1,642.6 / 2,370.6 | 1,790.0 / 2,547.1 |
| 1,271 rows / 2 | 820.9 / 1,333.1 | 1,448.3 / 1,850.7 | 1,865.5 / 2,931.6 |
| 5,376 rows / 1 | 2,707.6 / 4,291.3 | 4,582.6 / **6,464.9** | 3,418.1 / 3,752.6 |
| 5,376 rows / 2 | 2,314.0 / 2,588.6 | 3,125.5 / 3,786.3 | 4,008.8 / 4,881.1 |

Dropping the index was slower for 1,271 rows in both rounds and mixed for 5,376
rows. The experiment withdraws the earlier suggestion that this index was a
demonstrated write cost worth removing. The result supports retaining the index;
it does not prove the cost difference will be identical under another workload.

The maximum indexed 5,376-row ingest was **6.465 seconds**, above the pinned
exporter's five-second default request timeout. Even the unchanged baseline
reached **4.291 seconds** on this loaded host. These direct calls did not exercise
HTTP parsing, normalization, the 2 MiB body limit, exporter concurrency or actual
request timeouts. Do not relabel them as measured HTTP failures or throughput.

## Reads and migration

Read cells show **round 1 / round 2 median milliseconds**.

| Operation | Baseline | With index | Without new index |
| --- | ---: | ---: | ---: |
| Live v1 snapshot | 5.1 / 5.7 | 14.0 / 9.6 | 24.6 / 26.6 |
| Live v2 snapshot | 8.5 / 5.1 | 9.5 / 12.7 | 16.0 / 21.0 |
| Mid-journal replay | 11.4 / 11.3 | 15.5 / 15.0 | 22.9 / 31.8 |

Reads were approximately 1.5–2.8× slower without the new index in these rounds.
The no-new-index variant also had a noisy live-v1 maximum of 813.6 ms in round 2;
medians alone do not characterize its tail behavior.

| Migration measure | With index | Without new index |
| --- | ---: | ---: |
| First open in this follow-up | 18.14 s | 19.10 s |
| Reported added database bytes | 124,760,064 | 68,632,576 |

The variant saved **56,127,488 bytes** but showed no measurable startup benefit.
Together with the earlier indexed 31.818-second run, measured indexed migration
time spans about **18–32 seconds** on this host. This range describes observed
runs, not a service-start deadline or sizing guarantee. Existing journals and
future source-history growth can have different costs.

## Limits and next measurements

- Two alternating rounds on one loaded shared host do not establish cold-cache,
  sustained-ingest or production-contention behavior.
- HTTP overhead, actual concurrent exporter timeout rates and the 2 MiB request
  bound were outside the direct ingest experiment.
- Peak WAL and temporary-file requirements, other row shapes, internal-disk
  behavior and disk-full during a real backfill were not measured.
- The earlier fixture's initial construction timed out; its successful rerun
  bulk-loaded rows before baseline projections. The follow-up rebuilt the same
  shape and measured fresh copies rather than reusing that deleted fixture.
- The cost of the second per-row projection trigger or alternate batching remains
  unisolated. Any optimization needs the same admission, replay and rollback
  checks before adoption.
- The 0.7.0a0 source domains need separate scheduler, persistence, source-only
  update and feature-off measurements. This benchmark cannot supply that evidence.

Keep consistent backups and journal/checkpoint identity intact during an
owner-coordinated rollout. Do not drop the index or reset projection markers as
a routine response to slow ingestion.
