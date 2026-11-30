# Status and readiness

Last reviewed: **2026-11-30 (America/New_York)**. **0.7.0a0 is published as an alpha prerelease on GitHub and PyPI.** Tag `v0.7.0a0` identifies `ea62f1e2e51403549050890115fd6adb4debde98`; all ten GitHub asset digests and both PyPI package hashes match the [publication record](guides/releasing.md#070a0-publication-record). GitHub's latest non-prerelease route remains **v0.6.0**.

The prerelease adds default-off GitHub and desktop sources, independent evidence revisions, and a coverage API. Final source and installed local checks pass 153 Python and 117 Node tests with no skips; all 61 runtime files match the final CI wheel. [Source CI](https://github.com/OOOffsite/sentinel/actions/runs/46400210717) and the [release build and Linux Python 3.11–3.14 wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/46400216388) passed. See the [qualified acceptance record](guides/release-0.7.0a0.md#acceptance-record-and-remaining-checks).

The final installed-wheel executable headless Chrome run passed 18/18 checks: source-only updates, Pause/Follow, actual aged staleness, regressing/future/invalid evidence and browser-local failed-read recovery. Actual 1440-pixel desktop and 390-pixel mobile renders had no timestamp/title overlap or horizontal overflow. Inputs were actual historical public GitHub metadata and synthetic desktop reports. These checks are independent of the earlier hook-affected native Playwright calls, whose results remain unverified. The separate [OpenRig companion patch](guides/openrig-companion.md) passed 104 tests, builds, typecheck and wide/narrow fixture rendering; no live Sentinel/OpenRig pair is qualified. Package installation does not modify OpenRig.

## Distribution and provenance

- [GitHub 0.7.0a0 prerelease](https://github.com/OOOffsite/sentinel/releases/tag/v0.7.0a0)
- [PyPI 0.7.0a0 distribution](https://pypi.org/project/sentinel-openrig/0.7.0a0/)
- [0.7.0a0 publication record](guides/releasing.md#070a0-publication-record)
- [GitHub 0.6.0 release](https://github.com/OOOffsite/sentinel/releases/tag/v0.6.0)
- [PyPI 0.6.0 distribution](https://pypi.org/project/sentinel-openrig/0.6.0/)
- [Documentation site](https://oooffsite.github.io/sentinel/)
- [0.6.0 upgrade and acceptance](guides/release-0.6.0.md)
- [0.6.0 publication record](guides/releasing.md#060-publication-record)
- [0.5.0 publication record](guides/releasing.md#050-publication-record)

The 0.6.0 release adds bounded notifications, request diagnostics, browser recovery and additive future-clock recovery. Development commits remain in the release ancestry; no intermediate registry releases are reconstructed.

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

The release passes 97 Python tests and 85 Node tests with zero skips, including 16 future-clock regression cases and 23 independent wire tests, with the exact pinned upstream exporter. Browser fixtures cover notification coalescing, fallback, replay, error visibility and strict intake diagnostics. The installed local wheel passed the same complete suites; the final [release build and all four Linux Python 3.11–3.14 wheel jobs](https://github.com/OOOffsite/sentinel/actions/runs/46392238372) also passed. Both registry artifact hashes were verified; a fresh index installation is a separate check. Earlier native browser sessions were subsequently identified as hook-affected; their dynamic multi-tab, update, restart and navigation claims remain unverified.

A bounded compatibility check using the actual 0.5.0 PyPI-installed module verified unchanged no-future snapshots and raw rows, reopening the migrated journal with the old package, appending observations, and reading those observations with the new projection. The installed candidate on an isolated real OpenRig repair rig also verified exporter outage, durable pending replay, duplicate retry and unchanged checkpoint identity/history. Automatic browser updates after Follow and console cleanliness from the hook-affected session remain unverified. All 47 final-wheel runtime files match that candidate byte-for-byte. This is bounded core acceptance, not adoption by unrelated consumers. Real hidden-tab behavior, Safari/Firefox and the optional overlay under COOP remain unqualified.

First-open backfill needs a consistent backup, storage headroom and a controlled service-owner rollout. The [clock design](design/future-clock-recovery.md) explains the intentional behavior change for any source timestamp ahead of its receipt. The completed [0.6.0 scale comparison](PERFORMANCE.md#060-clock-recovery-measurement) used 1,291,336 metric rows across 128 nodes: first open took 31.818 seconds and the reported database grew by 124,760,064 bytes. Ingest cost increased; the maximum measured 1,271-row ingest was 4,654.69 ms, close to the exporter's five-second request timeout on the loaded shared host. Peak WAL, concurrent exporter timeouts and sustained throughput were not measured. These results do not certify capacity. The [follow-up index comparison](reference/async-performance.md) recommends retaining the index; one maximum-size direct ingest reached 6.5 seconds on the loaded host.

## Supported evidence and limits

Shared native UI components power observation, simulation and the static product preview. Observed mode never fills missing activity from simulation. Native evidence is opt-in and limited to retained transport receipts and bounded rig health. Immutable communication edges, accepted tasks and project-bound mission outcomes remain unavailable where authoritative evidence is absent. The 0.7.0a0 prerelease adds selected GitHub job outcomes and reported desktop turns as separately bound domains; neither establishes mission acceptance or fleet node ownership. Real desktop publishers, a live Sentinel/OpenRig pair, real tab hiding, Safari/Firefox and source-coordinator load remain unqualified.

UNH overlay and project-owned entry selection are explicit. Source inspection, successful file creation, a listening port and a passing build are distinct from runtime adoption. Global harness configuration and live sessions are outside package publication. See the [overlay guide](guides/unh-overlay.md) and [entry guide](guides/project-web-entry.md).

The 128-seat ceiling is an implementation limit, not a validated capacity claim. Retention, backpressure, bounded journal growth, remote authentication and sustained contention require separate work. Verify the installed OpenRig version, exporter, immutable identity bindings and measured pilot before production use.

Licensed under [Apache-2.0](../LICENSE). Publication does not certify production readiness.
