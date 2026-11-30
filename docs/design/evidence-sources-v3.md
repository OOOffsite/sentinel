# Evidence sources v3 wire contract

Date: 2026-11-30. Status: **backend implemented with source/store/HTTP tests for the 0.7.0a0 follow-on; not installed-runtime or UI acceptance.** Reuses the adopted GitHub Actions reader and the independently repaired desktop projection. No simulated source replaces missing evidence.

## Explicit activation

The existing receiver adds optional `--evidence-config FILE`. Without it, no coordinator starts, no source is read, and `/api/v3/evidence` and `/api/v3/events` return the normal guarded 404. The separate configuration is version 1.0.0, binds the exact existing receiver `project_id`, and contains only explicitly selected sources. It never changes the legacy journal configuration digest or native 1.0 contract.

```json
{
  "schema_version": "1.0.0",
  "project_id": "sentinel",
  "sources": {
    "github": {
      "interval_seconds": 300,
      "ttl_seconds": 900,
      "config": "the strict enabled GitHub build configuration object"
    }
  }
}
```

The string above is a placeholder illustrating nesting, not valid source configuration. GitHub's nested configuration remains the exact repository/commit/workflow/run/required-job contract. No credential lookup, token field, workflow execution or arbitrary URL is added. Desktop selection uses its repaired strict local configuration once available; absent sources stay absent. A serial coordinator performs bounded collection off all HTTP request threads. Source polling is independent of browser refresh and respects a returned retry delay.

## `GET /api/v3/evidence[?at=REVISION]`

The route uses the existing Host/Origin/Fetch guards and `no-store`. `at` is an **independent evidence revision**, never a legacy observation cursor. Unknown/negative/future revisions and malformed or repeated query parameters are 400. No source submission route is introduced.

```json
{
  "schema_version": "3.0.0",
  "project_id": "sentinel",
  "cursor": 12,
  "high_watermark": 12,
  "as_of_ns": "1796030000000000000",
  "mode": "current",
  "sources": {
    "github": {
      "binding_epoch": "opaque-epoch",
      "config_digest": "sha256-hex",
      "selection_revision": 9,
      "revision": 12,
      "received_ns": "1796029999000000000",
      "observed_ns": "1796029998990000000",
      "ttl_seconds": 900,
      "state": "current",
      "admission": "current",
      "error": null,
      "payload": {}
    },
    "desktop": null
  }
}
```

The example omits the domain payload's required fields for readability. `github.payload` is the existing strict GitHub build-evidence 1.0.0 projection. `desktop.payload` is the repaired desktop projection. Never join either domain to a seat, mission or agent using names or timestamps.

Each source is null when unselected at the requested revision. A selected source starts with `state: waiting`, null revision/receipt/observed/admission/error/payload. Its selection revision, binding epoch, digest and TTL remain present. A source sample has `state: current | stale | unknown`, with admission `current | future_clock | clock_regression`. The always-present `error` is null or a fixed `source_unavailable | source_invalid` coordinator failure; such failure has null payload and unknown state. `current` means the **collection** is temporally admitted and within its receipt TTL; the nested payload can still report unavailable, partial, skipped, failure or unknown. The UI must check both levels before presenting a verdict.

The GitHub label is **Selected GitHub build jobs**, qualified by its exact commit/run/attempt. Its selected-job outcome remains distinct from enclosing workflow success, publication, artifact verification and mission readiness. Desktop labels must describe a reported desktop turn using that source's exact privacy/identity contract; no OpenRig node ownership is inferred.

Live receipt age exceeding the persisted TTL yields stale; a wall clock earlier than receipt yields unknown. Source collection time later than receipt is permanently admitted as future_clock/unknown. A collection time or receipt clock below the epoch's prior admitted high-water mark is clock_regression/unknown. Later correctly timed samples can recover. Invalid collections never fall back to presenting an older good row as current. Source timestamps, receiver receipt, and API view time remain separate.

Replay selects the latest selection and sample at or before `at`, evaluated at that revision's persisted receipt time. Source revisions include selection changes as well as samples. Changes to run/commit/project-bound source configuration create a fresh binding epoch and waiting state; old epochs/history remain readable and the legacy journal remains usable. Returning to an earlier selection creates a new epoch rather than resurrecting its old current sample. Reads return at most one bounded sample per domain; no automatic history deletion is added.

The browser may continue showing these domains as **current source evidence** during legacy observation replay, with a visible label. It must not submit the legacy slider cursor as this endpoint's `at` parameter. Independent source-history navigation is optional UI follow-on; the API preserves it.

Desktop payloads retain the repaired reader's `sentinel.desktop-evidence/1` contract and explicit thread binding. Captured observation time is distinct from adapter read time: nested capture ages/freshness are recomputed against the API view time. Future capture at receipt stays unknown permanently for that sample; per-thread capture regressions cannot replace a newer admitted capture. Periodic reads of an old file do not refresh the reported turn evidence. Reads disclose neither source paths nor raw collector errors.

Rejected future desktop capture times are quarantined per binding epoch and thread in the journal. Rereading the identical capture after clock catch-up, including after restart, cannot promote it: recovery requires a new correctly timed capture. Each bounded collection records an independent receipt/revision, even when provider facts repeat, so revalidation and source history remain distinguishable. History has no automatic deletion policy. Strict adapter-projection checks run before persistence; malformed injected projections become a fixed source_invalid error sample instead of an invalid API response.

## `GET /api/v3/events`

Named `snapshot` notices contain exactly:

```json
{"schema_version":"3.0.0","epoch":"receiver-incarnation","observation_cursor":100,"native_sample_id":7,"evidence_revision":12}
```

This route shares the existing four-stream semaphore, request guards, five-second ping, one-second counter re-read, socket timeout and stream rotation with v2. Its event ID adds evidence revision. A source-only committed change therefore invalidates the UI without altering legacy/native counters. Epoch changes require complete readback. Notices are invalidations, not telemetry or replay; Last-Event-ID remains ignored. `/api/v2/events` keeps its original strict schema and does not acquire extra fields.

## `GET /api/v3/coverage`

This compact guarded/no-store route is always available, including when optional source collection is disabled. [coverage-v3.schema.json](../../contracts/coverage-v3.schema.json) is the shared contract for Sentinel and the separately bound OpenRig proxy/card. One SQLite read transaction captures receiver `project_id`, `namespace`, observation/native/evidence counters, retained observation count, configured roster/binding counts and observed/bound-observed identity counts. These remain separate scopes; they imply no rig identity, ownership join, activity ratio, health verdict or liveness proof.

The strict flat fields are `schema_version:1.0.0`, `receiver_epoch`, `module_version`, `project_id`, `namespace`, `captured_ns`, `ttl_seconds`, `configured_roster_count`, `configured_binding_count`, `retained_observation_count`, `observed_identity_count`, `bound_observed_identity_count`, `observation_cursor`, `native_sample_id`, `last_received_ns`, `evidence_revision`, and ordered `domains` entries for github then desktop. Each domain has exactly `id`, `state`, `reason_code`, `revision`, `last_observed_ns`, `last_received_ns`.

Domain states are disabled, waiting, current, partial, stale, unknown or unavailable. Fixed reason codes are not_configured, awaiting_sample, stale, partial_coverage, future_clock, clock_regression, source_invalid, source_unavailable, or null. Source wrapper temporal state is authoritative; nested desktop capture staleness/unknown and missing configured observations can only narrow availability. Desktop `last_observed_ns` is **adapter-read/projection time**, never the native capture age. No build outcomes, thread IDs, source paths, free-form errors, credentials or opaque payloads are exposed here. The route does no network/source-file read.

## Remaining qualification

Source coordinator lifecycle, transactional revisions/selection changes, clock admission, replay, schema generation, v2/v3 shared capacity, source-only notifications, local request guards, privacy, feature-off compatibility, installed resources and actual rendered source state must be verified before calling the integrated feature accepted. Source collection failures use safe fixed classifications and never persist exception text or credentials. No runtime installation or consumer activation is implied by this contract.
