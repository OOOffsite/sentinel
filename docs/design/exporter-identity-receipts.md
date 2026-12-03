# Exporter identity receipts

Introduced in **0.8.0a0**; see the [release record](../guides/release-0.8.0a0.md). This feature prepares private
identity evidence for review. It does not register a project, apply bindings,
migrate a journal or establish that Sentinel received an observation. The
historical 0.7.0a0 package does not include it.

## The missing identity link

Native registration returns immutable node IDs. With `--pseudonymize-seats`, the
upstream exporter sends different, checkpoint-bound IDs. Sentinel's configuration
maps the **exported** ID to a declared roster seat; copying a native ID into that
mapping can leave actual observations unmapped. Names and roster order cannot
repair the join.

The pinned exporter computes the pair inside `sampleSeatInventory`, then returns
metrics and checkpoint state without the raw-to-exported mapping. Its diagnostic
callback and transaction result do not expose that pair. Sentinel's native
wrapper already owns an optional collection step, imports the exact upstream
pseudonymization helper and reads the existing checkpoint. The receipt reuses it.

```text
Existing exporter cycle
  ├─ original queue/seat sample → original OTLP transaction/checkpoint
  └─ optional native cadence, after pending replay has cleared
       source + checkpoint boundary
         → exact-rig node inventory → upstream identity helper
       source + checkpoint boundary
         → private mapping receipt → consumer/operator review
                                      ↓ independent corroboration
                              retained receiver metric rows
```

The second branch is a **separate identity sample**. It cannot recover the exact
previous seat sample, prove delivery or establish current activity. Original
exporter checkpoint ownership, retry and source selection remain unchanged.

## Reuse decision and ownership

Review date: 2026-12-03. This extends [ADR-S01](../INTEGRATION.md) and the
[integration upgrade plan](integration-upgrade-plan.md) using existing code and
Node's standard library. No new dependency or exporter controller is needed.

| Candidate | Source finding | Decision |
| --- | --- | --- |
| Exporter return/diagnostic interface | Neither returns the raw/exported pair from the delivered sample. | Unavailable for this identity join. |
| Native telemetry events or tenures | They do not expose the exporter-owned HMAC mapping. | Insufficient. |
| Existing Sentinel native wrapper | Already imports the byte-pinned helper, reads the checkpoint and brackets source reads. | Adopt for a separate, explicitly labeled mapping sample. |
| New upstream identity callback | The original sample point has both IDs, but exposing them requires a supported upstream contract and sample/transaction identity. | Defer until original-sample custody is required. |
| Consumer salt access, vendored exporter or second sampling controller | Expands secret custody or duplicates lifecycle ownership. | Reject. |

These are compatibility findings, not popularity, security or benchmark scores.
The owner for an exact-sample callback is
[`smota/openrig-telemetry`][exporter-pin], at the validated mapping point in
`sampleSeatInventory`. This feature changes Sentinel's wrapper only. It does not
modify an installed OpenRig daemon or the pinned exporter file.

## Opt-in private artifact

The existing `exporter/native-evidence.mjs` wrapper accepts
`--identity-receipt /absolute/private-directory/identity.json` alongside its
existing `--upstream`, `--evidence-config` and unchanged upstream arguments.
The Python `tools/native_exporter.py` launcher forwards the option. It is off
unless supplied. A source change does not amend a reviewed service declaration.

Choose an existing directory owned by the exporter account with owner-only
permissions. The writer uses a regular mode-0600 file and atomic replacement;
symlinks, hardlinks, unrelated contents, incompatible identity and paths aliasing
the checkpoint or input files are refused. Another identity requires a separately
reviewed destination. The receipt is a current sample, not a history store.
Changing the wrapper/helper source hashes or producer version also requires a
reviewed fresh output path; an older producer's receipt remains historical.

Raw-to-pseudonym pairs are private identity data even without credentials. Do not
publish them in a repository, wiki, logs or OTLP payload. Only the
[closed 1.1 schema](../../contracts/exporter-identity-receipt-v1.1.schema.json) and
fictional examples belong in public documentation.

| Group | Meaning |
| --- | --- |
| Receipt and time | Unique receipt ID, capture interval and bounded freshness deadline. |
| Producer | Wrapper version/source hashes, exact upstream commit and module SHA-256. Compare these provenance claims with the owned producer; they do not authenticate themselves. |
| Binding | Source endpoint, immutable rig, exporter instance, namespace, effective pseudonymization, source host/boot and configuration identity. |
| Mapping | At most 64 validated raw/exported node pairs from the exact rig. |
| Inventory source | Fixed reviewed endpoint contract and source commit, plus the successful response count; this is semantic provenance, not deployed-byte attestation. |
| State/completeness | In 1.1, available with a complete inventory response or unavailable with no mappings. A complete response is not a historical census or proof of liveness. |

The schema identifies the artifact as `kind: derived_identity_mapping`.
`started_ns`, `completed_ns` and `valid_until_ns` are decimal nanosecond strings;
the freshness window ends 30 seconds after completion. Available/partial samples
must have a nonregressing capture interval. An unavailable `clock_regression`
receipt preserves the factual regressed times with no mappings; it is never an
admissible fresh mapping. A cadence longer than 30 seconds naturally leaves gaps
where the previous receipt has expired.

The wrapper applies upstream `pseudonymize(salt, "seat-node", rawId)` only when
the effective mode enables pseudonymization. Otherwise exported ID equals raw
ID. Salt, salt digest, credentials, checkpoint contents, arbitrary source bodies
and raw errors are never emitted.

## Complete responses at the 64-node bound

Receipt **1.1.0** records the reviewed native inventory contract explicitly:

```json
{
  "contract": "openrig.rig-nodes.unpaginated-array/1",
  "reviewed_source_commit": "255fa70888fbcb8f62df3b31c7d3b5e81e2447dc",
  "response_count": 64
}
```

This is the required, closed `inventory_source` object. The contract identifies
`GET /api/rigs/<binding.rig_id>/nodes` at the reviewed OpenRig 0.7.21 pin. The
[route][nodes-route] returns the whole rig array; its [membership query][nodes-query]
has no node limit or pagination, and enrichment preserves membership. The
[pinned exporter][exporter-inventory] rejects arrays larger than 64 rather than
slicing them. A successfully decoded whole response can therefore contain
exactly 64 nodes without being truncated. The number 64 alone is not proof.

Only the bracketed source collection supplies this fixed descriptor; there is no
operator flag that marks an arbitrary array complete. After unique-ID, rig,
source and checkpoint checks, a response with 0 through 64 valid rows yields
`state: available`, `completeness: complete_inventory_response`, and
`response_count` equal to the number of mappings. Oversized arrays, pagination
envelopes, malformed data or failed reads yield no mappings; they are never
trimmed to the first 64. Unavailable 1.1 receipts have `response_count: null`.

Completeness describes membership in that one response/query. It does not prove
membership throughout the capture interval, an atomic snapshot of every enriched
field, historical absence, or permission to remove a binding. The source commit
names the code reviewed for these semantics; the receiver's version string and
the receipt do not authenticate deployed source bytes. Actual operation still
requires a qualified, owned OpenRig/source pairing.

The [original 1.0 schema](../../contracts/exporter-identity-receipt.schema.json)
is preserved: available remains limited to 63 rows, and exactly 64 means partial
with `limit_reached`. Historical 1.0 receipts retain that interpretation. The
new writer emits 1.1 and requires a fresh reviewed output path; it does not
upgrade an existing 1.0 artifact in place. Consumers must explicitly support 1.1
before admitting it. An older strict consumer rejects the new version.

## Capture and failure rules

An established checkpoint is required; upstream's ability to return a new
in-memory identity when its file is absent is insufficient. The source must
satisfy existing exact OpenRig version, rig ID/name and boot checks. Capture
compares checkpoint identity before and after, including internal salt equality.
Changed source, instance, configuration, mode or rig cannot enter an old mapping.

The extra node read shares the native collection's 1.5-second whole-attempt
budget, 500-millisecond request deadline and zero retries. It runs on the existing
seat/native cadence; pending replay and disabled seat sampling suppress it.
There is no background receipt reader or additional loop.

Malformed IDs, wrong-rig rows, conflicting mappings, collisions and exceeded
bounds fail closed. A 1.1 complete-response claim requires the source contract
above; absence cannot prove a seat was removed. A failed attempt cannot refresh a prior success.
Consumers must check state/freshness, including after exporter termination,
unreadable output or backward clock movement. An expired file remains historical.

## Consumer custody and corroboration

After custody and receiver corroboration are established, Sentinel 0.8.0a0
provides [offline binding migrations](configuration-epochs.md) for an existing
journal. That separate library operation previews exact old/new configurations,
preserves original replay epochs, and creates a separate operational config.
The receipt itself still applies no binding. Binding-only changes preserve
checkpoint scope; source/instance/namespace transitions remain separately
reviewed work.

Imported JSON is **unverified**, even when valid and carrying expected hashes.
The consumer needs the explicitly owned wrapper invocation, expected identity
and recorded artifact digest through its existing custody mechanism. Ownership,
private permissions and digests guard against accidental substitution; they do
not authenticate a hostile process running as the same OS account. No signing
or remote trust system is added.

The supported invocation interface is the startup `--identity-receipt` option.
There is no attach, hot-enable, invocation-inspection or custody-registration
command. For an existing exporter with receipts enabled, its authoritative
launch/deployment record must identify approved ownership, launch-time
wrapper/helper/upstream code, checkpoint-bound scope and the designated private
artifact path. Record the current artifact digest through that existing custody
mechanism. Current on-disk hashes and permissions alone do not prove which
invocation produced the file.

If the flag or trustworthy invocation record is absent, producer custody remains
unmet. Enabling receipt generation requires the service owner's separately
authorized change/restart of that exact exporter with its checkpoint preserved.
Do not create a second exporter to fill the gap. `--once` is not an inspection
mode: it executes the original queue/checkpoint transaction before exiting, and
native export sends OTLP logs. A consumer import cannot replace this prerequisite.

Keep these evidence levels separate:

1. Native registration establishes topology under its own authority, not a
   Sentinel observation.
2. A fresh, directly collected receipt provides a binding candidate under local
   producer custody, not delivery proof.
3. Independently match retained receiver metric rows by exported node ID,
   exporter instance **and** namespace. Retain cursor, `received_ns` and
   `observed_ns` with the corroboration.
4. Review bindings under the configuration/journal migration rules. Neither the
   receipt nor corroboration applies them automatically.

Use `/api/v1/history` or `/api/v1/namespaces/<id>/history`. These rows retain
`instance`, `namespace` and metric `data.node_id`. Status, coverage counts and
snapshot IDs alone lack that join. Matching rows prove the exported IDs were
observed from the bound exporter; they do not prove delivery of this separate
mapping sample. Without matching retained rows, keep the candidate uncorroborated.

Unmigrated journals retain the whole-configuration digest guard. SU-03's
[offline interface](configuration-epochs.md) is implemented in 0.8.0a0;
consumer adoption and migration remain separate prerequisites. The `bind`
command changes configuration only and cannot migrate a journal. Changes to
exporter checkpoint identity remain outside the bindings-only interface. A
separately reviewed new journal preserves the original history but does not
migrate its bindings.
The receipt does not repair daemon-wide queue attribution, activity or task
acceptance.

## Verification and delivery

Implementation commit `5651eacd3028564272a88a1940bf2cc1ca011c32` passed 27 focused
exporter tests on Node 24.22.1, using the exact pinned upstream helper. Cases cover
raw/HMAC behavior, secret exclusion, changed identities, bounds/collisions,
private output refusal, stale-success invalidation, cancellation/deadlines and
unchanged disabled/replay behavior. Independent source review found no remaining
blocker. Twelve receiver regression tests also passed on Python 3.12.11; receiver
logic and existing public observation schemas were unchanged.

The receipt schema passes Draft 2020-12 schema validation. Public documentation
and publication checks are part of the accompanying documentation checkpoint.
These are local source/fixture results, not hosted CI, installed artifact
qualification, live project adoption or an actual producer custody receipt.

The 1.1 increment passed 30 focused identity/native exporter tests on Node
24.22.1 with the exact pinned helper and no skips. Independent code/schema
review found no remaining material blocker. Separate checks of emitted fictional
receipts passed eight positive schema cases, eight cross-version refusals, eight
invalid-shape refusals and ten semantic refusal cases. The 1.0 schema bytes
match the prior source. Source/schema hashes were unchanged during qualification.

Consumers need semantic validation as well as JSON Schema: in particular,
`inventory_source.response_count` must equal `mappings.length` for available
receipts. Schema shape validation alone does not establish that cross-field
relationship, custody or freshness.

Version impact: private receipt schema 1.1.0 introduced with 0.8.0a0, with the original 1.0.0 schema and historical interpretation preserved.
Existing observation/configuration/native schemas stay unchanged. Live
collection, consumer custody, receiver corroboration and binding
migration require independent evidence. Wiki deployment and package publication
remain separate release steps.

[exporter-pin]: https://github.com/smota/openrig-telemetry/blob/1beecce96befec880a93f60b11d83b44d7347620/telemetry-otlp.mjs
[exporter-inventory]: https://github.com/smota/openrig-telemetry/blob/1beecce96befec880a93f60b11d83b44d7347620/telemetry-otlp.mjs#L1145
[nodes-route]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/sessions.ts#L158
[nodes-query]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/node-inventory.ts#L820
