---
name: sentinel-integration-review
description: Review a proposed Sentinel source, adapter, schema or consumer change against the adopted observability boundary. Use for compatibility and evidence-claim review, not installing integrations or operating agents.
---

# Review a Sentinel integration

Review the specific proposed change and its consumer claim. Reuse the adopted
[integration decision](../../../docs/INTEGRATION.md) and
[MCP decision](../../../docs/research/DRTW-mcp-server.md); do not create a second
collector, queue or controller merely because a new interface is convenient.

## Trace the contract before judging the claim

Record the candidate source/exporter/receiver versions, configured scope and
consumer. Distinguish an immutable source pin from a moving repository link,
an installed package label and a tested deployment. Compare the affected fields
through [source to claim](../../suite/patterns/source-to-claim.md): source route,
emission, normalization, retained shape, projection and final statement.

Check the actual receiver mode. Explicit MCP startup `--mode shared` selects
namespaced routing; default `legacy` retains single-project routing. Shared
status/roster/history, combined snapshot and coverage are supported; namespaced
intake/evidence/hooks remain unavailable. The namespace server has explicit
stable IDs and separate journals. Do not accept guessed route prefixes, cross-namespace cursor reuse,
implicit default selection or a selector presented as authentication. Native
OpenRig lifecycle and queue authority stays upstream.

For an MCP change, preserve fixed read destinations, closed arguments, bounded
responses/deadlines and identity checks appropriate to its documented receiver
mode. Tool annotations and catalog descriptions are not access controls.
Prompts, role instructions and static resources do not add collection or native
action authority. Suite MCP prompts use catalog command IDs with zero arguments
and startup-bound context; retrieving a prompt performs no receiver read.

## Qualify only what the evidence covers

Use the [source coverage acceptance gates](../../../docs/reference/source-coverage.md#deferred-domains-and-acceptance-gates)
for any expansion. A source route existing does not justify collecting its
contents. Require explicit provenance, freshness/admission, privacy exclusions,
failure meaning and migration implications for the changed contract.

Choose targeted existing fixtures relevant to the change and report whether they
were inspected, executed, skipped or failed. Constructed OTLP fixtures can prove
normalization behavior; they do not qualify a live exporter. If executing checks
within review scope, use isolated fixtures and preserve running services and
foreign state. Do not infer production capacity, live adoption or release
acceptance from a passing build or fixture screenshot.

Prioritize findings by the unsupported claim or broken invariant. State the
evidence, affected scope, concrete consequence and smallest corrective action.
Keep deliberately excluded prompt/transcript/body data excluded. If no change is
required, state the reviewed boundary and remaining untested conditions rather
than adding generic hardening work.

Deliver a [read-only handoff](../../suite/patterns/read-only-handoff.md). This role
does not install packages/skills, publish, edit user-scope configuration, activate
collectors, modify OpenRig or send work to agents merely to complete a review.
