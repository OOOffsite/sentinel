# Receiver binding state — unreleased source contract

This additive, read-only contract joins the receiver's applied configuration and
the journal records supporting each bound seat in one transaction. It is
**development source, not part of the published 0.8.0a0 artifact**. No receiver
upgrade, client adoption, owner integration or live verification is implied.

The separate [configuration epoch](configuration-epochs.md) and
[private identity receipt](exporter-identity-receipts.md) contracts keep their
existing meanings. A mapping can be applied successfully while its observation
is old, missing or unknown. Applying a mapping does not generate telemetry.

## Four facts, four responsibilities

| Fact | What establishes it | What it does not establish |
| --- | --- | --- |
| Declaration | Exact captured source-map, generated configuration and interpreted resource bytes | That those files are currently selected by an operational owner |
| Applied mapping | This receiver's configuration generation, canonical digest and exported-node-to-seat map | Native identity, invocation custody or current activity |
| Observation | Original admitted journal points, source times and per-field freshness | That an imported declaration names the observed native seat |
| Owner-qualified identity | A separately acquired owner witness joining the exact declaration, operational selection and native/exporter identity | Current activity without a fresh supporting observation |

This endpoint supplies the middle two facts. External declaration, source-map
and owner lineage remain explicitly unavailable. It accepts no caller-supplied
identity receipt or authorization claim. The existing seven MCP read tools do
not expose this new projection.

## Current-only HTTP read

| Receiver mode | Route |
| --- | --- |
| Single project | `GET /api/v3/binding-state` |
| Explicit shared namespace | `GET /api/v3/namespaces/{namespace}/binding-state` |

Use the exact receiver and namespace already selected by the client. Local
Host/Origin guards still apply; this is not a remote authentication boundary.
Unknown or encoded namespace selections never fall back to another store.
All query strings are rejected, including replay, cursor selectors and unknown
or empty-valued parameters. Historical snapshots retain their existing routes
and schemas; this contract cannot combine current configuration with replay.

The closed [binding-state schema](../../contracts/binding-state.schema.json)
defines the wire fields. The response includes:

- Project, namespace, receiver process epoch and module version, one capture
  time, and the journal's observation cursor.
- Active configuration generation, canonical digest, inclusive effective
  sequence boundary, baseline/migration origin and optional operation ID.
- The journal-pinned exporter instance, if present. That pin does not prove
  a currently running exporter or the native boot of ordinary metrics.
- Every applied binding, including bindings with no observations, in stable
  order. The response contains at most 128 bindings; unbound historical nodes
  are not expanded into this projection.
- Existing displayed presence, activity and input state with their independent
  supporting records, source-time freshness and reasons for unknown values.

Generation zero is an initial configuration baseline. It has no invented
owner-application receipt. A migration operation ID refers to the receiver's
committed operation; it is not an execution-owner authorization.

## Interpreting retained evidence

Each field preserves the complete selected timestamp cohort, including zero,
null or competing one-hot labels. Supporting records keep original sequence,
source time, receipt time, exporter instance, label, value and runtime. A single
winning label cannot explain an ambiguous cohort. Activity also records its
dependence on running presence; fresh activity alone cannot make stale presence
fresh.

The latest inserted future-at-receipt blocker is preserved separately. It takes
precedence over an older admitted value. Waiting for wall time to catch up or
retrying an exact duplicate does not retroactively admit the blocked sample.
The response capture time is not a new observation timestamp.

`received_under_current_config` means the original record's insertion sequence
is at or after `configuration.effective_from_seq`. It proves receipt order only.
A delayed source sample can arrive after a mapping change while describing an
earlier state. Check every supporting record and cross-field dependency before
making even a receipt-order claim. Do not rename this field “observed after
apply.”

A binding-only migration can change the displayed seat, configuration generation
and digest without advancing the observation cursor. An A→B→A mapping change
can restore the original digest while advancing the generation twice. Cache
keys therefore need the exact receiver selection, receiver epoch, configuration
generation and digest, not only cursor or digest.

Ordinary seat gauges do not contain a native boot, rig identity, declaration
digest or source-map digest. A recent native wrapper from the same transaction
cannot provide those missing attributes. Native evidence remains separately
available through [snapshot v2](../reference/native-evidence.md).

## Atomicity, bounds and refusal

Configuration, applied map, cursor and supporting records are read in one
guarded SQLite transaction. A concurrent configuration change must yield a
coherent prior frame or a generation-change refusal, never a mixed frame. A
stale Store does not silently reload a different mapping. Same-generation
configuration disagreement is also a refusal.

Reads use indexed queries restricted to configured bindings. They do not scan
the entire historical node population or configuration-epoch chain. Sequence
and generation numbers must be safe JSON integers; nanosecond timestamps remain
decimal strings. The encoded JSON response is capped at 2 MiB. Exceeding the
bound is an explicit failure, never a truncated successful response.

Invalid query selection returns 400. Invalid local request origin/host returns
403. Unsupported routes or namespaces return 404. An unavailable journal,
incoherent configuration or projection-bound failure returns 503 with a fixed
error, without private paths or raw stored content. On failure, a client must
not substitute a previous successful frame and label it current.

## Completing a declaration-to-live overlay

A consumer can report **“the receiver applies this mapping”** and separately
**“this field has an admitted fresh sample.”** Reporting **“this declared native
seat is verified live”** requires a qualified owner join that is outside this
contract. The owner and consumer must agree and independently verify:

1. The complete exact declaration manifest: source-map, generated configuration
   and all interpreted resources. Preserve claimed original-plan hashes as
   claims unless the original inputs and their custody are available.
2. The operational owner's original and current receiver selection, journal,
   configuration bytes and canonical digest. A reviewed restart needs an
   explicit owner relation between the original and current run.
3. The native host/endpoint/rig/boot and unique native-to-logical identity map,
   together with the exporter invocation, checkpoint scope and private mapping
   candidate. Keep raw native/pseudonymous pairs out of public telemetry.
4. The exact applied generation, digest and operation boundary. Raw-file SHA-256
   and Sentinel's canonical configuration digest are different digest domains.
5. Fresh, admitted observations acquired from that selected receiver. Mapping
   success, a retained historical match or a listening port is insufficient.

This describes required owner evidence, not an available owner API or an
accepted acquisition/authorization contract. The receiver does not add another
service registry, native controller or permission system. A stopped-registration
interface cannot be treated as a live-native witness. Imported receipts remain
imports even when their fields and hashes validate.

The [owner acquisition witness proposal](owner-witness-proposal.md) supplies a
closed candidate schema and the joint acceptance requirements. It does not
implement acquisition or assign native lineage to ordinary metric records.

Keep missing owner evidence visible while using the factual receiver data that
is available. Consumers should represent unbound, stale, conflicting and
unqualified observations separately and discard delayed responses after a
receiver or namespace selection changes.

## Verification and publication boundary

The implementation and fixture verification are developed together with this
contract. They do not establish deployment or native interoperability. Existing
observation/configuration 1.1.0, snapshot v2 2.0.0, native evidence 1.0.0 and MCP
tool contracts remain unchanged. Release version assignment, publication,
installed-artifact verification and consumer adoption are separate work.

See the [HTTP reference](../reference/api.md), [contract catalog](../reference/contracts.md)
and [OpenRig integration plan](../wiki/openrig-ui-integration.md) for the surrounding
interfaces and product scope. This branch's documentation is prepared for the
established wiki; publishing it requires the same reviewed release decision as
the implementation.
