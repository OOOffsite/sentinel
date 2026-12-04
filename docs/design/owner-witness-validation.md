# Witness content validation — unreleased source

This source implements the independent checks that can run before an owner
acquisition provider exists. It validates exact bytes and known semantic joins,
and provides a single-use local comparison context. **Every result remains
unqualified.** No supported owner provider, transport, endpoint, grant issuer or
native record-lineage collector is added.

The [closed witness proposal](owner-witness-proposal.md) remains unaccepted by
the execution owner. Its schema and the existing
[receiver binding-state contract](receiver-binding-state.md) retain their exact
versions and meanings. This implementation does not silently complete the
missing owner obligations.

## Python interface

These optional source helpers use the JSON Schema dependency already declared
by the `project` extra. They add no dependency to the core receiver and are not
imported by its normal request paths. The published 0.8.0a0 artifact does not
include them. No CLI, HTTP or MCP operation exposes these functions.

```python
from atlas_sentinel.tools.owner_witness_validation import validate_content

comparison = validate_content(
    request_bytes,
    response_bytes,
    artifacts,       # exact dict[str, bytes]; no paths or lazy resolvers
    now_ns=now_ns,   # a comparison clock, not acquisition authority
)
assert comparison.comparison_only
assert not comparison.qualified
```

The result is an immutable `ContentValidation` with `kind`, exact request and
response SHA-256 values, original `response_bytes`, sorted artifact digest/size
tuples and `unresolved_checks`. A valid refusal is refusal **content**, not an
authenticated refusal from an owner. It requires the exact request correlation
and an empty artifact dictionary.

`WitnessValidationError.code` is a fixed classification. Candidate content,
private paths and raw exception details are not included. Unknown fields,
duplicate keys, floats/non-finite numbers, invalid UTF-8, unsafe integers,
noncanonical timestamps and uint64 overflow are refused.

## Implemented independent checks

| Area | What the helper verifies from supplied bytes |
| --- | --- |
| Request/reply | Closed shapes, exact request-byte digest, request ID, nonce, purpose, identical scope and applicable time limits |
| Artifact set | Exact referenced IDs, no missing/extra/conflicting references, immutable bytes, raw digest and byte count, per-artifact and aggregate limits |
| Declaration/configuration | Unique normalized relative paths, exact requested manifest reference, empty generated bindings, valid existing configuration schema, non-binding field equality with operational config, roster/request scope |
| Applied receiver state | Exact canonical operational digest and binding map; frame project/namespace/epoch/version/cursor/capture/configuration fields and exporter instance agree |
| Observation support | Unique record identities and labels, supplied timestamp-cohort consistency, receipt/source admission, receipt no later than frame capture, sequence/boundary flags, original projection and suppression semantics recomputed with the shared reducer |
| Private mapping receipt | Existing 1.1 schema, complete bounded inventory/count, unique raw/exported IDs, requested subset, producer/native/exporter tuple, pseudonymization form and 30-second receipt validity |
| Migration | Existing plan validation and exact derived committed receipt; configuration, operation, generation, old/new digest, boundary and rollback reference agree |
| Run claims | Same-run objects must match; a claimed successor must differ and retain a relation artifact, while actual succession authority remains unresolved |

The artifact dictionary is copied at entry, and only immutable byte values are
accepted. No reference causes a file read or network request. Installed schema
files are read from fixed package locations. Message limits remain 64 KiB
request, 1 MiB candidate and 8 KiB refusal. Artifact bounds remain 2 MiB each,
16 MiB aggregate and 320 distinct references.

For the generic pure helper, reply kind is inside the JSON: it applies the
maximum 1 MiB reply bound before decoding, then the smaller 8 KiB refusal bound
after validating the closed message kind. A future owner transport that enforces
kind-specific limits before decoding must define that framing in its accepted
contract; this helper does not invent a trusted response-type header.

A structurally valid record with a receipt time later than its frame capture
cannot pass this comparison. This is stricter than retaining a factual journal
frame after a receiver wall-clock regression; it does not delete, rewrite or
reinterpret the retained record. A future-at-receipt blocker remains a blocker,
and a mapping change never supplies new activity or a native boot.
The helper cannot prove that an imported frame includes every actual journal
record; acquisition of the exact selected receiver response remains unresolved.

## Explicit unresolved joins

The proposal references some owner-held artifact formats that have not received
a joint accepted interpretation. Hash equality verifies their supplied bytes,
not their meaning or custody. The result therefore always reports unresolved
checks, including:

- Complete declaration manifest/source-map interpretation and correspondence to
  every interpreted resource.
- Native topology readback interpretation and actual native identity.
- Original/current invocation ownership, launch-time loaded code and current
  grant generation, revocation and acquisition.
- Exact receiver origin/selection and acquisition of its frame.
- Exporter configuration preimage and actual checkpoint selection.
- Record-specific native/source lineage.

Claimed successor runs additionally require an authorized succession relation.
A migrated configuration additionally requires a current, non-superseded
operation and proof the owner selected that configuration. The pure helper
cannot discover those facts by examining the receipt.

No replacement declaration, topology, owner or successor artifact format is
invented to bypass these decisions. The respective owner/consumer must supply
an accepted interpreter and acquisition evidence. A successful result means
**the implemented comparisons passed**, never that all semantic or owner checks
are complete.

## Pending comparison context

```python
from atlas_sentinel.tools.owner_witness_context import (
    ComparisonPins, begin_comparison, compare_response,
    cancel, require_qualified_owner,
)

attempt = begin_comparison(pins, manifest_reference, logical_seats)
request_bytes = attempt.request_bytes
# Transport/acquisition is deliberately absent from this helper.
result = compare_response(attempt, response_bytes, artifact_bytes)
assert result.owner_authority == "unavailable"
assert result.native_record_lineage == "unavailable"
```

`ComparisonPins` holds exact caller-selected comparison expectations:
`project_id`, `namespace`, `owner_id`, `manager_incarnation`,
`receiver_service_id`, `receiver_origin`, `mode`, `receiver_run_id`,
`receiver_epoch`, `configuration_generation`, `configuration_digest`,
`exporter_instance_id` and `receiver_source_commit`. The current local profile
accepts only an exact numeric loopback origin with an explicit port; it never
fetches that address. Pins are not acquired owner facts.

`begin_comparison` copies and validates those expectations, generates its own
request ID and unpredictable nonce, retains exact request bytes and starts a
five-second wall/monotonic deadline. The process-local registry accepts at most
128 outstanding handles. Terminal or expired handles can be evicted when a new
attempt begins; an evicted handle refuses as invalid, never as reusable.

`PendingWitnessContext` has no public construction or restoration path. Copy,
deep copy, pickle and JSON serialization are refused. Its contents cannot be
restored from a candidate, nonce or saved result. These are local misuse guards
inside the trusted process, not isolation from arbitrary hostile Python code
with access to that process.

`compare_response` consumes the handle under a lock **before** parsing. It calls
the pure validator itself; a caller cannot substitute a constructed successful
result. It checks the held selection pins, then rechecks cancellation, clock
continuity, total deadline and candidate expiry before returning. Failed parsing,
selection mismatch, expiry and cancellation are terminal. Concurrent replay
cannot obtain a second comparison. An expiring candidate cannot become valid
merely because validation began before its expiry.

`cancel` cancels only this local comparison. It does not revoke any native grant.
The retained receiver origin is an expectation, not proof of the peer that
supplied bytes. Real owner-generation and revocation checks remain unavailable.

`require_qualified_owner` **always raises** `owner_interface_unavailable` in this
implementation, including for a completed comparison. There is no caller boolean,
provider callback returning `True`, serialized grant or constructor that creates
a qualified owner context. The actual acquired-context factory belongs to the
future accepted owner bootstrap and is intentionally not simulated here.

## Consumer and owner integration

Consumers can use these helpers for strict DTO/content comparisons and display
their unresolved checks. Preserve the exact original response, per-field source
times, cohort members and blockers. Never write the comparison result back into
generated declaration bindings or label it owner-authorized.

The next owner freeze must define the actual provider/registration boundary,
capability purpose and lifetime, trusted peer and courier/redemption protocol,
generation/revocation, selected receiver/configuration and restart lineage.
Source-map/native/owner artifact interpretation remains separately owned.
Record-specific native lineage needs its own evidence contract. None of these
decisions blocks the independent comparisons implemented here.

Verification uses retained synthetic artifact bytes and isolated local fixtures.
Schema tests alone are not counted as semantic validation. Source publication,
installation, consumer adoption and live acquisition remain separate work.
