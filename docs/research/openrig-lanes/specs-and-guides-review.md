# Declared specifications and relationship evidence

Reviewed 2026-11-30. Public design summary for the OpenRig 0.7.21 compatibility baseline; later upstream documentation is research, not deployed compatibility evidence.

## Findings and implications

OpenRig 0.7.21 can expose persisted rig, node and edge declarations through its rig read surface. These declarations are useful topology inputs, but they are not observed message traffic.

A proposed Sentinel declaration layer should retain immutable node identifiers, declaration provenance and scope. It must distinguish a planned relation from a running participant, a delivered message or task acceptance. Prefer the smallest supported read surface rather than broad inventory aggregation.

Agent specifications describe intended resources and startup behavior. Schema acceptance does not prove that a runtime implements every optional field. Verify the exact producer version, lifecycle mode and installed behavior before advertising support.

A migration example in upstream documentation is not proof of conversation, worktree or configuration transfer. Preserve existing project controls and qualify actual adoption separately.

## Delivery status

See the [compatibility roadmap](../../design/openrig-compatibility-refactor-plan.md) for delivered and proposed work, and [release status](../../STATUS.md) for actual qualification.

## Primary references

- [OpenRig AgentSpec](https://openrig.dev/specs/agentspec)
- [OpenRig RigSpec](https://openrig.dev/specs/rigspec)
- [Setup reference](https://openrig.dev/docs/setup-reference)
