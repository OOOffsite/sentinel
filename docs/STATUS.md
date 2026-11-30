# Status and readiness

Last reviewed: **2026-11-30 (America/New_York)**. **0.6.0 alpha is published on GitHub and PyPI.** Tag `v0.6.0` identifies `601b22950117c41890aca06059fb9b664a04ca89`; both registries match the checked artifact hashes in the [publication record](guides/releasing.md#060-publication-record).

Current source candidate: **0.7.0a0**, an explicit prerelease for optional GitHub and desktop sources, independent evidence revisions, and a coverage API. Package, rendered integration and publication checks are being completed in the [prerelease guide](guides/release-0.7.0a0.md). The separate OpenRig coverage-card patch requires its own explicit installation; package installation does not modify OpenRig.

## Distribution and provenance

- [GitHub 0.6.0 release](https://github.com/OOOffsite/sentinel/releases/tag/v0.6.0)
- [PyPI 0.6.0 distribution](https://pypi.org/project/sentinel-openrig/0.6.0/)
- [Documentation site](https://oooffsite.github.io/sentinel/)
- [0.6.0 upgrade and acceptance](guides/release-0.6.0.md)
- [0.6.0 publication record](guides/releasing.md#060-publication-record)
- [0.5.0 publication record](guides/releasing.md#050-publication-record)

The release adds bounded notifications, request diagnostics, browser recovery and additive future-clock recovery. Development commits remain in the release ancestry; no intermediate registry releases are reconstructed.

## Compatibility

| Surface | Current baseline |
| --- | --- |
| Python | 3.11+, no third-party Python runtime dependencies |
| Observation/configuration | 1.1.0; preserved |
| Simulation | 1.0.0; separate and preserved |
| Combined snapshot | Additive v2 API, envelope 2.0.0 |
| Internal journal projections | Original version 1 plus admission version 1; transactional first-open backfill |
| OpenRig native API reviewed | 0.7.21; verify the installed version |
| Exporter commit | `1beecce96befec880a93f60b11d83b44d7347620` |
| Integration prerequisites | OpenRig, Node.js 22/24 and the separately obtained exporter |

## Verification of the 0.6.0 baseline

The release passes 97 Python tests and 85 Node tests with zero skips, including 16 future-clock regression cases and 23 independent wire tests, with the exact pinned upstream exporter. Browser fixtures cover notification coalescing, fallback, replay, error visibility and strict intake diagnostics. Independent real-browser checks cover seven tabs sharing four streams, native-only updates, receiver outage/restart and narrow HTML navigation. The installed local wheel passed the same complete suites; the final [release build and all four Linux Python 3.11–3.14 wheel jobs](https://github.com/OOOffsite/sentinel/actions/runs/46392238372) also passed. Both registry artifact hashes were verified; a fresh index installation is a separate check.

A bounded compatibility check using the actual 0.5.0 PyPI-installed module verified unchanged no-future snapshots and raw rows, reopening the migrated journal with the old package, appending observations, and reading those observations with the new projection. The installed candidate on an isolated real OpenRig repair rig also verified exporter outage, durable pending replay, duplicate retry, unchanged checkpoint identity/history, and automatic browser updates after Follow, with no console warnings or errors. All 47 final-wheel runtime files match that candidate byte-for-byte. This is completed acceptance for the tested core scope, not adoption by unrelated consumers. Real hidden-tab behavior, Safari/Firefox and the optional overlay under COOP remain unqualified.

First-open backfill needs a consistent backup, storage headroom and a controlled service-owner rollout. The [clock design](design/future-clock-recovery.md) explains the intentional behavior change for any source timestamp ahead of its receipt. The completed [0.6.0 scale comparison](PERFORMANCE.md#060-clock-recovery-measurement) used 1,291,336 metric rows across 128 nodes: first open took 31.818 seconds and the reported database grew by 124,760,064 bytes. Ingest cost increased; the maximum measured 1,271-row ingest was 4,654.69 ms, close to the exporter's five-second request timeout on the loaded shared host. Peak WAL, concurrent exporter timeouts and sustained throughput were not measured. These results do not certify capacity. The [follow-up index comparison](reference/async-performance.md) recommends retaining the index; one maximum-size direct ingest reached 6.5 seconds on the loaded host.

## Supported evidence and limits

Shared native UI components power observation, simulation and the static product preview. Observed mode never fills missing activity from simulation. Native evidence is opt-in and limited to retained transport receipts and bounded rig health. Immutable communication edges, accepted tasks and project-bound mission outcomes remain unavailable where authoritative evidence is absent. The 0.7.0a0 candidate adds selected GitHub job outcomes and reported desktop turns as separately bound domains; neither establishes mission acceptance or fleet node ownership.

UNH overlay and project-owned entry selection are explicit. Source inspection, successful file creation, a listening port and a passing build are distinct from runtime adoption. Global harness configuration and live sessions are outside package publication. See the [overlay guide](guides/unh-overlay.md) and [entry guide](guides/project-web-entry.md).

The 128-seat ceiling is an implementation limit, not a validated capacity claim. Retention, backpressure, bounded journal growth, remote authentication and sustained contention require separate work. Verify the installed OpenRig version, exporter, immutable identity bindings and measured pilot before production use.

Licensed under [Apache-2.0](../LICENSE). Publication does not certify production readiness.
