# Async transport reuse decision

Status: adopted for a bounded, read-only transport repair, 2026-11-30. This does
not resolve missing producer semantics; the wider OpenRig compatibility research
and per-panel source inventory remain separate release gates.

## Search layers and evidence

1. Existing implementation: Python `ThreadingHTTPServer`, SQLite transactions,
   pinned OTLP exporter, native metadata wrapper, and browser polling already exist.
2. Installed tools: Python 3.11+ threading/HTTP/SQLite and browser EventSource,
   AbortController and Page Visibility cover the required one-way transport.
3. Existing repository/host integrations: no browser transport library is installed.
   OpenRig 0.7.21 exposes both retained event streams and invalidation streams;
   neither supplies complete derived state or replaces explicit snapshot reads.
4. Official standards/reference: WHATWG SSE, OTLP specification, OTel Collector
   resiliency and Python HTTP server documentation were read on 2026-11-30.
5. Reusable ecosystem implementations: reviewed sse-starlette/Uvicorn project
   documentation as an ASGI migration option and standard WebSocket as an alternative.
6. Fit against this repository: preserve its local-only guards, metadata allowlist,
   dependency-free wheel, immutable checkpoint and legacy replay before adding scope.

Sources: [SSE standard](https://html.spec.whatwg.org/multipage/server-sent-events.html),
[OTLP](https://opentelemetry.io/docs/specs/otlp/),
[Collector resilience](https://opentelemetry.io/docs/collector/resiliency/),
[Python HTTP server](https://docs.python.org/3/library/http.server.html),
[sse-starlette](https://github.com/sysid/sse-starlette),
[Uvicorn](https://github.com/Kludex/uvicorn),
[WebSocket](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket),
[OpenRig daemon clients](https://openrig.dev/docs/daemon-http-clients).
Published OpenRig references can describe 0.7.26; installed behavior must be checked
against 0.7.21. No upstream upgrade is part of this decision.

## Candidate comparison

Scores are design judgments on a 1–5 scale, not measured adoption statistics or
security certifications. Weights: security .30, adoption .25, compatibility .25,
maintenance .15, bundle .05. Adoption rates platform standardization/reuse; no
download counts or repository popularity are claimed.

| Candidate | Security | Adoption | Compatibility | Maintenance | Bundle | Weighted | Decision |
|---|---:|---:|---:|---:|---:|---:|---|
| Existing receiver + native EventSource | 4 | 5 | 5 | 4 | 5 | 4.55 | Adopt notification transport |
| Existing snapshot polling | 4 | 5 | 5 | 4 | 5 | 4.55 | Retain fallback and freshness |
| sse-starlette + Uvicorn | 4 | 4 | 2 | 4 | 2 | 3.40 | Defer server migration |
| Standard WebSocket + server library | 3 | 5 | 2 | 3 | 2 | 3.20 | Reject for one-way notifications |
| OTel Collector persistent sending queue | 4 | 5 | 2 | 3 | 1 | 3.45 | Defer optional delivery architecture |
| Browser fetch stream + custom SSE parser | 3 | 4 | 4 | 2 | 5 | 3.45 | Reject extra parser ownership |

Top three implementation approaches: native EventSource with existing receiver,
existing polling, and OTel Collector for the separate durable-delivery problem
(tied with custom fetch parsing by score, preferred because it reuses a maintained
queue implementation). EventSource adds bounded HTTP clients and needs explicit
reconnect handling; polling works with existing consumers but delays updates.
Collector provides an established persistent-queue option, but adds service/config
ownership and cannot manufacture missing build, mission or identity facts.

## Adopted interface for the first repair

Add `GET /api/v2/events` under the existing loopback read guard. Send a named
`snapshot` event immediately on connection and after committed changes, with
`schema_version: "1.0.0"`, opaque `epoch`, integer `observation_cursor` and nullable
integer `native_sample_id`. Native-only updates must be observable. The epoch
identifies the receiver incarnation; journal replacement while running is not
supported. Restart always causes snapshot resynchronization. This endpoint sends
invalidation metadata, not historical telemetry or raw upstream event bodies.

Use a named `ping` every five seconds, so browser code can detect a silent stream.
Re-read committed counters at most once per second for each stream; do not change
the ingest transaction to signal listeners. `native_sample_id` is the highest
inserted sample ID, including stale/late admissions. Coalesce current state
without per-client queues, cap streams at four, return 503
for excess streams, bound writes and release slots on disconnect. Never hold a
SQLite connection/transaction while waiting. Emit only after successful commit;
rollback and deduplicated inputs cannot claim a new committed cursor. A reconnect
always gets current counters; Last-Event-ID does not imply historical replay.

Review follow-up: use the platform's default selector so sockets above the
`select()` descriptor limit remain supported. Rotate streams after a bounded
five-minute lifetime so a connected client that stops reading cannot hold a slot
indefinitely. Clients reconnect and resynchronize through their existing fallback;
this does not add acknowledgment or delivery guarantees. Verify the implemented
deadline and socket-write bound together before claiming a maximum slot tenure.

The browser keeps one EventSource while visible and following live. A leading
throttle (at most one snapshot read per second) and one trailing dirty flag prevent
both abort starvation and lost updates. User seek/pause/follow retains explicit
generation cancellation. Stream mode refreshes snapshots every ten seconds for
TTL ageing; fallback retains two-second polling. Close/reconnect with bounded
backoff after transport failure, and close on hidden/pagehide/replay. A visible
stream with no snapshot or named ping for twenty seconds falls back and reconnects.
The ten-second refresh can delay displaying TTL expiry by up to ten seconds; it
does not extend the underlying sample TTL or establish producer liveness. Initial and
reconnect events always refresh; epoch changes clear stale marks/selection.

Preserve snapshot/history API shapes. Cache v2 absence until an explicit re-probe.
Retry failed replay reads at the selected cursor; pausing before first load must
still obtain one snapshot. Validate response structure before installing state.
Handle render failures without presenting the previous header as live success.
Show only fixed paths, HTTP status, and allowlisted reason/stage; never server text
or submitted identifiers. A disconnected browser stream does not establish a
failed producer. Keep telemetry, UI availability and freshness distinct.

Before streaming changes, independently fix the existing polling/replay/error
defects with the current APIs. Those repairs need no new service or dependency.
Pin packaged asset bytes for a running receiver so later disk replacement cannot
mix JS/CSS generations; test this separately from consumer migration. An already
running older receiver still needs an owner-coordinated version switch.

## Acceptance and rollback

Require HTTP-to-browser evidence, malformed/rejected diagnostics without disclosure,
transaction rollback, dedupe, native-only updates, burst coalescing, reconnect and
fallback, slow-client bounds, replay isolation, TTL/future clocks, and unchanged
legacy history. Verify exact wheel resources and exact pinned exporter. Independent
review and real consumer validation remain required before release. Existing
polling remains the rollback path; no schema, checkpoint or consumer identity is
rewritten. Missing producer capabilities remain open in the broader research plan.

## Reviewed constraints and follow-up slices

The independent source and QA audits confirm the pinned exporter retries HTTP
429, 502, 503 and 504, and handles network errors separately. Other error statuses
can persist a permanently blocked pending batch. Keep every currently accepted
request accepted, including empty OTLP exports and future-dated samples. Do not
change HTTP status classifications to improve diagnostic wording. A `retryable`
field describes the HTTP status rule only. Successful `{}` responses and exact
duplicate suppression remain unchanged.

Intake diagnostics are in scope: add a fixed code/stage/status/retryable body for
existing failures, with no submitted values, paths or exception strings. Empty
successful exports need a safe no-record diagnostic, not a new rejection. Since
the pinned exporter ignores error bodies and the browser never sees intake POSTs,
a separately versioned receiver-readable diagnostic projection and its UI mapping
require a small reviewed contract before implementation; error bodies alone do
not complete failure visibility. Diagnostics are operational observations, not
telemetry records, source identity, or proof of delivery.

The [receiver intake counter contract](../design/receiver-intake-diagnostics.md)
now defines that projection, including its completion boundary, request counting,
concurrent reads, resets and browser independence. Contract adoption does not
establish implementation or release acceptance.

A reproduced legacy projection bug lets one future source timestamp mask later
correct samples. Fix it in a separate tested slice without rejecting input or
rewriting records/checkpoints. Persisted admission or an equivalent receipt-based
projection must prevent a future point from winning over later valid samples;
current-time filtering of only the existing maximum is insufficient. Keep late,
equal, missing and stale samples distinct and preserve deterministic replay.
The concrete index/migration design must pass QA before integration.

A future project-proof adapter uses a separate config digest, scope and projection;
it must not broaden or rewrite native schema 1.0.0 or its pinned configuration.
Proof-only commits need their own persisted revision in a separately negotiated
notification contract. The first notification schema must not silently acquire
proof semantics. Mission readiness, accepted proof requirements, authored status,
publication and CI outcomes remain separate.
