# HTTP API

[Open the interactive reference](../../site/api/index.html) for rendered schemas,
example responses and fixture request testing. The [explorer guide](../guides/api-explorer.md)
explains state scenarios and how to test a real local receiver separately.

The local receiver defaults to `http://127.0.0.1:8766`. It trusts the local OS account. Browser guards are not authentication; do not expose it remotely.

Download the [OpenAPI 3.1 specification](../../contracts/openapi.json). Schema references are served beside it; the [contract catalog](contracts.md) explains compatibility.

The v1/v2 features below are available in 0.6.0 and later. The additive v3 source
and coverage routes shipped in **0.7.0a0**. See the [release acceptance record](../guides/release-0.7.0a0.md)
for installed-package and browser checks; deployed consumer verification remains separate.

## Read routes

The local application is served at `/`; `/simulation.html` is the separately labeled simulation. Both load the packaged shared components and stylesheet through an exact `/assets/` allowlist. The live and simulation adapters have separate data sources. Asset routes use the local read guards, explicit JavaScript/CSS media types and `nosniff`; they do not expose arbitrary package files or directories.

Since 0.6.0, the receiver also permits user-activated top-level navigation to those two HTML documents from another site. This exception requires an allowed Host, no Origin, and `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document`, `Sec-Fetch-User: ?1`. It does not admit cross-origin API, asset, event-stream, subframe or POST access. HTML responses include `Cross-Origin-Opener-Policy: same-origin`.

Since 0.6.0, each receiver pins its HTML and packaged asset bytes at startup. Replacing files does not update a running receiver. An asset absent at startup returns 503 until a coordinated receiver restart, even if that file subsequently appears. See [consumer upgrades](../guides/operations.md#upgrade-a-running-consumer).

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
| GET | `/api/v2/events` | Since 0.6.0: bounded server-sent change notifications. |
| GET | `/api/v2/intake` | Since 0.6.0: current receiver-local POST request outcome counts. |
| GET | `/api/v3/coverage` | Since 0.7.0a0: compact current coverage, available with source collection off. No query parameters. |
| GET | `/api/v3/evidence` | Since 0.7.0a0: current independently selected source evidence; requires evidence configuration. |
| GET | `/api/v3/evidence?at=N` | Replay at independent evidence revision N, not legacy observation cursor N. |
| GET | `/api/v3/events` | Since 0.7.0a0: source-aware invalidation stream; requires evidence configuration. No query parameters. |

History limits are 1–500. Cursors are nonnegative integers and can have holes. A status response does not prove the source is reachable. Snapshot communication is explicitly unavailable.

## Shared namespace reads — since 0.8.0a0

Sentinel `0.8.0a0` includes an explicit shared receiver. It uses one
journal per registered namespace and preserves the existing response schemas.
Start it through the [namespace CLI](../design/namespace-vertical-slice.md);
the published single-project receiver does not infer this mode.

| Method | Route | Projection |
| --- | --- | --- |
| GET | `/api/v1/namespaces/{namespace}/status` | Namespace journal status. |
| GET | `/api/v1/namespaces/{namespace}/roster` | Declared namespace seats. |
| GET | `/api/v1/namespaces/{namespace}/history?after=0&limit=100` | Retained observations with namespace-local continuation. |
| GET | `/api/v2/namespaces/{namespace}/snapshot?at=N` | Existing native-aware snapshot at that namespace's observation cursor; omit `at` for current. |
| GET | `/api/v3/namespaces/{namespace}/coverage` | Current coverage derived from that namespace's store. No query parameters. |

Namespace IDs match `[a-z][a-z0-9-]{0,62}` exactly. Unknown namespaces and
unsupported route/version combinations return 404; encoded IDs do not select a
different namespace. History and snapshot query rules remain unchanged. A cursor
from one namespace is not a cursor into another. The existing v1 namespaced
snapshot and notification routes remain available as described in the
[vertical slice](../design/namespace-vertical-slice.md).

The published `0.8.1a0` alpha adds the following source-parity routes. They were
not part of the `0.8.0a0` artifact. See the [release record](../guides/release-0.8.1a0.md)
for package evidence and remaining deployment qualification.

| Method | Route | Projection |
| --- | --- | --- |
| GET | `/api/v2/namespaces/{namespace}/intake` | Completed POST outcomes attributed to this namespace; current process only. |
| GET | `/api/v3/namespaces/{namespace}/evidence?at=N` | Configured independent sources at their own evidence revision; omit `at` for current. |
| GET | `/api/v3/namespaces/{namespace}/hooks?limit=100` | Current project hook metadata; limit 1–250, no replay. |
| GET | `/api/v2/namespaces/{namespace}/events` | Sustained observation/native invalidation stream. |
| GET | `/api/v3/namespaces/{namespace}/events` | Sustained source-aware invalidation stream. |

Registry `1.1.0` explicitly binds each optional source configuration and hook
directory; registry `1.0.0` stays supported unchanged. Evidence/v3 events and hooks
return 404 when their source is unconfigured. Namespace streams include the
exact `namespace`, rotate within 300 seconds and ping every five seconds. They
have no event replay queue: reconnect and read the current snapshot. The server
allows 32 concurrent requests, 16 streams overall and eight streams per namespace,
with ten-second socket deadlines. Saturation returns 503. Intake counts cover
completed responses after a valid namespace/signal route is selected; requests
rejected before routing and disconnected peers have no attributed outcome.

The [MCP adapter](mcp.md#receiver-modes) selects these projections only with
explicit `--mode shared`; its project, namespace and receiver origin stay fixed
at startup. Coverage describes retained/configured evidence, not source health,
remote authorization or fleet capacity. In particular, a namespace may contain
daemon-wide upstream queue or native evidence; namespace registration does not
establish that every retained record belongs exclusively to that project.

## Receiver binding state — unreleased source

This heading preserves the development record's link anchor; the read now ships
in **0.8.1a0**. It adds `GET /api/v3/binding-state` and
`GET /api/v3/namespaces/{namespace}/binding-state`. These current-only reads join
the applied configuration generation/digest and binding map with original
per-field observation provenance in one guarded transaction. Every query string
is rejected. Responses contain at most 128 applied bindings and at most 2 MiB of
encoded JSON; bound, unobserved nodes remain explicit.

These routes were **not in the 0.8.0a0 artifact** and remain outside the
MCP tools. They establish receiver mapping and retained evidence,
not owner-qualified native identity. See the
[binding-state contract and refusal rules](../design/receiver-binding-state.md)
before using a response to decorate a declaration graph.

## Ingestion routes

`POST /v1/logs` and `POST /v1/metrics` accept only the allowlisted exporter scope-v1 OTLP HTTP JSON subset from the configured namespace and bound exporter instance. Maximum body: 2 MiB. No protobuf, compression, or traces. This is not a general OTLP collector.

In the shared receiver, use
`POST /namespaces/{namespace}/v1/logs` and
`POST /namespaces/{namespace}/v1/metrics`. The pinned exporter requires the
configured endpoint to end in `/v1/logs` and derives the metrics sibling from
that prefix. The original `/v1/namespaces/{namespace}/logs` and `/metrics`
routes remain aliases into the same journal and deduplication boundary; they are
not valid `--endpoint` values for that exporter. Both route forms require the
payload namespace to match the explicit registered namespace. Query parameters,
encoded identifiers, extra path segments and traces are rejected.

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

### Intake error details — available since 0.6.0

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

## Receiver intake counts — available since 0.6.0

`GET /api/v2/intake` uses the unchanged read guard and `Cache-Control: no-store`. The [intake schema](../../contracts/intake.schema.json) defines a separate `1.0.0` projection with the receiver `epoch`, process start time `since_ns`, and an initially empty `outcomes` array. It shares the stream's receiver epoch and resets on restart; it is not stored in the journal.

Each row contains fixed `code`, `stage`, `status`, `retryable`, plus `count` and `last_ns`. The 15 rejection tuples above and two success tuples are the complete vocabulary:

| Code | Stage | Status | Retryable | Counted request |
| --- | --- | --- | --- | --- |
| `records_received` | `commit` | 200 | false | Contained normalized legacy or native rows, including exact duplicates. |
| `no_record` | `validate` | 200 | false | Was accepted and normalized to zero rows. |

There are at most 17 rows, sorted by code, stage and status. Counts measure requests from every local client, not newly inserted records or the identity of the configured exporter. Each count saturates at `9007199254740991`; at that value it is a lower bound, and consumers must saturate totals safely as well. Decimal-string `since_ns` and `last_ns` are receiver wall-clock timestamps, not ordering keys. `last_ns` records the latest counted occurrence and can regress with the clock.

A request is counted only after the application handler successfully writes its response to the server socket. That write does not prove client receipt or acknowledgment. A commit followed by a failed response write can leave retained telemetry without a counted request. HTTP-parser failures, stalled/incomplete requests and failed response writes are outside this boundary; GETs never increment counters. Missing outcomes therefore do not prove the absence of committed telemetry. Submitted identifiers, payloads, paths and exception text are excluded.

The dashboard reads this projection independently at startup and every ten seconds while visible, including during replay. Rejected, empty or duplicate requests need not advance the journal counters. Its coverage panel labels the counts as current receiver-local requests and lists fixed rejection types without claiming a latest rejection: clock regression prevents ordering types by `last_ns`. An older receiver's absent route means unavailable, not zero. Diagnostic failures mark only that diagnostic view stale or unavailable; they do not invalidate an otherwise usable observation. See the [adopted intake contract](../design/receiver-intake-diagnostics.md).

## Change notifications — available since 0.6.0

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

The 0.6.0 clock recovery changes derived legacy metric selection without
changing v1/v2 shapes or raw history. A source timestamp after its own persisted
receipt is permanently excluded. If it belongs to the latest inserted row for a
field, that field stays unknown until a later newly inserted admissible row;
duplicate retries do not clear it. The rule has zero clock-skew allowance and
applies at the selected replay cursor. Intake can still acknowledge and retain
these rows. See [clock admission](../wiki/observation-model.md#clock-admission-and-recovery--available-since-060).

## Optional native snapshot

Sentinel 0.5.0 includes `GET /api/v2/snapshot?at=<legacy cursor>`. It wraps the unchanged v1 observation with independently identified native metadata. See [native evidence](native-evidence.md) for availability, scope, replay and enabling rules. Existing v1 shapes remain unchanged. Stream notifications do not add native-only replay cursors or change the legacy `at` selection rules.

## Optional evidence and coverage — available since 0.7.0a0

All three v3 routes use the existing local Host/Origin/Fetch Metadata guards and
`Cache-Control: no-store`. A failed guard returns 403. There is no source submission
route, browser credential path or provider request inside a read handler.

Without `--evidence-config`, `/api/v3/evidence` and `/api/v3/events` return the
normal guarded 404. `/api/v3/coverage` remains available and reports unconfigured
source domains explicitly. Evidence configuration is independent of legacy
journal configuration and must match its receiver project; see the
[CLI example](cli.md#synthetic-configuration-validation-without-activation).

### Current coverage

`GET /api/v3/coverage` accepts no query parameters; a nonempty query returns 400.
The [coverage schema](../../contracts/coverage-v3.schema.json) is version 1.0.0,
despite the route's v3 namespace. It contains receiver/project/namespace identity,
capture time and TTL, legacy/native/evidence counters, retained observation count,
configured roster/binding counts, observed/bound-observed identity counts, and
ordered `github` then `desktop` domain summaries. These are separate scopes;
their counts are not interchangeable or a fleet-health/activity percentage.

Each domain has exactly `id`, `state`, `reason_code`, `revision`,
`last_observed_ns` and `last_received_ns`. States are `disabled`, `waiting`,
`current`, `partial`, `stale`, `unknown` or `unavailable`, with bounded fixed
reasons. For desktop, `last_observed_ns` is adapter-read/projection time, not the
age of a reported turn's native capture. Nested capture freshness can only narrow
availability. Coverage carries no build outcome, thread ID, source path,
credential, free-form error or domain payload. It gathers neither desktop reports
nor GitHub results; it reads the receiver's retained state.

An isolated OpenRig proxy/card uses this same coverage contract with a separate
explicit binding. That UI patch passed isolated validation and is not an installed
upstream feature, automatic rig join or proof of consumer adoption.

### Independent evidence revisions

`GET /api/v3/evidence` returns envelope 3.0.0 with `project_id`, `cursor`,
`high_watermark`, `as_of_ns`, `mode` and `sources`. The `github` and `desktop`
entries are null when unselected. A selected entry includes binding epoch, digest,
selection revision, sample revision, receipt/source time, TTL, state, admission,
fixed error and its bounded payload. See [the schema](../../contracts/evidence-v3.schema.json).

The only supported query is one canonical nonnegative integer `at` value. Blank,
signed, repeated, malformed or unsupported query parameters and a revision beyond
the high watermark return 400. Revision zero represents the empty history.
Selection changes and source samples advance this independent sequence without
moving the legacy observation cursor. Changed bindings start a fresh epoch and
waiting state; previous selections/history remain available for evidence replay.

Outer `current` means collection admission and receipt TTL are satisfied. It
does not imply nested success: GitHub may still be pending, failed, skipped,
partial or unavailable, while desktop capture can be stale or unknown. A fixed
`source_unavailable` or `source_invalid` coordinator error has null payload and
unknown state. Future or regressing samples do not revive an older success as
current. Desktop capture time stays distinct from adapter-read and receipt times;
rereading an old file cannot freshen the reported turn.

GitHub means **Selected GitHub build jobs** for its exact repository, commit,
workflow, run and attempt. It is not the enclosing workflow/release verdict or
artifact verification. Desktop means reported turn metadata from a separately
trusted publisher, not process liveness or OpenRig ownership. The receiver reads
an explicitly selected file; this API does not invoke the desktop host API or
collect screen, terminal or prompt content. Source digests and identity checks do
not authenticate an untrusted publisher.

Evidence replay evaluates the selected source revision at its persisted receipt
time. While the browser's legacy slider is replaying observations, these source
panels may continue to show clearly labeled **current source evidence**. Consumers
must not send that legacy cursor as the v3 `at` value. Source-history navigation
is a separate capability, not implied by the legacy slider.

### Source-aware notifications

`GET /api/v3/events` accepts no query parameters; with configuration enabled, a
nonempty query returns 400. Its named `snapshot` data has schema 3.0.0 and exactly
`epoch`, `observation_cursor`, `native_sample_id` and `evidence_revision` beside
`schema_version`. See [the v3 stream schema](../../contracts/stream-event-v3.schema.json).

V2 and v3 share four stream slots, five-second pings, one-second counter checks,
socket limits and the 300-second rotation target. A source-only commit changes
the evidence revision and prompts readback without invented telemetry. Receiver
epoch changes require a complete readback. These are invalidations, not event
history: `Last-Event-ID` remains ignored. V2 stream fields stay unchanged.

Read the [0.7.0a0 guide](../guides/release-0.7.0a0.md),
[source contract](../design/evidence-sources-v3.md) and
[performance follow-up](async-performance.md) before qualifying the optional
feature. Endpoint implementation is separate from final acceptance or publication.


## Independent hook evidence — since 0.8.0a0

`GET /api/v3/hooks?limit=20` reads the explicitly configured `--hook-dir` journal.
Limit defaults to 100 and must be an integer from 1 through 250; duplicate,
unknown and empty parameters are rejected. The project and namespace must match
the receiver configuration. No capture or journal pruning occurs during a read.

- `200`: a closed [hook evidence response](../../contracts/hook-evidence.schema.json),
  including absent/current/stale/unknown state and bounded receipt metadata.
- `400`: invalid query.
- `403`: the receiver's local request guard refused the request.
- `404`: no hook directory configured.
- `503`: source/binding is invalid; no event contents are trusted.

Hooks do not advance the native observation cursor or evidence-v3 revision, and
have no SSE invalidation or replay contract. Poll explicitly only when needed.
Recent receipt means a hook ran; liveness, task completion and OpenRig identity
remain unverified. See [guided setup](../guides/guided-setup.md) for privacy,
retention, configuration and removal.


## Optional v4 domains — 0.8.1a0 candidate

This heading preserves its existing link anchor. These optional domains ship
in the published **0.8.1a0 alpha**; configuration and live adoption remain explicit.

| Single-project route | Query | Response schema |
| --- | --- | --- |
| `/api/v4/tasks` | Optional `at` | `sentinel.task-evidence-snapshot/1` |
| `/api/v4/task-history` | `after`, `limit` (1–100) | Independent task history |
| `/api/v4/fleet` | Optional `at` | `sentinel.fleet-snapshot/1` |
| `/api/v4/fleet-history` | `after`, `limit` (1–100) | Independent fleet history |
| `/api/v4/recovery` | Optional `at` | `sentinel.recovery-snapshot/1` |
| `/api/v4/recovery-history` | `after`, `limit` (1–100) | Independent manager receipt history |
| `/api/v4/metric-details` | `after`, `limit` (1–100) | `sentinel.metric-details-history/1` |
| `/api/v4/archive` | None | Archive catalog/retention status |

Shared paths insert `/namespaces/{namespace}` after `/api/v4`. All are opt-in;
unconfigured domains return404, invalid/duplicate/foreign query fields return400
and unavailable journals/bounded archive failures return503. Optional `at` is the
selected domain's revision, never the ordinary observation cursor. Recovery
replay freshness describes the historical receipt. Fleet replay cannot offer
current native navigation. Archive status does not verify every cold object;
queries verify the required objects and fail explicitly if unavailable.

The [gateway](../guides/authenticated-gateway.md) requires daemon-wide grants
for raw fleet, archive, metric detail and daemon histories. Project-only task
reads use a separate restricted schema. Project-bound recovery receipts do not
establish present service activity. There are no native control routes.
