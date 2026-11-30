# Evidence, project proof and identity

Reviewed 2026-11-30. Public design summary for the OpenRig 0.7.21 compatibility baseline; later upstream documentation is research, not deployed compatibility evidence.

## Findings and implications

The supported retained outbox describes recorded addresses and delivery state. It does not establish both immutable seat endpoints and their historical group membership. Never join a historical address to today's occupant and label it observed communication.

OpenRig 0.7.21 exposes project-proof reads with explicit project/root/scope selection. A Sentinel integration would require independently pinned project identity, bounded scope selection, separate source admission and retained history. Global mission names alone are insufficient.

Readiness and current requirement acceptance are separate from generic task completion, build results and artifact provenance. Current acceptance can decrease when a requirement changes. Preserve denominator, revision, eligibility and unknown coverage; missing proof is not a passing result.

Project-proof collection remains proposed. Existing native evidence 1.0.0 must not be widened silently. A future projection needs a new reviewed configuration and wire contract, including migration and rollback.

## Delivery status

See the [compatibility roadmap](../../design/openrig-compatibility-refactor-plan.md) for delivered and proposed work, and [release status](../../STATUS.md) for actual qualification.

## Primary references

- [OpenRig proof](https://openrig.dev/docs/work-tree)
- [OpenRig telemetry](https://openrig.dev/docs/telemetry)
