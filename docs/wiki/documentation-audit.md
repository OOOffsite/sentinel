# Documentation version and publication audit

Reviewed **2026-11-30** against the published **0.7.0a0** prerelease and the **0.6.0** latest non-prerelease. The initial inventory covered all **52 published documentation pages** at source commit `108ce186e2d7b9c412d3bdd03387e9191e61c347`; every page responded successfully and displayed the correct shared header version. The inconsistencies were in page bodies and audience, not those header labels.

This is a version/status and public-audience review, not a fresh runtime, security or capacity certification. The table records findings **before this documentation reconciliation**. Documentation corrections do not implement the remaining roadmap.

## Findings and disposition

- **14 pages: documentation reconciliation.** Shipped behavior was described using candidate, upcoming or unwired status. These descriptions are corrected in this revision.
- **1 page: both.** The compatibility plan mixed completed phases with genuine remaining integration work. Delivered and proposed work are now separated.
- **2 pages: planned logic.** Namespace and storage roadmaps correctly describe unimplemented features. They remain proposals.
- **35 pages: correct or historical.** Older release, source and wire versions are often intentional. Public-audience editing may still apply without changing their technical status.

The [MCP interface](../guides/mcp.md) and [fixture API explorer](../guides/api-explorer.md) were added after the original 52-page inventory. The historical 0.7.0a0 wheel does not contain the MCP adapter. The [0.8.0a0 release record](../guides/release-0.8.0a0.md) supersedes current availability labels; the dated findings and counts below remain an audit of the earlier baseline.

## Page inventory

| Page | Classification before reconciliation | Finding |
| --- | --- | --- |
| [Contributing](../CONTRIBUTING.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Sentinel v0.4.0 — OpenRig-native integration module (ADR-S01)](../INTEGRATION.md) | Documentation | 0.4.0 title and later candidate notes mixed historical ADR and current architecture. |
| [Journal query performance and migration](../PERFORMANCE.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Security](../SECURITY.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Status and readiness](../STATUS.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Sentinel brand guide](../brand/style-guide.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Async reporting capability matrix (source to UI)](../design/async-capability-matrix.md) | Documentation | Source/UI acceptance still described as pending after 0.7.0a0 publication. |
| [Evidence sources v3 wire contract](../design/evidence-sources-v3.md) | Documentation | Implementation-only status omitted completed installed/browser release checks. |
| [Future-clock recovery for the legacy projection](../design/future-clock-recovery.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Optional GitHub Actions build evidence](../design/github-build-evidence.md) | Documentation | Claimed coordinator, persistence, API and UI remained unwired; these shipped in 0.7.0a0. |
| [Shared simulation and observed UI](../design/live-observed-parity.md) | Documentation | Candidate-era UI description omitted shipped SSE and independent source presentation. |
| [Native evidence candidate verification](../design/native-evidence-verification.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [OpenRig compatibility and observed UI refactor plan](../design/openrig-compatibility-refactor-plan.md) | Both | Reconcile completed 0.6/0.7 phases; project-proof, declared relationships and complete multi-domain replay still need implementation. |
| [Shared UI package candidate verification](../design/package-ui-verification.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Product preview provenance](../design/product-preview.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Receiver intake diagnostics](../design/receiver-intake-diagnostics.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Sentinel public site design](../design/site-design.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Documentation and site verification](../design/verification.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Getting started](../guides/getting-started.md) | Documentation | 0.6.0 wheel example needed explicit stable/prerelease channel context. |
| [GitHub Pages](../guides/github-pages.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Sentinel coverage companion (isolated candidate)](../guides/openrig-companion.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Operations](../guides/operations.md) | Documentation | Shipped 0.6.0 behavior called unreleased; bounded migration/ingest measurements described as pending. |
| [Project preparation](../guides/project-setup.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Project-owned web entry](../guides/project-web-entry.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Sentinel 0.5.0: upgrade and provenance](../guides/release-0.5.0.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Sentinel 0.6.0: asynchronous reporting repairs](../guides/release-0.6.0.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [Sentinel 0.7.0a0 prerelease acceptance](../guides/release-0.7.0a0.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Preparing a release](../guides/releasing.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Optional Unified Live Harness overlay](../guides/unh-overlay.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Documentation](../index.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [HTTP API](../reference/api.md) | Documentation | 0.6.0 diagnostics/SSE called unreleased and 0.7.0a0 routes upcoming. |
| [Asynchronous reporting performance follow-up](../reference/async-performance.md) | Correct / historical | Correctly scoped historical release or measurement record; retain its original version and counts. |
| [CLI reference](../reference/cli.md) | Documentation | Shipped optional evidence configuration labeled upcoming. |
| [Contracts and specifications](../reference/contracts.md) | Documentation | Catalog incorrectly denied 0.7.0a0 publication/acceptance; wire versions themselves remain valid. |
| [Optional native metadata evidence](../reference/native-evidence.md) | Documentation | Change stream/intake described as unreleased; native 0.5.0 origin and 0.7.21 source pin remain correct. |
| [DRTW: asynchronous reporting](../research/DRTW-async-reporting.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Async transport reuse decision](../research/DRTW-async-transport-decision.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [DRTW: planning documentation in the project wiki](../research/DRTW-planning-wiki.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [DRTW: project-owned Sentinel entry](../research/DRTW-project-web-entry.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [DRTW: public documentation and GitHub Pages](../research/DRTW-public-documentation.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [DRTW: durable storage, caching and accessible archives](../research/DRTW-tiered-storage.md) | Logic (planned) | Correctly recommended: PostgreSQL/cache/accessible seven-day archives are not implemented storage backends. |
| [DRTW: shared UNH overlay](../research/DRTW-unh-overlay.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [DRTW: GitHub build evidence for Sentinel](../research/github-build-evidence.md) | Documentation | Dated research still described the adopted collector and integrated panel as future work. |
| [OpenRig evidence, project binding, and identity research](../research/openrig-lanes/evidence-and-identity.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [OpenRig operating-model review](../research/openrig-lanes/operating-model-review.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [OpenRig specs and guides: reviewed evidence and Sentinel implications](../research/openrig-lanes/specs-and-guides-review.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [OpenRig startup, capabilities, routing and independent review](../research/openrig-lanes/startup-capabilities-and-review.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [OpenRig transport, browser boundaries, and delivery evidence](../research/openrig-lanes/transport-and-auth.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Architecture](architecture.md) | Documentation | Diagram omitted independent sources and newer read surfaces; native finite reads remain valid terminology. |
| [Sentinel wiki](index.md) | Correct / historical | No version/status contradiction found; preserve the stated source, contract and qualification limits. |
| [Shared-server pilot: acceptance and delivery plan](namespace-pilot-acceptance.md) | Logic (planned) | Correctly proposed: shared namespaces, onboarding/hooks, remote access and workload qualification still require implementation. |
| [Observation model](observation-model.md) | Documentation | Clock admission and receiver notifications incorrectly labeled unreleased. |

## Public release policy

`main` and GitHub Pages contain externally useful product documentation. Design records explain decisions, alternatives, interfaces and release evidence without consumer inventories, workstation/session details or internal coordination history. Detailed working notes belong on development branches and are excluded from the publication manifest. A branch in a public repository is not private storage.

The site now uses an explicit file inventory and rejects known private-context patterns. New Markdown, JSON and assets are not published merely because they exist under a scanned directory. Preview data is an authored fictional software-team example using the real shared renderer. The Pages workflow permits the main branch only.

Legacy public import paths, simulation wire keys and publisher schema identifiers remain unchanged for compatibility. These are protocol identifiers, not consumer inventory. Removing them requires a separately versioned compatibility migration; cosmetic editing must not silently break existing clients.

## Version maintenance rules

- Package release, API route, wire schema, internal projection and upstream source versions are distinct.
- Historical release notes and benchmark results retain the versions they measured.
- Reference pages describe shipped behavior and link to exact release acceptance.
- Proposed features and post-release development interfaces are labeled explicitly.
- Review status text and capability tables during every release, not only the shared version badge.

See [current release status](../STATUS.md), [contracts](../reference/contracts.md) and [public publication procedure](../guides/github-pages.md).
