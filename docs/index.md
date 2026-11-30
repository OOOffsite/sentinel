# Documentation

Sentinel is a local observability companion for OpenRig-managed fleets. Start with a small roster, understand the evidence model, then connect a verified exporter.

## Guides

| Guide | Outcome |
| --- | --- |
| [Getting started](guides/getting-started.md) | Install and initialize an empty local monitor. |
| [Project preparation](guides/project-setup.md) | Validate declarations and review isolated rig preparation. |
| [Optional shared UNH overlay](guides/unh-overlay.md) | Enable the existing local overlay and explicit loopback publication. |
| [Project-owned web entry](guides/project-web-entry.md) | Serve inspectable project HTML while reusing packaged assets and the existing monitor. |
| [Operations](guides/operations.md) | Connect the exporter, bind identities, preserve history, and troubleshoot. |
| [GitHub Pages](guides/github-pages.md) | Build and publish the static knowledge site. |
| [Release preparation](guides/releasing.md) | Build and validate distributions for GitHub and PyPI. |

## Wiki

- [Wiki and FAQ](wiki/index.md)
- [Architecture](wiki/architecture.md)
- [Observation model](wiki/observation-model.md)

## Reference and specifications

- [CLI reference](reference/cli.md)
- [HTTP API](reference/api.md)
- [Schema and type catalog](reference/contracts.md)
- [Optional native evidence](reference/native-evidence.md)
- [Integration decision: ADR-S01](INTEGRATION.md)

## Project information

- [Status and validation](STATUS.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Brand and style guide](brand/style-guide.md)
- [Documentation reuse research](research/DRTW-public-documentation.md)
- [OpenRig compatibility and UI refactor plan](design/openrig-compatibility-refactor-plan.md) — reviewed proposals, evidence limits, and phased acceptance.
- [Source-to-UI capability audit](design/async-capability-matrix.md)

Package **0.6.0**, observation contract **1.1.0**, preserved simulation contract **1.0.0**. Read the status page for the distinction between local fixture validation and real upstream interoperability.

- [0.6.0 async repair upgrade guide](guides/release-0.6.0.md)
- [0.5.0 upgrade and release provenance](guides/release-0.5.0.md)
