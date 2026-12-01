# DRTW: Sentinel MCP adapter

Decision date: 2026-11-30. Status: selected for development; this is not a
qualified 0.8.0a0 release. Scope: a read-only, project-bound stdio adapter to the
existing Sentinel receiver. It neither collects telemetry nor controls agents.

## Reuse discovery

The repository already owns strict JSON Schemas, bounded HTTP projections and
coverage identity. Reuse these rather than introducing a second observation
store. Python's `http.client` supplies direct loopback HTTP without proxy or
redirect behavior. Existing documentation uses Markdown, local SVG and
PlantUML. No adopted Sentinel MCP server or decision report was found.

Primary sources reviewed on the decision date:

| Candidate | Evidence and fit | Disposition |
| --- | --- | --- |
| Official Python SDK, low-level `Server` | [SDK source](https://github.com/modelcontextprotocol/python-sdk), [installation](https://py.sdk.modelcontextprotocol.io/get-started/installation/), [PyPI](https://pypi.org/project/mcp/2.3.0/). Version 2.3.0 provides protocol handling, stdio, typed results and explicit callbacks. | Select; exact JSON Schema validation stays in Sentinel. |
| Official Python SDK, high-level `MCPServer` | [SDK documentation](https://py.sdk.modelcontextprotocol.io/). Convenient function-derived schemas; installed argument model permits extra fields by default. | Runner-up; would require extra validation around every function. |
| Prefect FastMCP | [Project](https://github.com/PrefectHQ/fastmcp), [PyPI](https://pypi.org/project/fastmcp/). Independently packaged server framework, version 4.2.6 at review. | Useful broader framework; unnecessary second abstraction here. |
| Official TypeScript SDK | [Project](https://github.com/modelcontextprotocol/typescript-sdk). Protocol implementation in another runtime. | Valid for a TypeScript product; adds Node distribution/lifecycle to this Python CLI. |
| Custom stdlib JSON-RPC | [MCP specification](https://modelcontextprotocol.io/specification/latest). No additional library, but framing, lifecycle, negotiation and errors become Sentinel maintenance. | Reject: recreates the protocol. |
| Existing OpenRig tools | [OpenRig integration decision](../INTEGRATION.md). Existing source/control boundaries are upstream, not a Sentinel query service. | Reuse its evidence via the receiver; do not wrap control commands. |

## Ranked decision

Scores are engineering judgments on a 1–5 scale, not measured security or
popularity metrics. Weights: security 0.30, adoption 0.25, compatibility 0.25,
maintenance 0.15, bundle cost 0.05. Adoption reflects an official SDK versus an
additional framework; download counts, independent security audits and support
guarantees were not established.

| Finalist | Security | Adoption | Compatibility | Maintenance | Bundle | Weighted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Official low-level Python SDK | 4 | 5 | 5 | 4 | 3 | 4.45 |
| Official high-level Python SDK | 4 | 5 | 4 | 4 | 3 | 4.20 |
| Prefect FastMCP | 4 | 4 | 4 | 4 | 2 | 3.90 |

Pin `mcp==2.3.0` in an optional `mcp` extra. Declare `jsonschema` explicitly
because Sentinel calls it directly. Core installation stays dependency-free.
The installed SDK was inspected instead of adapting obsolete 1.x examples.
The resolved isolated development environment passed `pip-audit` with no known
vulnerabilities on 2026-11-30; this does not establish absence of vulnerabilities
or guarantee future resolutions. Dependency updates require adapter tests.

## Implementation constraints and acceptance

- Only stdio MCP; seven fixed GET tools and allowlisted static resources.
- Explicit numeric IPv4 loopback URL, project ID and namespace at startup.
  Tools cannot select destinations, files, credentials or commands.
- Coverage identity before and after each data read, with the same receiver
  epoch. This detects restart/retarget races, not a cryptographic trust boundary
  against another hostile process with the same local account.
- Existing schemas validate every response. Unknown fields, malformed JSON,
  wrong identity and oversized responses fail closed with fixed errors.
- Bounded deadline, response bytes and concurrent calls. No background polling,
  cache, automatic retry, HTTP listener or SSE subscription.
- Preserve payload timestamps, source limits, stale/unavailable states and
  independent replay cursors. Returned metadata remains untrusted data.
- Test real SDK stdio discovery/calls/resources, legacy session negotiation,
  an isolated receiver, identity changes, malformed responses, input bounds,
  timeouts and packaging. Documentation includes editable UML and rendered SVG.

See the [MCP guide](../guides/mcp.md), [MCP reference](../reference/mcp.md) and
[architecture](../design/mcp-architecture.md). The 0.8 release gate additionally
requires namespace registration and a two-project server/UI slice; this adapter
alone does not satisfy that milestone.

## Source increment: prompts and shared receiver mode

The specialist-suite increment reuses the selected SDK's `on_list_prompts` and
`on_get_prompt` callbacks plus the existing static resource mechanism. Four
no-argument prompts load from one versioned role/command/pattern catalog; neither
retrieval nor catalog discovery performs a receiver read. No new framework or
runtime dependency is introduced. Offline behavior evaluations use typed claims
and action intents with a separate candidate-input export, rather than matching
phrases in generated prose.

Explicit `--mode shared` reuses the existing per-namespace stores and unchanged
wire schemas. Two additive shared read routes supply v2 snapshot and v3 coverage;
v1 clients and ingest behavior are preserved. Coverage/epoch checks are retained,
and unsupported shared intake/evidence stay unavailable. The
[mode reference](../reference/mcp.md#receiver-modes) and
[focused verification](../reference/mcp-verification.md#specialist-suite-and-shared-mode-increment)
record implementation and limits. Installation, publication and live adoption
are separate gates; this is a bounded extension of the adopted decision.
