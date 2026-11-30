# Startup and capability compatibility

Reviewed 2026-11-30. Public design summary for the OpenRig 0.7.21 compatibility baseline; later upstream documentation is research, not deployed compatibility evidence.

## Findings and implications

Negotiate capabilities separately: package version, MCP protocol revision, app-job schema and native connection capabilities answer different questions. One advertised version does not establish all supported operations.

The native-source baseline reviewed for Sentinel is OpenRig 0.7.21. Later 0.7.22–0.7.26 documentation describes additional startup and workflow behavior; those pages are not evidence that a 0.7.21 installation has the later behavior. Conversely, a feature described on a newer page may already exist in an older build.

Resume, fresh start and fork are distinct lifecycle operations. Exact resume may not replay startup content, and a fork needs its own verified identity. Stored continuity policy fields must not be treated as active recovery if the installed implementation does not execute them.

Human-answer controls, credentials and service recovery are outside Sentinel's observation authority. Any future control interface requires a separate design, authorization boundary, durable request identity and independent effect verification.

## Delivery status

See the [compatibility roadmap](../../design/openrig-compatibility-refactor-plan.md) for delivered and proposed work, and [release status](../../STATUS.md) for actual qualification.

## Primary references

- [OpenRig startup](https://openrig.dev/specs/agent-startup-guide)
- [OpenRig AgentSpec](https://openrig.dev/specs/agentspec)
- [OpenRig setup](https://openrig.dev/docs/setup-reference)
