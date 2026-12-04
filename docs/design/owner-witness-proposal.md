# Owner acquisition witness — joint contract proposal

**Status: proposed, source-only, not accepted by an execution owner.** This
document and its closed JSON schema define review inputs. They do not register
an API, add a transport, issue a grant, acquire a witness or change a running
service. No released Sentinel version implements owner acquisition.

The [receiver binding-state read](receiver-binding-state.md) supplies an atomic
applied mapping and original field evidence. That closes the receiver-read gap;
it cannot establish which native seat an imported declaration names. This
proposal defines the missing owner boundary without treating imported files,
matching hashes or a successful receiver response as authority.

## Contract artifacts and ownership

- [Closed proposal schema](owner-witness-proposal.schema.json).
- [Synthetic request, candidate and refusal examples](owner-witness-proposal.examples.json).
- [Private producer identity receipt](exporter-identity-receipts.md).
- [Receiver configuration and migration semantics](configuration-epochs.md).

The schema is intentionally outside Sentinel's supported runtime contract
directory. It is not an OpenAPI operation or an MCP tool/resource registration.
The examples contain invented identities and prove no acquisition.

| Owner | Responsibility | Required acceptance |
| --- | --- | --- |
| Declaration consumer | Capture the exact interpreted declaration, source map and resource manifest; maintain an immutable overlay separate from source documents | Strict shapes and semantic joins; explicit unknown/conflicting/stale states; no promotion of imported candidates |
| Execution/native owner | Acquire the currently selected receiver, exporter and native identity through its existing ownership controls | Concrete provider, trusted connection context, generation/revocation semantics and original-to-current selection relation |
| Sentinel producer/receiver | Preserve private mapping-receipt semantics, applied configuration epochs and original observation provenance | Exact producer/receiver source and schema pins; bounded reads and unchanged historical evidence |
| Joint acceptance | Agree the exact owner adapter and transport behavior, then test the whole acquisition | Source freeze and independent negative tests before installation or live adoption |

Current source inspection found reusable manager ownership and capture pieces,
but no accepted end-to-end provider for this witness. Existing capture courier
and consumer envelopes require reconciliation; a separate observation relay is
under development. A capabilities courier or an execution-observation read is
not automatically a declaration/native binding authority. No existing route is
assigned a new meaning by this proposal.

The proposed capability purpose is a narrowly scoped, one-use **binding witness
read**. It is distinct from maintenance-execution observation, migration writes,
fence completion and restart authority. Reuse the owner's memory-only credential
and digest-only durable grant pattern after the owners freeze this new purpose;
do not reuse an already issued grant for a different purpose. Credentials are
never part of the candidate schema, logs or public receiver projection.

## Content is not acquisition

There are three closed message shapes: request, candidate and refusal. A
candidate always carries the fixed claim `unverified_candidate`. Its owner,
grant and invocation fields are claims until corroborated through the actual
execution-owner adapter. The schema has no `authorized`, `authenticated` or
`bindingAuthorized` switch.

Qualification requires two inputs that must never be collapsed:

| Input | Origin | Meaning |
| --- | --- | --- |
| Candidate bytes | A response body or imported file | Bounded comparison material; schema-valid imports remain unverified |
| Acquisition context | A trusted owner adapter created for this exact request and held in process | The independently established peer, scope, grant, generation, deadline, nonce, exact request/response bytes and operation result |

The context must pin the receiver's exact registered origin and route mode
(single-project or shared), project and namespace, selected service/run, and
expected implementation/schema artifacts. Candidate content does not supply an
alternative receiver origin. Resolve these values through the trusted owner
selection, never discovery or a response-controlled address.

An acquisition context is not deserialized from the candidate or reconstructed
from a saved receipt. An adapter must not expose a constructor that accepts
caller-provided `trusted=true` data. An ordinary caller cannot turn a file into
an acquired witness by supplying a matching nonce, owner ID or expected hash.
Keep the SHA-256 of the exact response bytes in the context, avoiding a
self-referential content hash inside the response.

This is a trusted-local-account design, like the existing private producer
receipt. File mode, peer/process checks and hashes do not defend against a
hostile process with the same account's full authority. Remote acquisition would
require a separately reviewed authentication mechanism; loopback HTTP alone
does not qualify a peer.

## Proposed acquisition sequence

The logical steps below are obligations for a future owner adapter, **not an
existing callable API**. Reuse the manager's reviewed ownership and grant
mechanisms; do not create another registry, permission service or exporter.

1. Resolve the exact existing owner and selected service through its trusted
   provider. Bind the request to the owner/manager incarnation, original
   receiver selection, project, namespace, declaration artifact manifest and
   exact requested logical seats. A caller-supplied URL or path cannot select
   another owner or artifact. Missing provider or unsupported live acquisition
   produces an explicit unavailable result.
2. Create a fresh, single-use request ID and unpredictable nonce in the adapter.
   Retain exact UTF-8 request bytes, their raw SHA-256, monotonic deadline and
   expected ownership generation in its private acquisition context. The
   context also retains the actual granted read scope and cancellation state;
   no new execution or restart permission follows from this request.
3. Through the owner, acquire exact current declaration bytes, operational
   receiver configuration, original/current receiver and exporter invocation
   records, native topology and the private mapping candidate. Revalidate the
   selected owner generation and artifact stability across collection. A
   stopped-registration read cannot substitute for live-native acquisition.
4. Read the selected receiver's current binding-state frame and retain its exact
   bytes. Match the receiver epoch, configuration generation/digest/operation,
   namespace, exporter instance and mapping against the owner's selected
   configuration. Any owner-generation, configuration, source-boot or selection
   change invalidates this attempt. A coherent receiver transaction alone does
   not make the multi-source acquisition atomic.
5. Validate the closed candidate and every semantic join below. Require a
   response bound to the exact request ID, nonce and raw request digest. Check
   the real owner/grant context is current, unrevoked and within its deadline
   before making the result available to the consumer. Consume the attempt
   once; no retry may reuse a consumed nonce or silently substitute an owner.
6. Return acquired identity only through the trusted adapter's result type.
   Keep the candidate content and its provenance available for inspection.
   Cancellation, timeout, malformed replies or uncertain delivery invalidate
   current qualification and cannot fall back to a previous success.

The owner must define how its generation detects changes throughout collection.
Pre/post checks with an unversioned process ID are insufficient. This proposal
does not authorize or claim a new ownership freeze, continuous exclusion,
restart lock or lease. If the chosen provider cannot enforce its stated
stability window, acquisition remains unavailable.

### Reply and failure semantics

Transport completion, acknowledgment, acquisition, binding application and live
observation are distinct outcomes. A 2xx status alone proves none of the latter.
An explicit refusal is usable only when its closed body is bound to this exact
request and the independently acquired peer/context. A malformed, foreign or
unbound 4xx response is uncertain, not an authoritative rejection. Unexpected
status, redirect, body overrun, duplicate JSON keys or timeout also fail closed.

Use a bounded operation deadline and fixed byte limits, with no redirect,
discovery, proxy or cross-owner fallback. Before acceptance, the owners must pin
the exact provider, transport, trusted peer check, maximum duration and
cancellation/revocation behavior. No transport address or new credential format
is assigned here.

The proposed limits are **64 KiB request, 1 MiB candidate and 8 KiB refusal**,
measured as raw UTF-8 bytes before parsing. The whole acquisition has a
**five-second monotonic budget**, not five seconds per subrequest. Effective
validity ends at the earliest request deadline, owner-grant deadline, private
receipt expiry or cancellation/revocation. Reject oversized or expired content;
never truncate it or extend validity on delivery. These are proposed acceptance
limits, not measured guarantees of an existing provider. An owner unable to
meet them must refuse or propose a reviewed version change.

Referenced artifact reads are also bounded: at most **2 MiB per artifact,
16 MiB aggregate and 320 distinct artifacts per acquisition**, all within the
same five-second budget. Count and reserve bytes before reading, deduplicate
identical artifact references, and reject conflicting identities or counts.
Only registered artifacts explicitly required by the accepted schemas may be
resolved; do not follow arbitrary paths, URLs or transitive references. A small
candidate cannot authorize an unbounded artifact crawl.

A generation-pinned courier may deliver an already issued read capability only
to a separately registered owner expectation. Courier acceptance means admission
to that expectation, not redemption or execution. Redemption must independently
check the native owner scope and current generation. Unknown delivery retains
its consumed/uncertain tombstone; reconnecting must not re-enqueue a credential
or reissue authority from a previously consumed message. Both courier halves
and the direct redemption contract require an accepted source freeze.

## Hash domains and retained artifacts

Every digest needs both its domain and its referenced bytes or owner-held
artifact. A matching hexadecimal string in a different domain is a mismatch.

| Domain | Exact input | Limit |
| --- | --- | --- |
| Raw artifact/request/response bytes | SHA-256 over the exact retained bytes, including whitespace and trailing newline | Parsing or reserializing JSON does not preserve this identity |
| Sentinel canonical configuration | SHA-256 over UTF-8 `json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)` with default ASCII escaping | This is Sentinel's existing domain, not raw-file SHA-256 or JCS |
| Exporter checkpoint configuration | The pinned exporter's `normalizeConfig` identity object, hashed from its insertion-ordered `JSON.stringify(identity)` | Reuse the exact pinned implementation; do not sort or reconstruct a different object |
| Producer code | Raw bytes of wrapper, identity helper and exact upstream source | Current files do not establish which bytes an earlier invocation loaded |
| Declaration artifacts | Exact source-map, rig, generated configuration and every interpreted agent/role/resource file | A selected subset is not the complete declaration manifest |

The reviewed upstream exporter is commit
`1beecce96befec880a93f60b11d83b44d7347620`, source SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
Its configuration identity uses `stream`, `namespace`, `sourceUrl`,
`endpointUrl`, `start`, `qitemId`, `includeQitemId`, `signals`, optional `rigs`
and optional enabled `pseudonymizeSeats`, in that construction order. The
checkpoint's HMAC salt and contents remain private and are never witness fields.

The declaration manifest's recorded bytes must be retained as an artifact; do
not invent a second canonicalization algorithm for it. Preserve any claimed
original plan/preparation hashes as unverified claims unless original inputs and
their custody are separately available. Derive declaration relationships from
the captured source-map bytes instead of copying a second independently mutable
graph into the witness.

An execution adapter also has its own service-declaration and run-identity
digest domains. Its stable LIVE scope, exact-at-capture scope and finalized
scope are different comparisons. An opaque launch-scoped receipt-path handle
must not be recomputed as a file-path hash. Keep these values in their exact
owner artifact/domain; a generic `scope_digest` cannot erase their differences.
The owners must reconcile these domains before an adapter can qualify a
candidate.

## Mandatory semantic joins

JSON Schema validates shape, bounds and fixed states. The future qualified
adapter must additionally enforce these content and context comparisons:

1. Request ID, nonce, request-byte digest, exact scope and deadline match the
   live adapter context. Owner, grant, manager incarnation and generation match
   the independently acquired provider; imported values never choose the peer.
2. Every artifact has the expected byte count and raw digest. Manifest entries
   are complete, unique, normalized project-relative names with no traversal,
   absolute path or symlink substitution. All interpreted resources belong to
   the same captured declaration. Changed bytes invalidate cached joins.
3. Source-node, logical-seat, native-node and exported-node mappings are unique
   and their sets match the exact requested scope and captured source map.
   Identity never derives from display name, position, recency or a graph edge.
4. Generated and selected operational configuration agree on all non-binding
   fields. The operational full canonical digest, applied map and generation
   equal the selected receiver frame. Raw-file SHA and canonical digest are
   compared only within their respective domains.
   The receiver's launch-verified implementation manifest and exact binding-state
   schema also match the registered source pins. A source commit or module
   version in candidate JSON is a claim, not evidence of installed or loaded
   bytes; current files alone do not establish an earlier invocation's code.
5. The producer's launch-time wrapper/helper/upstream evidence, actual invocation
   and checkpoint selection match the acquired owner record. Verify receipt
   1.1 semantics, source version, exact endpoint/rig/host/boot, exporter instance,
   namespace and pseudonymization mode. A historical import or current code-file
   hash cannot substitute for invocation custody.
6. The mapping receipt's response count equals its mapping count; its complete
   native inventory is at most 64 rows. Sentinel can bind 128 nodes, but that
   does not enlarge this native receipt's contract. A witness is explicitly
   scoped to requested seats; it may not truncate an oversized inventory or
   claim complete receiver/fleet coverage from a scoped result.
7. All source, receipt, acquisition and expiry times are valid uint64 values,
   temporally admissible and within the applicable native receipt window
   (currently 30 seconds from completion). Use the adapter's monotonic deadline
   as well; a caller's wall clock or a later read cannot extend validity.
8. The receiver frame's exporter pin and original supporting records match the
   mapped exported identity and exact namespace. Preserve every field cohort,
   blocker and source timestamp. Successful identity acquisition does not make
   missing, stale, ambiguous or suppressed activity valid.

Validate safe integer ranges and uint64 numerical ceilings explicitly. JSON
decimal-string patterns alone do not enforce the uint64 maximum. Duplicate keys,
non-finite numbers and duplicate semantic identifiers must be rejected before
any qualification.

## Current run, restart and migration

Runtime succession and configuration lineage are independent axes. A receiver
can restart without a configuration change, and a migration may require a
restart. A rollback is a new forward epoch, not restoration of old authority.

| Change | Required witness behavior |
| --- | --- |
| Same run, same configuration | Exact original/current selection matches; a fresh acquisition still checks current owner and grant generation |
| Owner-linked successor | Preserve original run/service identity, explicit owner-authorized succession relation and exact current run; re-acquire receiver epoch and current selection |
| Unrelated replacement | Refuse; identical process name, port, project or configuration is not succession |
| Generation-zero baseline | No migration operation or receipt is fabricated; owner binds the initial selected configuration |
| Committed migration | Reconciled current operation's generation, `new_digest` and `start_seq` match the frame; retain exact plan/receipt bytes and selected operational config |
| Superseded operation or rollback | Old receipt cannot qualify current config; use the new current epoch and a fresh owner acquisition |
| Same digest after A→B→A | Changed generation invalidates prior qualification and cache entries |

Owner-linked succession cannot be asserted solely by serializing predecessor
and successor IDs. The actual manager must acquire and validate that relation.
The existing Sentinel migration receipt remains `runtime_verified:false`; it
is not an owner-selection or restart receipt. Neither a migration commit nor a
restart is authorized by this read contract.

## Remaining observation-lineage gap

This proposal keeps `observation_lineage` explicitly unavailable. A current
native/exporter identity witness cannot retroactively assign a native boot or
incarnation to retained ordinary gauges. Even a fresh record received after a
mapping change may describe an earlier source state.

A stronger live-native claim needs a separately qualified observation contract
that binds exact record identities and source/receipt times to the selected
exporter/native incarnation over an owner-enforced interval. It must account for
all contributing field records and presence dependencies, not only the newest
winner. An execution-observation relay that reports process or terminal state
does not automatically establish this metric-record lineage. That boundary
requires a separate owner/source freeze; this schema offers no invented
positive lineage result.

Until then, a consumer can display the applied mapping, owner qualification
when actually acquired, and factual fresh/stale field evidence as independent
dimensions. It must leave boot-qualified live activity unknown.

## Acceptance and delivery gates

The artifacts provide a closed proposal and synthetic shape tests. The separate
[content validation implementation](owner-witness-validation.md) now enforces
independently knowable byte, configuration, receipt and observation joins, with
a nonserializable pending comparison context. Its results remain unqualified
and name unresolved artifact interpretation/owner checks. It does not implement
a qualified owner provider or native record-lineage acquisition.
Its generic pure reply parser applies the 1 MiB maximum before decoding and the
8 KiB refusal limit after closed-kind validation. Kind-specific predecode framing
remains part of the future accepted owner transport, not an inferred header.
Acceptance requires independent tests of request substitution/replay, revoked
or expired grants, owner-generation drift, missing declaration files, digest
domain substitution, partial/duplicate mappings, wrong native boot or exporter,
receiver restart/migration combinations, unbound replies, cancellation and
retained samples crossing a mapping boundary.

The next joint decision must name the source commit and wire schema, owning
adapter, transport trust check, exact granted scope and lifetime, revocation and
generation semantics, and evidence establishing restart/configuration
selection. Provider implementation, consumer application, installation and live
observation each need separate verification. No freeze, installation or runtime
activation is implied by agreeing to discuss the proposal.

This document is prepared for the existing wiki in a non-main branch. It remains
unpublished until the joint contract and its public claims have been accepted.
