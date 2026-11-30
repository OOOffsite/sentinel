# Status and readiness

Last reviewed: **2026-11-30 UTC**. This source tree prepares **0.4.1.dev6**, an unpublished development candidate following the **0.4.0** alpha. This page describes implementation readiness; GitHub release and PyPI records are the authority for publication status.

## Publication

[GitHub v0.4.0](https://github.com/OOOffsite/sentinel/releases/tag/v0.4.0), [PyPI 0.4.0](https://pypi.org/project/sentinel-openrig/0.4.0/), and the [documentation site](https://oooffsite.github.io/sentinel/) are published. Registry hashes match, and a clean installation from PyPI passed. See the [publication record](guides/releasing.md#040-publication-record) for commit, artifacts, and validation evidence.

## Compatibility baseline

| Surface | Version / status |
| --- | --- |
| Python package | 0.4.1.dev6 candidate; published 0.4.0, Python 3.11+, zero third-party Python runtime dependencies |
| Observation contract | 1.1.0 |
| Preserved simulation | 1.0.0, unchanged |
| Project initialization | 1.0.0 |
| OpenRig documentation | Reviewed at 0.7.21; installed CLI must be verified |
| Exporter | Pin `1beecce96befec880a93f60b11d83b44d7347620` |
| Runtime requirements | OpenRig plus Node.js 22/24 and the exporter for real telemetry |

## Verified locally

- Six existing module fixture tests pass: schemas, HTTP receiver guards, ingestion, replay, freshness, namespace/instance/configuration behavior, and skill projection.
- Release preparation checks are described in the [release guide](guides/releasing.md).
- Documentation/site validation is recorded in [site verification](design/verification.md).
- The 0.4.1.dev1 candidate adds twelve Node adapter/component regressions and extends the HTTP fixtures to cover packaged assets, traversal rejection and content policies. The 0.4.1.dev2 follow-up adds three regressions for visible simulation connection feedback and dialog validation. Candidate package and UI evidence is recorded in [package UI verification](design/package-ui-verification.md).

Fixture results establish local behavior, not real upstream integration, provider capacity, or production readiness.

## Release validation and production gates

The published 0.4.0 release preparation passed strict wheel/source metadata checks, archive validation, and clean isolated installation on Python 3.11, 3.12, 3.13, and 3.14. The six fixtures also passed against each installed wheel. See the [release guide](guides/releasing.md) for the exact scope and publishing procedure. These historical checks are not evidence for the development candidate.

Before production use:

- Test the exact pinned exporter against the actual installed OpenRig version.
- Establish immutable seat bindings and approve a measured pilot before real fleet operations.
- Validate retention, backpressure, bounded journal growth, boot/staleness behavior, and sustained capacity before production claims.

Publication does not establish live exporter interoperability or production readiness. The 128-seat ceiling is an implementation limit, not a tested performance level. Future automated PyPI publication requires separately configured Trusted Publishing.

## License

The maintainer selected [Apache-2.0](../LICENSE). Sentinel and the upstream exporter are separate projects with separate provenance. Brand guidelines do not claim trademark registration.

## Harness readiness

Public documentation and package preparation do not establish Unified Live Harness adoption. No project adoption manifest or runtime acceptance evidence was established by this work. Global harness configuration and live sessions remain outside the release preparation scope; readiness remains unverified.

## Documentation change record

The 0.4.0 release added the public README, consistent branding, marketing site, wiki, guides, reference catalog, static-site checks, and release packaging controls. The 0.4.1.dev1 candidate reuses shared native UI components across live observation, simulation, and the static preview, and includes their assets in the installable package. The 0.4.1.dev2 candidate adds a bounded desktop composition with all modules visible and compact observed controls in an in-flow footer; narrow viewports retain normal document scrolling. Observation contract 1.1.0 and simulation 1.0.0 remain unchanged; no implicit schema migration is introduced. See the [presentation parity record](design/live-observed-parity.md) for verification boundaries.

Native evidence is an opt-in local candidate: retained transport receipts and rig-scoped health metadata only. Project mission indexing is unbound, immutable communication edges and accepted outcomes remain unavailable. See [the contract and enabling guide](reference/native-evidence.md).

The dev4 candidate adds default-off shared UNH UI and explicit loopback publication flags. It leaves telemetry/configuration contracts unchanged. Overlay visibility establishes neither harness adoption nor service-control authority; see [the opt-in guide](guides/unh-overlay.md).

## Project entry candidate

The dev6 source supports materializing and explicitly serving a project-owned HTML entry with packaged assets. Source and response hashes make the selected entry inspectable. This adds no telemetry, runtime dependency or data-schema change. Consumer source inspection, installed-artifact verification and browser/runtime adoption remain separate checks; file creation alone is not adoption. See [project-owned entry](guides/project-web-entry.md).
