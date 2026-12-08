# Sentinel wiki

Start with [guided project setup](../guides/guided-setup.md) and the illustrated [Sentinel/OpenRig foundation](../guides/openrig-foundation.md).

The wiki lives alongside the code and is published with the site. Documentation changes can be reviewed with implementation changes; there is no separate Wiki repository to synchronize.

The latest verified published package is **0.8.1a0 alpha**, available on
[GitHub](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.1a0) and
[PyPI](https://pypi.org/project/sentinel-openrig/0.8.1a0/). See the
[release guide](../guides/release-0.8.1a0.md),
[operations](../guides/openrig-gap-operations.md) and
[gap delivery ledger](../planning/openrig-gap-delivery-ledger.md) for the exact
source, release and qualification boundaries. [Pages delivery](../STATUS.md)
and consumer upgrades remain separately tracked.

## Learn the model

- [Architecture](architecture.md): component responsibilities and data flow.
- [Observation model](observation-model.md): identity, freshness, replay, and uncertainty.
- [Source coverage](../reference/source-coverage.md): source routes, retained fields, unsupported data and missing-data decisions.
- [Exporter identity receipts](../design/exporter-identity-receipts.md): private mapping candidates, custody and receiver corroboration; native owner qualification remains separate.
- [Receiver binding state](../design/receiver-binding-state.md): atomic mapping and per-field observation provenance in 0.8.1a0; explicit limits on live identity claims.
- [Owner acquisition witness proposal](../design/owner-witness-proposal.md): closed candidate content, qualified acquisition requirements and unresolved owner/observation boundaries; no supported acquisition API.
- [Witness content validation](../design/owner-witness-validation.md): byte/semantic comparisons and single-use local contexts in 0.8.1a0; owner qualification remains unavailable.
- [Task and finite-history evidence](../design/task-evidence.md): admitted roots and handoff successors, independent revisions and explicit proof/source limits.
- [Fleet and resource evidence](../design/fleet-evidence.md): passive hierarchy/catalog metadata, declared relationships and safe current-identity native links.
- [Retained recovery](../design/recovery-retention.md): independent history, original receipt age and bounded collection without service control.
- [Local tiered archive](../guides/tiered-archive.md): explicit offline migration, verified objects before eviction and bounded replay.
- [Authenticated gateway](../guides/authenticated-gateway.md) and [OAuth remote MCP](../guides/remote-mcp.md): distinct protected observation boundaries with admitted principals and namespace grants.
- [Issuer-bound policy qualification](../guides/identity-qualification.md): unreleased `/2` policy, exact issuer identity, legacy migration, prior approval evidence and rollback; published 0.8.1a0 still uses `/1`.
- [MCP architecture](../design/mcp-architecture.md): editable UML, bounded reads and agentic integration boundaries.
- [Specialist suite](../guides/specialist-suite.md): skill/role catalog, prompts, evidence patterns and offline behavior evaluation.
- [Interactive API explorer](../../site/api/index.html): rendered schemas and synthetic request/state examples.
- [Integration decision](../INTEGRATION.md): ADR-S01 and proposed enhancements.
- [OpenRig compatibility plan](../design/openrig-compatibility-refactor-plan.md): source-backed proposals for the existing UI, with version and acceptance limits.

## Documentation maintenance

- [Version and public-audience audit](documentation-audit.md): page inventory, historical records and remaining implementation.

## Planned development

- [OpenRig gap delivery ledger](../planning/openrig-gap-delivery-ledger.md): which findings shipped, which have candidate implementations and which still require source contracts or live qualification.
- [OpenRig UI incorporation plan](openrig-ui-integration.md): live capability review, full operational scope, Sentinel gaps, concurrent implementation tracks and acceptance journeys.
- [Shared-server pilot acceptance and delivery plan](namespace-pilot-acceptance.md): draft 0.8 requirements, specialist teams, milestone gates, source limits and verification. Publication is not implementation or launch approval.

- [Storage, cache and archive research](../research/DRTW-tiered-storage.md): PostgreSQL, Redis-compatible caching and queryable cold history; recommendation and qualification limits.
- [Identity and authorization research](../research/DRTW-gate3-agent-auth.md): browser login, producer credentials, agent access and the selected direct/team grant requirements.
- [Self-hosted identity service](../design/identity-service.md): reusable Keycloak deployment preparation, optional Google sign-in, organization boundaries and later redundancy.
- [Identity deployment guide](../guides/identity-deployment.md): configuration downloads, offline checks, ingress, secret handling and recovery.
- [Google sign-in and local recovery](../guides/identity-google-login.md): selected initial login policy, OAuth client preparation and controlled admission.
- [Self-hosted provider comparison](../research/DRTW-self-hosted-identity.md): provider selection for a reusable hosted service and its operating costs.
- [Detailed OpenRig dependency analysis](../research/openrig-gate3-analysis.md): pinned architecture, MCP grants, telemetry limits and concrete shared-server compatibility gaps.
- [Documentation patterns and illustrations](../research/DRTW-planning-wiki.md): reuse record for the planning wiki.

## Frequently asked questions

### Does Sentinel run agents?

No. OpenRig controls agents and queues. The separate preparation CLI can explicitly create isolated worktrees and generated resources after plan review, but does not launch agents.

### Why are seats unknown?

A planned seat may have no binding, no supported sample, a stale sample, a future timestamp, or insufficient presence evidence. See the [observation model](observation-model.md).

### Can I watch messages between agents?

Current exported metadata does not establish authoritative sender/receiver pairs. Sentinel reports `communication_available: false`; it does not invent directed messages or substitute simulation.

### Does working mean coding?

No. It means sampled working activity. Coding, testing, and review phases need additional authoritative evidence and verified semantic mapping.

### Is Sentinel an OpenRig plugin?

It is an independent companion. Optional manifests provide a read-only monitor skill for unmanaged sessions. Managed agents should use native OpenRig resource projection. No daemon UI plugin registration is claimed.

### Can the monitor run on the internet?

The receiver is loopback-only and trusts the local OS account. Published
0.8.1a0 provides optional HTTPS/OIDC and OAuth MCP observation
listeners with separate access policies; actual provider/TLS/client deployment
still requires qualification. The earlier 0.8.0a0 release has no remote
authentication boundary. The public site contains only documentation. See the
[gateway guide](../guides/authenticated-gateway.md) and
[release limits](../guides/release-0.8.1a0.md).

### Where do I begin?

Read [getting started](../guides/getting-started.md), then [operations](../guides/operations.md). The [contract catalog](../reference/contracts.md) is for consumer implementers.
