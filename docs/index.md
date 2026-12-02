# Documentation

Start with [guided project setup](guides/guided-setup.md) and the illustrated [Sentinel/OpenRig foundation](guides/openrig-foundation.md).

Sentinel is a local observability companion for OpenRig-managed fleets. Start with a small roster, understand the evidence model, then connect a verified exporter.

## Guides

| Guide | Outcome |
| --- | --- |
| [Getting started](guides/getting-started.md) | Install and initialize an empty local monitor. |
| [Project preparation](guides/project-setup.md) | Validate declarations and review isolated rig preparation. |
| [Optional shared UNH overlay](guides/unh-overlay.md) | Enable the existing local overlay and explicit loopback publication. |
| [Project-owned web entry](guides/project-web-entry.md) | Serve inspectable project HTML while reusing packaged assets and the existing monitor. |
| [Optional OpenRig coverage card](guides/openrig-companion.md) | Review the pinned, default-off upstream source patch and its separate activation. |
| [Operations](guides/operations.md) | Connect the exporter, bind identities, preserve history, and troubleshoot. |
| [MCP client setup](guides/mcp.md) | Optional read-only stdio adapter, binding, limits and removal. |
| [Specialist suite](guides/specialist-suite.md) | Select a role, retrieve a reusable prompt and evaluate bounded evidence decisions offline. |
| [Identity deployment preparation](guides/identity-deployment.md) | Prepare a reusable Keycloak service; activation and Sentinel authentication remain separate qualification. |
| [Google sign-in and local recovery](guides/identity-google-login.md) | Prepare the selected login policy, OAuth client and account-admission checks. |
| [Interactive API explorer](guides/api-explorer.md) | Browse schemas and execute labeled fixture requests. |
| [GitHub Pages](guides/github-pages.md) | Build and publish the static knowledge site. |
| [Release preparation](guides/releasing.md) | Build and validate distributions for GitHub and PyPI. |
| [0.8.0a0 prerelease guide](guides/release-0.8.0a0.md) | Install the namespace/setup alpha, review compatibility, migrate bindings offline and verify adoption. |
| [0.7.0a0 prerelease guide](guides/release-0.7.0a0.md) | Configure optional GitHub/desktop sources; review published artifacts, acceptance evidence and source limits. |

## Wiki

- [Wiki and FAQ](wiki/index.md)
- [Architecture](wiki/architecture.md)
- [Observation model](wiki/observation-model.md)

## Reference and specifications

- [CLI reference](reference/cli.md)
- [HTTP API](reference/api.md)
- [Interactive OpenAPI explorer](../site/api/index.html)
- [MCP tools and resources](reference/mcp.md)
- [Schema and type catalog](reference/contracts.md)
- [Offline binding migrations and historical configuration epochs](design/configuration-epochs.md)
- [Optional native evidence](reference/native-evidence.md)
- [Source coverage and missing-data diagnosis](reference/source-coverage.md) — exact OpenRig/exporter pins, retained fields and explicit gaps.
- [V3 evidence and coverage API](reference/api.md#optional-evidence-and-coverage--available-since-070a0)
- [Synthetic evidence configuration and validation](reference/cli.md#synthetic-configuration-validation-without-activation)
- [Asynchronous performance follow-up](reference/async-performance.md) — keep the adopted clock index; measured costs and limits.
- [Integration decision: ADR-S01](INTEGRATION.md)

## Project information

- [Status and validation](STATUS.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Brand and style guide](brand/style-guide.md)
- [Documentation reuse research](research/DRTW-public-documentation.md)
- [OpenRig public navigation reference](research/openrig-what-is-navigation-2026-12-02.md) — time-bounded public route index, with source and verification limits.
- [OpenRig compatibility and UI refactor plan](design/openrig-compatibility-refactor-plan.md) — reviewed proposals, evidence limits, and phased acceptance.
- [Source-to-UI capability audit](design/async-capability-matrix.md)
- [Independent evidence source contract](design/evidence-sources-v3.md)

**0.8.0a0** adds explicit local namespaces, guided setup, optional MCP/TUI interfaces, portable specialist resources, private identity receipts and offline binding migrations. Consult [release acceptance](guides/release-0.8.0a0.md) for publication and verification state. Observation contract **1.1.0** and preserved simulation contract **1.0.0** remain unchanged. Earlier release records remain historical; they do not qualify later capabilities.

- [0.6.0 async repair upgrade guide](guides/release-0.6.0.md)
- [0.5.0 upgrade and release provenance](guides/release-0.5.0.md)

## Development planning

- [OpenRig UI incorporation plan](wiki/openrig-ui-integration.md) — live interface inventory, operational breadth, data and native action integration, concurrent tracks and acceptance.
- [Useful observation: integration upgrade plan](design/integration-upgrade-plan.md) — prioritized source-to-screen gaps, concurrent ownership, acceptance and rollout.
- [Shared-server pilot acceptance and roadmap](wiki/namespace-pilot-acceptance.md) — proposed 0.8 behavior, teams and selected rollout policy.
- [MCP architecture and UML diagrams](design/mcp-architecture.md) — validated read boundaries and separate integration paths.
- [MCP and explorer verification](reference/mcp-verification.md) — fixture evidence and adoption limits.
- [Database, caching and accessible archives](research/DRTW-tiered-storage.md) — DRTW comparison and qualification plan.
- [Self-hosted identity service](design/identity-service.md) — Keycloak deployment preparation, optional Google sign-in and application authorization boundaries.
