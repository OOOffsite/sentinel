# Status and readiness

Last reviewed: **2026-11-30 (America/New_York)**. Current package: **0.5.0 alpha**. Published on GitHub and PyPI; artifact hashes match. See the [publication record](guides/releasing.md#050-publication-record) for exact commit, workflow runs and clean-install evidence.

## Distribution and provenance

- [GitHub 0.5.0 release](https://github.com/OOOffsite/sentinel/releases/tag/v0.5.0)
- [PyPI 0.5.0](https://pypi.org/project/sentinel-openrig/0.5.0/)
- [Documentation site](https://oooffsite.github.io/sentinel/)
- [Upgrade instructions and development provenance](guides/release-0.5.0.md)

The release consolidates dev1–dev6 and canonical journal-performance work. Those local candidates retain their commit history and known artifact hashes; they were not intermediate public releases. The initial 0.4.0 [publication record](guides/releasing.md#040-publication-record) remains historical evidence.

## Compatibility

| Surface | Current baseline |
| --- | --- |
| Python | 3.11+, no third-party Python runtime dependencies |
| Observation/configuration | 1.1.0; preserved |
| Simulation | 1.0.0; separate and preserved |
| Combined snapshot | Additive v2 API, envelope 2.0.0 |
| Internal journal projections | Version 1; transactional first-open backfill |
| OpenRig native API reviewed | 0.7.21; verify the installed version |
| Exporter commit | `1beecce96befec880a93f60b11d83b44d7347620` |
| Integration prerequisites | OpenRig, Node.js 22/24 and the separately obtained exporter |

## Verification

The complete local release suite passes **39 Python tests and 54 Node tests, zero skips**, with the exact pinned upstream exporter. Coverage includes ingestion/replay, uint64 ordering, dedupe, old-journal migration, preserved native samples, request guards, shared UI adapters, native projections, UNH opt-in and project-owned entry boundaries. The generated product preview and documentation build are checked independently.

The [release workflow run](https://github.com/OOOffsite/sentinel/actions/runs/46377449359) passed all suites against the installed wheel on Linux Python 3.11–3.14. A fresh PyPI installation also passed both CLI checks, package resource comparisons and file-only entry materialization. Prior dev6 consumer browser adoption established its own source hash, overlay and telemetry evidence. A new consumer still verifies its own installed artifact and runtime.

The [performance report](PERFORMANCE.md) attributes the original synthetic 780,000-record benchmark to its source commit. Those warm sequential measurements do not establish sustained production throughput or capacity. First-open backfill needs a consistent backup, storage headroom and a controlled service-owner rollout.

## Supported evidence and limits

Shared native UI components power observation, simulation and the static product preview. Observed mode never fills missing activity from simulation. Native evidence is opt-in and limited to retained transport receipts and bounded rig health. Immutable communication edges, accepted task/build outcomes and project-bound mission outcomes remain unavailable where authoritative evidence is absent.

UNH overlay and project-owned entry selection are explicit. Source inspection, successful file creation, a listening port and a passing build are distinct from runtime adoption. Global harness configuration and live sessions are outside package publication. See the [overlay guide](guides/unh-overlay.md) and [entry guide](guides/project-web-entry.md).

The 128-seat ceiling is an implementation limit, not a validated capacity claim. Retention, backpressure, bounded journal growth, remote authentication and sustained contention require separate work. Verify the installed OpenRig version, exporter, immutable identity bindings and measured pilot before production use.

Licensed under [Apache-2.0](../LICENSE). Publication does not certify production readiness.
