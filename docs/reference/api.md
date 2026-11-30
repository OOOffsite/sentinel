# HTTP API

The local receiver defaults to `http://127.0.0.1:8766`. It trusts the local OS account. Browser guards are not authentication; do not expose it remotely.

Download the [OpenAPI 3.1 specification](../../contracts/openapi.json). Schema references are served beside it; the [contract catalog](contracts.md) explains compatibility.

## Read routes

The local application is served at `/`; `/simulation.html` is the separately labeled simulation. Both load the packaged shared components and stylesheet through an exact `/assets/` allowlist. The live and simulation adapters have separate data sources. Asset routes use the local read guards, explicit JavaScript/CSS media types and `nosniff`; they do not expose arbitrary package files or directories.

The unreleased receiver also permits user-activated top-level navigation to those two HTML documents from another site. This exception requires an allowed Host, no Origin, and `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document`, `Sec-Fetch-User: ?1`. It does not admit cross-origin API, asset, event-stream, subframe or POST access. HTML responses include `Cross-Origin-Opener-Policy: same-origin`.

In the unreleased branch, each receiver pins its HTML and packaged asset bytes at startup. Replacing files does not update a running receiver. An asset absent at startup returns 503 until a coordinated receiver restart, even if that file subsequently appears. See [consumer upgrades](../guides/operations.md#upgrade-a-running-consumer).

Executable scripts must come from the same origin; inline JavaScript is not permitted. The simulation page alone permits optional `ws://127.0.0.1:*` and `ws://localhost:*` mock streams, initiated by its explicit connection control. This does not open WebSocket access in the observed application, ship a mock server, or connect simulation to the journal.

| Method | Route | Meaning |
| --- | --- | --- |
| GET | `/api/v1/status` | Journal state, last receipt, unknown historical completeness. |
| GET | `/api/v1/roster` | Configured planned seats, teams, runtimes. |
| GET | `/api/v1/snapshot` | Latest observed projections, freshness, recent records. |
| GET | `/api/v1/snapshot?at=N` | Replay at receipt cursor N. |
| GET | `/api/v1/history?after=0&limit=100` | Bounded ordered observations and continuation. |
| GET | `/api/v2/snapshot` | The v1 observation plus optional, separately identified native evidence. |
| GET | `/api/v2/snapshot?at=N` | Native evidence selected at legacy receipt cursor N. |
| GET | `/api/v2/events` | Unreleased: bounded server-sent change notifications. |
| GET | `/api/v2/intake` | Unreleased: current receiver-local POST request outcome counts. |

History limits are 1–500. Cursors are nonnegative integers and can have holes. A status response does not prove the source is reachable. Snapshot communication is explicitly unavailable.

## Ingestion routes

`POST /v1/logs` and `POST /v1/metrics` accept only the allowlisted exporter scope-v1 OTLP HTTP JSON subset from the configured namespace and bound exporter instance. Maximum body: 2 MiB. No protobuf, compression, or traces. This is not a general OTLP collector.

| Status | Meaning |
| --- | --- |
| 200 | Accepted; `{}` after the transaction commits. An empty supported batch or duplicate need not add a journal row. |
| 400 | Unsupported/malformed telemetry or invalid read query. |
| 403 | Local request guard rejected the request. |
| 404 | POST path is not a supported OTLP signal route. |
| 413 | Invalid or excessive body length. |
| 415 | Unsupported media type or encoding. |
| 503 | Journal unavailable. |

No route launches agents or writes OpenRig queues. Public documentation contains no interactive console connected to the local receiver.

### Intake error details — unreleased

Rejected POST requests retain their existing HTTP status and `error` text, with fixed diagnostic fields added:

```json
{"error":"unsupported or malformed telemetry batch","code":"unsupported_scope","stage":"validate","status":400,"retryable":false}
```

The [intake error schema](../../contracts/intake-error.schema.json) defines this additive response. `status` matches the HTTP status; `retryable` follows the pinned exporter's HTTP retry rule (429, 502, 503 or 504), without changing that rule or adding a retry queue. Of the receiver's current error statuses, only 503 is retryable. These fields contain fixed classifications, never submitted values or raw exception text.

| Stage | Codes |
| --- | --- |
| `guard` | `request_forbidden` |
| `route` | `unsupported_signal` |
| `headers` | `unsupported_media`, `invalid_length` |
| `parse` | `malformed_json` |
| `validate` | `invalid_envelope`, `unsupported_scope`, `unsupported_record`, `source_mismatch`, `batch_limit`, `native_payload_invalid`, `invalid_batch` |
| `commit` | `instance_changed`, `native_config_changed`, `journal_unavailable` |

The pinned exporter does not surface these response bodies to the dashboard. A browser snapshot failure and an intake rejection are separate signals. Successful responses remain `{}`; they do not contain a new-record count or a no-record diagnosis.

## Receiver intake counts — unreleased

`GET /api/v2/intake` uses the unchanged read guard and `Cache-Control: no-store`. The [intake schema](../../contracts/intake.schema.json) defines a separate `1.0.0` projection with the receiver `epoch`, process start time `since_ns`, and an initially empty `outcomes` array. It shares the stream's receiver epoch and resets on restart; it is not stored in the journal.

Each row contains fixed `code`, `stage`, `status`, `retryable`, plus `count` and `last_ns`. The 15 rejection tuples above and two success tuples are the complete vocabulary:

| Code | Stage | Status | Retryable | Counted request |
| --- | --- | --- | --- | --- |
| `records_received` | `commit` | 200 | false | Contained normalized legacy or native rows, including exact duplicates. |
| `no_record` | `validate` | 200 | false | Was accepted and normalized to zero rows. |

There are at most 17 rows, sorted by code, stage and status. Counts measure requests from every local client, not newly inserted records or the identity of the configured exporter. Each count saturates at `9007199254740991`; at that value it is a lower bound, and consumers must saturate totals safely as well. Decimal-string `since_ns` and `last_ns` are receiver wall-clock timestamps, not ordering keys. `last_ns` records the latest counted occurrence and can regress with the clock.

A request is counted only after the application handler successfully writes its response to the server socket. That write does not prove client receipt or acknowledgment. A commit followed by a failed response write can leave retained telemetry without a counted request. HTTP-parser failures, stalled/incomplete requests and failed response writes are outside this boundary; GETs never increment counters. Missing outcomes therefore do not prove the absence of committed telemetry. Submitted identifiers, payloads, paths and exception text are excluded.

The dashboard reads this projection independently at startup and every ten seconds while visible, including during replay. Rejected, empty or duplicate requests need not advance the journal counters. Its coverage panel labels the counts as current receiver-local requests and lists fixed rejection types without claiming a latest rejection: clock regression prevents ordering types by `last_ns`. An older receiver's absent route means unavailable, not zero. Diagnostic failures mark only that diagnostic view stale or unavailable; they do not invalidate an otherwise usable observation. See the [adopted intake contract](../design/receiver-intake-diagnostics.md).

## Change notifications — unreleased

`GET /api/v2/events` uses the same loopback request guards as the read API and returns `text/event-stream` with `Cache-Control: no-store`. A named `snapshot` event arrives on connection and whenever the committed journal counters change:

```text
event: snapshot
id: 6de3390d0cfaac5e.123.7
data: {"schema_version":"1.0.0","epoch":"6de3390d0cfaac5e","observation_cursor":123,"native_sample_id":7}

```

The [stream event schema](../../contracts/stream-event.schema.json) describes the JSON data. `epoch` is an opaque receiver-incarnation token that changes on receiver restart. `observation_cursor` is the latest committed legacy cursor. `native_sample_id` is the highest inserted native sample ID, or null before a native sample exists; it is not necessarily the latest admitted sample. Both counters come from one SQLite read. Native-only inserts can change the latter without changing the legacy cursor.

Clients re-read the snapshot API after a notification; the event contains no seat state, payload or evidence of source health. The receiver checks counters at most once per second per stream and sends a named `ping` with data `{}` every five seconds. A ping establishes only that the stream delivered a heartbeat. Exact duplicate or rolled-back writes do not advance committed counters.

At most four streams are admitted per receiver. An excess connection returns 503 with `{"error":"stream capacity reached","code":"stream_capacity"}`. There is no per-client event queue; slow writes have a ten-second socket timeout. Each connection rotates after a 300-second lifetime target, checked between operations rather than enforced as a hard deadline. In-flight database or socket work can delay closure. Rotation releases its stream slot and does not change the receiver epoch. The receiver can also close a stream on connection or journal failure, so consumers must reconnect and resynchronize through a snapshot read. `Last-Event-ID` is ignored: this route offers no notification replay, gap-free delivery or retained event history. Journal replacement beneath a running receiver is unsupported.

## Consumer rules

Preserve string IDs and decimal timestamp/count strings. Follow continuation fields rather than assuming dense cursors. Do not derive source event totals from normalized journal counts. See [observation semantics](../wiki/observation-model.md) for replay caveats and unknown values.

The unreleased clock recovery changes derived legacy metric selection without
changing v1/v2 shapes or raw history. A source timestamp after its own persisted
receipt is permanently excluded. If it belongs to the latest inserted row for a
field, that field stays unknown until a later newly inserted admissible row;
duplicate retries do not clear it. The rule has zero clock-skew allowance and
applies at the selected replay cursor. Intake can still acknowledge and retain
these rows. See [clock admission](../wiki/observation-model.md#clock-admission-and-recovery--unreleased).

## Optional native snapshot

Sentinel 0.5.0 includes `GET /api/v2/snapshot?at=<legacy cursor>`. It wraps the unchanged v1 observation with independently identified native metadata. See [native evidence](native-evidence.md) for availability, scope, replay and enabling rules. Existing v1 shapes remain unchanged. Stream notifications do not add native-only replay cursors or change the legacy `at` selection rules.
