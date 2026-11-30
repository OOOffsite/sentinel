# DRTW: asynchronous reporting

Date: 2026-11-30 (America/New_York). Author: `research.sources`. Baseline Sentinel 0.5.0 (`eb74d06`). Source detail: [capability matrix](../design/async-capability-matrix.md).

Status: **independent concurrence.** Sentinel main adopted the bounded transport in `docs/research/DRTW-async-transport-decision.md` (commit `064fd87`, integration branch) while this audit ran. That record governs implementation. This one adds producer evidence, failure semantics and open items; it does not authorize implementation, installation or publication. Scores here were assigned separately and differ from main's; both rank the same transport.

## Question and constraints

Deliver accepted observations to the local viewer promptly, make failures visible, and survive disconnection, without inventing facts.

- Zero runtime dependencies today (`pyproject.toml:11`), Python 3.11 or later.
- Loopback only, with the existing Host, Origin and Fetch Metadata guards.
- The pinned exporter stays the sole producer and checkpoint writer. No upstream or harness changes.
- v1 and v2 response shapes, cursors and replay stay unchanged.

Three separate problems are often merged. **Push** (server to browser), **delivery durability** (producer to journal) and **missing facts** (no producer). No transport solves the third.

## Foundations to reuse regardless

| Foundation | Why |
| --- | --- |
| Pinned exporter's persisted pending batch | Already gives durable replay for original logs and metrics |
| SQLite journal and snapshot read API | Remains the only data path; push carries no records |
| Browser `EventSource` and Python `http.server` | Platform and stdlib |
| Existing 2 s poll | Fallback and legacy behaviour |

## Candidates

Layers follow DRTW: installed, platform or stdlib, then third party. Weights: security 0.30, adoption 0.25, compatibility 0.25, maintenance 0.15, bundle 0.05. Scores (1 to 5) are this author's judgement for **this repository**, not measurements. Download figures were not used to rank.

| Rank | Candidate | Sec | Adopt | Compat | Maint | Bundle | Total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Existing snapshot polling (installed) | 5 | 4 | 5 | 5 | 5 | 4.75 |
| 2 | SSE: browser `EventSource` plus stdlib handler | 4 | 5 | 4 | 5 | 5 | 4.45 |
| 3 | Long polling on the existing handler | 4 | 4 | 4 | 4 | 5 | 4.05 |
| 4 | OTel Collector with persistent sending queue | 3 | 5 | 2 | 5 | 1 | 3.45 |
| 5 | `websockets` (17.4) | 3 | 5 | 2 | 4 | 3 | 3.40 |
| 6 | `sse-starlette` 3.7.1 with an ASGI server | 3 | 4 | 2 | 4 | 2 | 3.10 |

Polling scores highest because it already exists. It does not meet the push goal alone, so it is retained and paired with rank 2.

## Top three and decision

**Concur with the adopted choice: 2 with 1 as fallback.**

1. **SSE notification.** `GET /api/v2/events` carries only counters: epoch, observation cursor and native sample ID. The browser refetches the existing snapshot.
2. **Polling.** Stays at 2 s when the stream is unavailable, and slower while connected so TTL expiry still renders.
3. **Long polling.** Held in reserve if the stream fails on a supported consumer path. Not built.

**Rejected or deferred**

| Candidate | Decision | Reason |
| --- | --- | --- |
| OTel Collector `sending_queue` with `file_storage` | Defer, optional deployment guidance only | A second service. It acknowledges the exporter before Sentinel commits, because OTLP acknowledgements cover one hop. Its HTTP exporter defaults to protobuf and gzip, which Sentinel answers with 415, so it needs `encoding: json` and `compression: none`. It stops retrying after a time limit (default 5 minutes) and drops when full. Re-batching could break the one-native-snapshot rule (`tools/sentinel.py:77`, inference, untested) |
| `sse-starlette` | Reject | Brings `starlette`, `anyio` and an ASGI server, and replaces the guarded handler |
| `websockets` | Reject | A read-only viewer needs no client-to-server channel; adds a dependency and a reconnect protocol |
| A second exporter, per-seat hooks, daemon database reads | Reject | Duplicates authority (ADR-S01) |

## Review points against the adopted interface

Disposition is read from the `064fd87` text. None is verified in code.

| # | Point | Reason | In adopted text |
| --- | --- | --- | --- |
| C1 | Application-level reconnect with backoff | A non-200 or wrong content type fails `EventSource` permanently (HTML 9.2.3), including 503 at the cap and 404 from an old receiver | Yes. Test both statuses |
| C2 | Detect changes by re-reading the two committed counters (about 1 s) rather than an in-process condition | dev.backend's recommendation, review.qa concurs: no ingest-path change, rollback cannot notify, other writers are seen | Open: wording permits either. Main to record the choice |
| C3 | Cap 4 streams; close when hidden, paused or replaying | Browsers allow about six HTTP/1.x connections per origin | Yes. Test with six tabs |
| C4 | Never change a status code to express diagnostics; any `retryable` flag equals "status is 429, 502, 503 or 504" | The pinned exporter decides from the status and does not read a 4xx body; network errors are retried separately | Not stated |
| C5 | Make intake rejections readable on the receiver (safe code, count, last time) | A better 400 body reaches nobody: the exporter ignores it and the browser never sees POSTs | Not stated |
| C6 | `native_sample_id` is the highest inserted sample ID, not the highest admitted | Late or regressed samples also change the view | Not stated |
| C7 | A new epoch means full resync; counters are not a replay log | `Last-Event-ID` is not interpreted | Yes |

## Failure semantics

| Failure | Behaviour required | Data effect |
| --- | --- | --- |
| Stream drops, 404, 503 | Fall back to polling; retry with backoff | None; the journal is authoritative |
| Snapshot read fails | Keep last view, mark it unverified, show method, fixed path, status or timeout | None |
| Slow or dead stream client | Close on write timeout; release the slot | None; no per-client queue |
| Rollback or rejected batch | No notification | Nothing committed |
| Duplicate batch | 200; counters unchanged | No new row |
| 400 (mismatch, unsupported, malformed) | Terminal. Operator action needed; record a safe code | Exporter keeps a blocked pending batch under the default `stop` policy |
| 503 journal unavailable | Retryable | Exporter retries (default 3), then exits with the batch preserved |
| Receiver down | Exporter exits after retries | Resumes from the preserved batch only when restarted |
| Native sample delivery fails | No retry | That sample is lost; the next cadence samples again |
| Source clock ahead, stale sample | Unknown or stale, never working | Retained |
| Replay or pause | No stream, no live overwrite | Read only |

**Delivery claim allowed:** at-least-once with exact-duplicate suppression for original batches while the exporter is restarted and its checkpoint preserved; best effort for native samples. Not exactly once, and not a complete history.

**Cheapest durability step:** run the existing exporter under the operator's own service supervisor with restart backoff. A restart resubmits a retry-exhausted batch. It does not clear a blocked (400) batch, and `--on-permanent-error drop` trades that block for data loss, so neither should be the default advice. This is documentation, not something Sentinel installs.

## Missing facts (no transport fixes these)

| Area | Decision |
| --- | --- |
| Mission acceptance | **Reusable producer found:** OpenRig 0.7.21 `GET /api/proof?project=<id>`. Recommend a later slice, separate from push |
| Directed mesh, cross-pod matrix | Keep unavailable. Propose upstream exposure of the queue generation UUIDs |
| Build verdict | Keep unavailable. No producer found |

### Constraints on a mission acceptance slice

- The operator declares the OpenRig catalog project ID; never infer it.
- Native payload and config validation are exact-field (`tools/native_evidence.py:57-60`, `exporter/native-evidence.mjs:21-26`). New fields need native schema 1.1.0, and a receiver that accepts it must be deployed before any exporter sends it.
- The journal pins the evidence config digest (`tools/native_evidence.py:116-118`). Adding a project mapping changes it, and an existing journal would answer 400 to every native sample, ending native collection while the original path continues. Define the migration first.
- Project only identifiers and readiness states. Drop actors, reasons, evidence refs and paths.
- Label it "outcome judgment", not build status.

## Acceptance criteria for the adopted slice

1. Valid ingest, committed journal, notification, refetch and **rendered** change in a real browser.
2. Native-only commit notifies; duplicate and rolled-back batches do not.
3. Stream cap, 404 on a legacy receiver, receiver restart and reconnect all recover without reload.
4. Six tabs do not starve snapshot reads.
5. Replay and pause are never overwritten.
6. Every rejection has a safe code; statuses and `{}` success are unchanged; the pinned exporter's classification is retested.
7. v1 history and snapshot bytes match for a fixed journal; exact built wheel passes.

Version impact: minor (0.6.0), additive endpoint and fields. Main owns the version.

## Sources

Opened 2026-11-30:

- HTML Standard, server-sent events (living standard dated 2026-11-27): https://html.spec.whatwg.org/multipage/server-sent-events.html
- OpenTelemetry Collector resiliency: https://opentelemetry.io/docs/collector/resiliency/
- Collector OTLP/HTTP exporter settings: https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/otlphttpexporter/README.md
- OTLP 1.11.1: https://opentelemetry.io/docs/specs/otlp/
- https://pypi.org/project/sse-starlette/ and https://pypi.org/project/websockets/

Not verified: current CVE status and release recency of the rejected third-party packages; no Collector or ASGI prototype was run.
