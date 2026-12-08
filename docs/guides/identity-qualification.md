# Qualify issuer-bound access policies

**Unreleased source change after 0.8.1a0.** Published 0.8.1a0 uses
`sentinel.access-policy/1`. The source described here requires `/2` for the
[browser gateway](authenticated-gateway.md) and [remote MCP](remote-mcp.md).
Installing this source requires an explicit policy migration or fresh admission.
This guide describes offline preparation; it does not activate a listener.

## What changes

An alias such as `example-org` is an operator-selected label, not an issuer
identity. In `/1`, grants contain that alias and a subject while the gateway
configuration holds the issuer separately. Reassigning an alias from one realm
to another could therefore transfer grants to an equal subject in the new realm.
This is a trusted configuration transition risk, not a claim that a caller can
arbitrarily change the gateway configuration.

The [/2 policy schema](../../contracts/access-policy-v2.schema.json) adds an
independent, persisted binding:

```json
{
  "provider_issuers": {
    "example-org": "https://identity.example.net/realms/example-org"
  }
}
```

This is a fragment; use the complete [policy example](../../examples/access-policy.json)
for the other required fields. A user's provider alias must exist in this map.
The identity is the exact alias, issuer and subject together. Issuers are HTTPS
URLs without user information, query, fragment or trailing slash; their spelling
and realm path are significant and are not normalized into another identity.
The policy's entire map must match the configured provider map. Missing, extra
or changed mappings fail closed at startup and on reload.

Runtime bindings are pinned when the policy store is constructed. A higher
policy revision cannot change them. Browser sessions and pending login
transactions carry their issuer; MCP checks the validated issuer against the
policy before and after protected backend reads. For an intentional realm
replacement, use a new alias and deliberately admit its subjects and grants,
then restart through the existing service owner. Restart clears browser sessions.
Do not copy old grants onto a replacement issuer merely because subjects match.

The original closed [/1 schema](../../contracts/access-policy.schema.json) is
preserved for legacy validation. The new runtime recognizes `/1` and refuses it
with a migration-required error instead of binding it to the current issuer.

## Establish prior issuer provenance

Migration needs the alias-to-issuer mapping previously approved for the legacy
grants. Obtain it from reviewed historical configuration or an equivalent
operator approval record. The current configuration alone is insufficient if an
alias may already have been reassigned. If that evidence is unavailable, stop
migration and perform deliberate fresh admission under `/2`.

Prepare private, service-account-owned copies of the legacy policy and a
provenance document at absolute nonsymlink paths, with mode `0600`. Each input
is bounded to 512 KiB. Compute SHA-256 over the **exact bytes** of the legacy
policy, including whitespace; any subsequent source edit invalidates the digest.

The provenance document has exactly these fields:

```json
{
  "schema_version": "sentinel.access-policy-issuer-provenance/1",
  "legacy_policy_sha256": "REPLACE_WITH_EXACT_SOURCE_SHA256",
  "approval_reference": "approval:prior-issuer-admission-2026-11-20",
  "provider_issuers": {
    "example-org": "https://identity.example.net/realms/example-org"
  }
}
```

Replace both illustrative provenance values with the actual digest and an
auditable reference to the prior approval. The helper validates the reference's
shape and binds it to the input digest; it does **not** verify the approval record
or cryptographically prove its authority. This remains an operator attestation
that must be reviewed before adoption. Never fabricate missing historical evidence.

Include exactly every provider referenced by legacy users, including disabled
users. Missing or extra mappings are rejected. If the gateway currently declares
additional providers with no legacy users, prepare a new gateway configuration
that omits those unused providers for the first migrated startup, and review that
configuration change separately. The resulting configured map then matches the
migrated policy exactly. Preserve the migration output and receipt unchanged.
To add a previously unused provider later, prepare a separately reviewed `/2`
policy and matching configuration with fresh issuer and subject admission, then
restart through the existing owner. Do not invent prior grant provenance for an
unused provider merely to include it in this migration.

## Create a new policy and receipt

From this source checkout, use the offline helper:

```sh
python -m tools.access_policy_migration \
  --source /absolute/private/access-policy-v1.json \
  --provenance /absolute/private/prior-issuer-provenance.json \
  --destination /absolute/private/access-policy-v2.json \
  --receipt /absolute/private/access-policy-migration.json
```

For a future installed package containing this change, the module name is
`atlas_sentinel.tools.access_policy_migration`. Published 0.8.1a0 does not include
this helper. It performs no network discovery and never reads issuer bindings
from gateway configuration.

The two output paths must be distinct, new, absolute and nonsymlink. Their parent
directories must belong to the current account and must not be writable by
others. The helper creates files with mode `0600`, refuses existing destinations
and leaves both input files unchanged. It preserves users, teams, grants and
machine credentials, adds the approved bindings and increments the revision once.

The `sentinel.access-policy-migration-receipt/1` receipt records source,
provenance and output SHA-256 digests, the approval reference, bindings and both
schema versions and revisions. Compare the output with the source, verify the
receipt hashes, and review every binding against its historical approval.
Successful file creation alone is not approval or adoption.

The policy and receipt are published separately. Ordinary failures remove only
files created by that attempt whose identity still matches; they do not remove
concurrently replaced files. A process crash can leave a policy without its
receipt. Do not adopt that incomplete pair: reconcile it and rerun with fresh
output names, then review the complete pair.

## Adopt and roll back deliberately

Keep private backups of the reviewed source policy, provenance and configuration.
Have the existing lifecycle owner select the new policy path and exact matching
issuer bindings for both listeners. Validate configuration before exposure,
then qualify actual login and MCP clients against the approved identity provider.
Do not alter unrelated receivers, grants or credentials during this transition.

If qualification fails, stop remote access through its owner and restore a
reviewed configuration. Do not restore the alias-reassignment risk on an exposed
listener. Backend data remains independent of this policy migration. Local
gateway logout ends only the Sentinel session; upstream login and OAuth token
revocation are separate operations.

## Evidence and limits

Synthetic tests cover two realms with equal subjects and reused signing-key
labels, distinct grants, alias reassignment at startup and reload, cached client
configuration, session/transaction issuer checks, disabled or revoked users,
and policy changes between backend reads and responses. Migration tests cover
exact input digests, invalid or incomplete mappings, private paths, no overwrite,
bounded input and failure cleanup.

These fixtures establish the checked source boundary. They do not establish real
Keycloak or Google interoperability, certificate/host readiness, multi-device
behavior, operational adoption or publication of this change.
