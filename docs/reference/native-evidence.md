# Optional native metadata evidence

Sentinel 0.5.0 includes a bounded native metadata projection to the existing pinned exporter process. It does not replace the upstream exporter or OpenRig's queues, agent control, or harness integrations. It supports the inspected OpenRig 0.7.21 API surface only. Installation does not enable collection.

## Contracts and source boundaries

Observation/configuration contract 1.1.0 and simulation contract 1.0.0 remain unchanged. The additive `sentinel.openrig.native` OTLP scope (version `1`) accepts one `sentinel.native.snapshot` record whose sole attribute, `sentinel.native.payload`, contains strict native-evidence 1.0.0 JSON. Resource namespace and instance must match the existing journal. Unknown fields, duplicate JSON keys, conflicting identities, invalid timestamps and oversized arrays are rejected before any batch is committed.

`GET /api/v2/snapshot?at=<observation cursor>` returns the unchanged v1 observation plus a separately identified native sample. Existing v1 endpoints retain their response shapes, including `communication_available: false`.

| Domain | Native source and retained facts | Limits |
| --- | --- | --- |
| Transport | Name-scoped retained outbox, at most 100 records; pseudonymized receipt/address IDs; recorded and delivery timestamps; native delivery state | Rig ID/name mapping and source boot checked before and after sampling. Recorded addresses are not immutable seat identities. No mesh edges or cross-pod matrix; no message bodies, total traffic, read or acceptance claims. |
| Health | `/api/health` with explicit immutable rig scope; returned rows must match that scope | Rig-scoped episodes only, not seat/mission/instance coverage. Source-global coverage and evaluation remain labeled separately. Project evaluation is unavailable; empty rows never mean a healthy fleet. |
| Missions | Original declared mission count | Global slices are not bound to the project by generic mission IDs. Collection is disabled with `mission_scope_unverified`; indexed coverage and acceptance are unavailable. |
| Build | No supported source | Verdict unavailable. |

Mission collection is disabled in this projection; this is not a claim that
OpenRig has no project-proof producer. Review of installed OpenRig 0.7.21 found
`/api/proof` routes with explicit catalog project/root selection. The
[compatibility refactor plan](../design/openrig-compatibility-refactor-plan.md)
proposes an independently bound proof projection and separate versioned contracts.
It is not implemented or accepted for live collection. Project readiness and
current requirement acceptance would remain distinct from generic completion or
a CI/build verdict; no proof fields may be added to the current strict native
1.0.0 envelope or its pinned configuration digest without a new reviewed contract.

The native outbox's `tsDispatched` is populated at record creation. The normalized name is therefore `recorded_ns`, not dispatch time. Recorded/delivered histogram bins count retained receipts in the preceding hour, anchored to the sample's source observation time. They are lower bounds, not rates or continuous history. HMAC identifiers use the existing private salt and pinned upstream 32-character output with separate native domains. No raw body, address, proof, path, evidence text or current-owner join leaves the projection.

Health `scope` is `rig`; `coverage_scope` is `source_global`. `source_evaluated_ns` and each coverage entry's evaluation describe the source globally. `evaluated_ns` remains null because a project-wide assessment is not exposed. Row freshness is retained independently of HTTP sample freshness. Detector and coverage identifiers are bounded opaque tokens, never explanations or assurance labels.

## Journal and replay

Native samples live in separate `native_samples`/`native_epochs` tables in the existing SQLite journal. Legacy rows and cursors do not change. The first valid native sample pins the separate evidence configuration digest; scope changes require explicit migration review, not editing the existing config version or checkpoint.

Each insert captures `MAX(records.seq)` under the same immediate write transaction. Replay requires this anchor to precede the selected legacy cursor and the native receipt time to be at or before that cursor's receipt. Cursor zero is empty. Reads use one consistent SQLite snapshot. No later insert can displace evidence in an already selected legacy cursor, even under receiver clock rollback. Live native samples can be newer than the legacy cursor and carry their own sample IDs.

Selection uses the latest unique admitted sample ID, including explicit failures. Persisted admission flags retain clock regressions, future clocks, unknown boots and known retired boots. Source time is compared with the cumulative valid high-water mark for the current boot; future-invalid samples cannot poison it. A verified previously unseen boot is a discontinuity. Native polling cannot prove complete boot history or distinguish a previously unseen delayed old boot; no such continuity claim is made.

Exact envelope retries deduplicate without changing their receipt, sample ID or anchor. A newly sampled timestamp is a new observation. Native delivery is best effort and has no separate durable retry queue. Historical completeness remains unknown.

The unreleased receiver's [change stream and intake diagnostics](api.md) are
separate operational signals. A stream notification reports the highest inserted
native sample ID, which can include samples excluded by admission. Intake counts
requests, including duplicate native payloads, after the response is written to
the server socket. Neither signal changes native admission or proves fresh source
evidence, client receipt or complete delivery.

## Exporter reuse and enabling

The packaged `atlas_sentinel.tools.native_exporter` launcher runs the packaged Node module alongside the exact external upstream module in one process. It verifies upstream SHA256 `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7` before importing its public builders, checkpoint functions and original queue/seat transaction.

Use reviewed Node 22/24 and an evidence config conforming to `native-evidence-config.schema.json`: schema version, verified immutable rig ID, native rig name, and original declared mission IDs. Keep the original upstream flags and checkpoint unchanged:

```bash
python -m atlas_sentinel.tools.native_exporter --node /path/to/node \
  --upstream /path/to/pinned/telemetry-otlp.mjs \
  --evidence-config /path/to/reviewed-native-config.json \
  --source http://127.0.0.1:7434 --rig VERIFIED_RIG_ID \
  --endpoint http://127.0.0.1:8766/v1/logs --namespace YOUR_NAMESPACE \
  --checkpoint /path/to/existing/checkpoint.json \
  --signals logs,metrics --start latest --pseudonymize-seats \
  --poll-ms 2000 --seat-poll-ms 5000
```

The original transaction always runs first and remains the only checkpoint writer. Existing pending upstream transactions take priority. Native collection follows the enabled seat cadence, with a 1.5-second total collection/delivery budget, 500ms request bound and zero native retries. Explicit `sampleSeats=false` disables it. Native failures do not alter the upstream failure ledger or restart policy. The original exporter can still stop on source failure; operational recovery must inspect its preserved checkpoint.

Before enabling, back up the journal through SQLite backup, preserve a protected checkpoint copy, verify the wheel and upstream hashes, and review the exact source binding. Switch only the monitor and exporter. Verify advancing original observations and native sample IDs, legacy prefix integrity, unchanged instance/salt/config, and actual rendered states. Keep the prior wheel and upstream-only invocation available for rollback; never clear the journal or checkpoint to make a migration pass.
