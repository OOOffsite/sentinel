# Receiver intake diagnostics

Status: adopted implementation contract, 2026-11-30; implementation and acceptance
are tracked separately. These operational counters describe requests handled by
this receiver. They are not producer identity, delivery receipts or telemetry.

## Response and scope

`GET /api/v2/intake` uses the unchanged local read guard and `Cache-Control:
no-store`. Its separately versioned response contains `schema_version: "1.0.0"`,
the same receiver-incarnation `epoch` used by notifications, `since_ns` as a
decimal wall-clock string, and `outcomes`, initially an empty array.

Each outcome has fixed `code`, `stage`, `status`, `retryable`, `count`, and
`last_ns` fields. Only existing intake error tuples and these success tuples are
allowed:

| Code | Stage | Status | Retryable | Meaning |
|---|---|---:|---|---|
| `records_received` | `commit` | 200 | false | Request contained normalized legacy or native rows, including exact duplicates |
| `no_record` | `validate` | 200 | false | Accepted request normalized to zero rows |

Count **requests**, never newly inserted rows. Preserve the accepted input set,
HTTP classifications, `{}` success response, exporter retry rule and checkpoint.
An empty successful export remains successful. Every local client contributes;
these counters cannot identify the configured exporter.

## Completion boundary

Increment once after the application handler successfully writes its response to
the server socket. This does not establish client receipt or acknowledgment. A
database commit may precede a failed response write; that request is uncounted
here, and the exporter may retry its already committed batch.

Coverage includes application POST guard, route, header, parse, validation and
commit paths. HTTP-parser failures, stalled/incomplete requests and failed
response writes are outside that boundary. GET requests never increment counters.
Missing outcomes therefore do not establish absence of committed telemetry.

## Bounds and concurrency

Use one lock for increments and coherent snapshot copies, never while doing
database or socket work. Rows use only fixed outcome tuples and deterministic
ordering by code, stage and status. No submitted identifiers, paths, payloads or
exception text enter this projection.

Each count saturates at JavaScript's maximum safe integer, `9007199254740991`;
that value is a lower bound. Browser totals must also saturate safely. Wall-clock
`since_ns` and `last_ns` can regress. The latter records the latest counted
occurrence, not the maximum observed timestamp. Counts follow handler completion
order and reset with the receiver epoch; they are not journal history.

## Browser behavior

Read independently at startup and every ten seconds, including during replay:
rejections need not advance committed notification counters. Label diagnostics
as **current receiver-local requests** so they cannot be confused with the
selected historical observation. Show request, rejected and empty counts and
fixed recent rejection details with their scope limits.

An absent legacy endpoint means unavailable, not zero. A transient diagnostic
read failure leaves a stale or unavailable diagnostic view with a safe reason;
it must not invalidate an otherwise usable observation snapshot. Validate the
strict response before display and never render arbitrary response text.

## Acceptance

Verify concurrent successes/rejections and coherent reads; duplicate, native-only
and empty requests; fixed vocabulary/privacy; epoch reset; failed response write
after a retained commit; excluded parser/stalled cases; uncounted GETs; unchanged
guards/statuses; clock regression and saturation. Verify browser independence,
replay labeling, legacy absence and exact packaged contracts. No persistent
schema or journal migration is needed for these process-lifetime counters.
