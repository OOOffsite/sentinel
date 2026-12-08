# Contracts and specifications

The package version, observation contract, initialization contract, and preserved simulation format are separate versioned surfaces. Documentation changes do not migrate runtime journals.

This catalog covers the **published 0.8.1a0 alpha**, including the preserved v3 source contracts
below. See the [release acceptance record](../guides/release-0.8.1a0.md) for qualification and publication. Older
contract numbers remain correct because package and wire versions are independent.

## Module and observation contract 1.1.0

| File | Purpose |
| --- | --- |
| [Module manifest](../../module.json) | Sentinel-owned capability metadata. |
| [Manifest schema](../../contracts/module-manifest.schema.json) | Manifest validation. |
| [Configuration](../../contracts/module-config.schema.json) | Namespace, roster, bindings, TTL. |
| [Observation](../../contracts/observation.schema.json) | Normalized retained metadata. |
| [Seat observation](../../contracts/seat-observation.schema.json) | Attributed sampled evidence. |
| [Status](../../contracts/status.schema.json) | Journal status. |
| [Roster](../../contracts/roster.schema.json) | Planned membership. |
| [Snapshot](../../contracts/snapshot.schema.json) | Current/replayed projections. |
| [History](../../contracts/history.schema.json) | Paginated retained observations. |
| [TypeScript types](../../contracts/types.d.ts) | Consumer declarations. |
| [Interactive OpenAPI explorer](../../site/api/index.html) · [Raw OpenAPI](../../contracts/openapi.json) | Rendered HTTP routes, schemas and fixture request testing. |

## Journal configuration migration — introduced in 0.8.0a0

The closed [migration schema](../../contracts/journal-config-migration.schema.json)
defines offline plans, receipts and reconciliation. Its [epoch semantics](../design/configuration-epochs.md)
preserve historical binding interpretation while the current mapping evolves.
Only bindings may change; observation/configuration wire schemas remain 1.1.0.
Opt-in migrated journals use a format marker that older receivers refuse.
This contract is not a hot-reload, exporter checkpoint or service-control API.

## Private exporter identity receipt — introduced in 0.8.0a0

The additive [receipt schema 1.1.0](../../contracts/exporter-identity-receipt-v1.1.schema.json)
describes a private, separate raw/exported-ID mapping sample. It is not an OTLP
observation or a binding-application API. See [custody, corroboration and limits](../design/exporter-identity-receipts.md).
Version 1.1 names the reviewed unpaginated native source contract and can report
a complete response with exactly 64 mappings. The
[historical 1.0 schema](../../contracts/exporter-identity-receipt.schema.json)
remains unchanged, including its partial-at-64 interpretation. Consumers must
explicitly adopt 1.1; a source contract pin does not authenticate an invocation.
The historical 0.7.0a0 package does not include this feature.

## Project initialization 1.0.0

- [Project manifest](../../contracts/project-init.schema.json)
- [Fleet registry](../../contracts/fleet-registry.schema.json)
- [Mission registry](../../contracts/mission-registry.schema.json)
- [Project TypeScript declarations](../../contracts/project-init.d.ts)

The receiver roster and preparation fleet registry have different shapes; use the appropriate contract.

## Preserved simulation 1.0.0

- [Simulation event](../../contracts/simulation-event.schema.json)
- [Telemetry event](../../contracts/telemetry-event.schema.json)
- [Recording](../../contracts/recording.schema.json)

These are preserved legacy simulation specifications. The recording retains its original telemetry-event filename reference. They are not observation schemas and must not be silently reinterpreted as live evidence.

## Receiver binding state — unreleased source

This heading preserves the development record's link anchor. The read ships in
**0.8.1a0**; it does not upgrade any external witness or native owner claim.

The closed [binding-state schema 1.0.0](../../contracts/binding-state.schema.json)
is an additive current-only HTTP projection. It preserves applied configuration
generation/digest, bounded node-to-seat mappings and original per-field support
cohorts. It does not carry a qualified declaration/source-map/owner witness.
See [atomicity, freshness and consumer qualification](../design/receiver-binding-state.md).
The earlier 0.8.0a0 package did not include this read. The MCP tools still do not
expose it.

## Compatibility

Configuration 1.1.0 differs from the legacy 1.0 configuration. Preserve old journals and explicitly create or migrate configuration/history. The exporter pin and interoperability gates are in [ADR-S01](../INTEGRATION.md). Unsupported evidence stays unknown.

Use the [source coverage matrix](source-coverage.md) to distinguish fields that
exist upstream from fields the pinned exporter emits and Sentinel retains.
Schema acceptance alone does not establish source collection or a UI/MCP
projection. The matrix also records intentional exclusions and acceptance gates
for deferred data classes.

## Additive native evidence — available since 0.5.0

| File | Version and purpose |
| --- | --- |
| [Native evidence](../../contracts/native-evidence.schema.json) | 1.0.0 bounded native metadata payload. |
| [Native configuration](../../contracts/native-evidence-config.schema.json) | 1.0.0 independently pinned source binding. |
| [Snapshot v2](../../contracts/snapshot-v2.schema.json) | 2.0.0 wrapper containing unchanged v1 observations and native selection. |
| [Native TypeScript declarations](../../contracts/native-types.d.ts) | Native consumer types. |

These do not replace observation or initialization schemas. See [source and replay boundaries](native-evidence.md).

## Additive receiver diagnostics and notifications — available since 0.6.0

| File | Purpose |
| --- | --- |
| [Intake error](../../contracts/intake-error.schema.json) | Fixed rejection code, processing stage, HTTP status and retry classification added to existing POST error bodies. |
| [Intake projection](../../contracts/intake.schema.json) | 1.0.0 receiver-local request counts across 17 fixed success/rejection tuples. |
| [Stream event](../../contracts/stream-event.schema.json) | 1.0.0 JSON data for named `snapshot` events from `/api/v2/events`. |
| [TypeScript declarations](../../contracts/types.d.ts) | `IntakeError`, `IntakeProjection`, exact `IntakeOutcome` tuples and `StreamEvent` consumer shapes; values still require runtime validation. |

The [HTTP API](api.md) defines event framing, capacity, heartbeat and reconnect behavior. A stream event is a notification to re-read evidence, not a replacement snapshot or a durable replay cursor. Its receiver epoch is independent of the source boot, namespace, exporter instance and checkpoint. The highest inserted native sample ID can differ from the latest admitted sample selected for display.

The intake projection shares that receiver epoch and contains current process-lifetime counts, including while the observation view is replaying history. Its 17 exact code/stage/status/retryable tuples must not be treated as independent enums that permit arbitrary combinations. Counts are positive safe integers and saturate at `9007199254740991`; timestamps remain canonical uint64 decimal strings. TypeScript aliases cannot enforce string patterns or numeric bounds. The intake JSON Schema describes a canonical decimal string of up to 20 digits; browser validation additionally enforces the uint64 ceiling, unique outcome codes and the epoch token pattern. See [receiver intake semantics](api.md#receiver-intake-counts--available-since-060) for the response-write boundary and excluded failures.

These additions preserve observation/configuration 1.1.0, native evidence/configuration 1.0.0, snapshot v2 2.0.0 and simulation 1.0.0. Success bodies and the upstream exporter's checkpoint transaction remain unchanged. New package installation does not restart or verify an existing consumer.

The integrated [clock recovery](../design/future-clock-recovery.md) changes derived
metric selection, not these response schemas. It adds admitted heads/winners,
their trigger, a per-field lookup index and a separate version-1 build marker.
The original `sentinel_state.version` stays 1 and retained records are unchanged.
New receivers can therefore derive different unknown/recovered values from the
same stored rows. Exact older-artifact rollback and large-journal performance
were checked for the bounded 0.6.0 core scope. The
[follow-up index comparison](async-performance.md) recommends retaining the
existing index; neither fixture coverage nor schema preservation certifies
consumer capacity.

The [OpenRig compatibility refactor plan](../design/openrig-compatibility-refactor-plan.md) also describes proposed project-proof and declared-relationship projections. Those proposals are not supported request scopes, read routes or fields in the current strict native envelope. They require separate versioned contracts and acceptance before use.

## Independent source and coverage contracts — available since 0.7.0a0

| File | Version and scope |
| --- | --- |
| [Evidence source configuration](../../contracts/evidence-sources-config.schema.json) | 1.0.0 project-bound source selection, collection interval, TTL and nested provider configuration; separate from legacy module config. |
| [GitHub build configuration](../../contracts/github-build-config.schema.json) | 1.0.0 exact repository, commit, workflow, run and required-job binding. |
| [GitHub build evidence](../../contracts/github-build-evidence.schema.json) | 1.0.0 bounded selected-job results and coverage; not overall workflow or release success. |
| [Desktop evidence](../../contracts/desktop-evidence.schema.json) | `sentinel.desktop-evidence/1` normalized reported-turn projection; not worker liveness or a file-publisher input schema. |
| [Evidence v3](../../contracts/evidence-v3.schema.json) | 3.0.0 wrapper with independent evidence revisions, source binding epochs, temporal admission and separate payloads. |
| [Stream event v3](../../contracts/stream-event-v3.schema.json) | 3.0.0 notification data containing the independent evidence revision beside legacy/native counters. |
| [Coverage v3 route](../../contracts/coverage-v3.schema.json) | 1.0.0 compact current receiver/source coverage, available with optional collection disabled. |

Route names and schema versions are independent: `/api/v3/coverage` deliberately
returns schema 1.0.0. Coverage and v3 event routes accept no query parameters.
Without evidence configuration, guarded evidence/event reads return 404 while
coverage remains available. The [API reference](api.md#optional-evidence-and-coverage--available-since-070a0)
defines errors, independent `at` revisions and shared stream limits.

The desktop file publisher is trusted separately from its reader. Its input
wrapper is `sentinel.desktop-evidence-source/1`, with a bound
the supported versioned desktop publisher format observation array and integrity digest. The output
schema above is not permission to submit arbitrary desktop data. Source identity,
captured time/precision, adapter-read time and receiver receipt remain distinct.
Sentinel's API does not gather desktop data or authenticate a publisher through
its unkeyed digest. See [the CLI's file boundary](cli.md#desktop-file-and-publisher-boundary).

JSON Schema validates shape; runtime checks additionally enforce exact configured
identities, coherent GitHub attempts and coverage, allowed filesystem traversal,
decimal timestamp bounds, clock admission and replay selection. V3 code and UI
implementation do not replace independent acceptance. No fields are appended to
strict v1/v2 or native 1.0.0 responses. The
[prerelease guide](../guides/release-0.7.0a0.md) describes what is implemented and
what remains unqualified.


## Independent hook evidence — development

This heading preserves the original link anchor. Hook receipts shipped in
0.8.0a0; the optional `sentinel_hooks` MCP read ships in 0.8.1a0.

The [hook evidence schema](../../contracts/hook-evidence.schema.json) describes
`sentinel.hook-evidence/1`, an independently named local receipt source. It
preserves the OpenRig observation and evidence-v3 contracts. Hook receipts do not
create native node identity, liveness, work acceptance, replay or SSE claims.
Browse and execute synthetic examples in the [API explorer](../../site/api/index.html),
or follow [guided setup](../guides/guided-setup.md) for the real local workflow.

## Unreleased shared source registry

This heading preserves the development record's link anchor. Registry 1.1 and
the source-parity routes ship in **0.8.1a0**.

[`namespace-registry-v1.1.schema.json`](../../contracts/namespace-registry-v1.1.schema.json)
adds optional per-namespace source configuration and project hook directory. The
original [`1.0.0` registry](../../contracts/namespace-registry.schema.json) is
preserved unchanged. Cross-project bindings and hook directory identity are
validated before journals open; public namespace discovery never includes these
private paths/configurations. See [shared source parity](../design/namespace-vertical-slice.md#unreleased-source-parity-increment).


## Optional candidate domains

This heading preserves its existing link anchor. These optional domains ship in
the published **0.8.1a0 alpha**.

Registry 1.1 adds explicit task, fleet, recovery, archive and independent-source configuration while preserving registry 1.0. New closed schemas describe task snapshots/history, fleet graph/catalog snapshots/history, retained recovery, metric details and verified archive manifests/catalogs. Access policy, gateway/OAuth settings and restricted project projections are separate security contracts. See the [API](api.md), [integration operations](../guides/openrig-gap-operations.md) and [delivery ledger](../planning/openrig-gap-delivery-ledger.md). Existing observation 1.1.0 and simulation 1.0.0 remain unchanged.

## Remote access policy versions

Package versions and policy versions are separate. Published **0.8.1a0** uses
`sentinel.access-policy/1`. The **unreleased source change** requires `/2` for
browser and remote MCP access and refuses legacy files until explicitly migrated.

| Contract | Compatibility boundary |
| --- | --- |
| [Access policy /1](../../contracts/access-policy.schema.json) | Preserved closed legacy schema for the published 0.8.1a0 policy and offline migration input. |
| [Access policy /2](../../contracts/access-policy-v2.schema.json) | Unreleased version adding the exact `provider_issuers` map; runtime requires equality with the configured providers and pins it through reload. |
| [Gateway configuration](../../contracts/gateway-config.schema.json) | Explicit provider endpoints, protected origin and loopback backend; configuration alone does not establish prior issuer approval. |
| [Remote MCP configuration](../../contracts/remote-mcp-config.schema.json) | Fixed OAuth issuer selection, introspection endpoint and resource audience; grants come from the separately validated access policy. |

The [qualification guide](../guides/identity-qualification.md) explains exact
input hashes, operator-attested historical approval, new policy/receipt outputs,
unused configured providers and rollback. Missing historical issuer evidence
requires deliberate fresh admission; the runtime never binds old grants to the
currently configured issuer automatically.
