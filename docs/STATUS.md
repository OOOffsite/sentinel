# Status and readiness

Last reviewed: **2026-11-30 (America/New_York)**. Current source candidate: **0.6.0 alpha**. Public release remains 0.5.0 until the [publication record](guides/releasing.md) records the new tag, checked artifacts and registry verification.

## Distribution and provenance

- [Latest GitHub release](https://github.com/OOOffsite/sentinel/releases/latest)
- [PyPI distribution](https://pypi.org/project/sentinel-openrig/)
- [Documentation site](https://oooffsite.github.io/sentinel/)
- [0.6.0 upgrade and acceptance](guides/release-0.6.0.md)
- [0.5.0 publication record](guides/releasing.md#050-publication-record)

The candidate adds bounded notifications, request diagnostics, browser recovery and additive future-clock recovery. Development commits remain in the release ancestry; no intermediate registry releases are reconstructed.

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

## Verification

The combined candidate passes 97 Python tests and 85 Node tests with zero skips, including 16 future-clock regression cases and 23 independent wire tests, with the exact pinned upstream exporter. Browser fixtures cover notification coalescing, fallback, replay, error visibility and strict intake diagnostics. Independent real-browser checks cover seven tabs sharing four streams, native-only updates, receiver outage/restart and narrow HTML navigation. The installed local wheel passes the same complete suites. Final Linux wheel-matrix and registry evidence are recorded separately after they complete.

A bounded compatibility check using the actual 0.5.0 PyPI-installed module verified unchanged no-future snapshots and raw rows, reopening the migrated journal with the old package, appending observations, and reading those observations with the new projection. The installed candidate on an isolated real OpenRig repair rig also verified exporter outage, durable pending replay, duplicate retry, unchanged checkpoint identity/history, and automatic browser updates after Follow. This is not adoption by unrelated consumers.

First-open backfill needs a consistent backup, storage headroom and a controlled service-owner rollout. The [clock design](design/future-clock-recovery.md) explains the intentional behavior change for any source timestamp ahead of its receipt. The [performance report](PERFORMANCE.md) keeps the original 0.5.0 benchmark attributed to its source commit; new synthetic measurements do not establish sustained production throughput.

## Supported evidence and limits

Shared native UI components power observation, simulation and the static product preview. Observed mode never fills missing activity from simulation. Native evidence is opt-in and limited to retained transport receipts and bounded rig health. Immutable communication edges, accepted task/build outcomes and project-bound mission outcomes remain unavailable where authoritative evidence is absent.

UNH overlay and project-owned entry selection are explicit. Source inspection, successful file creation, a listening port and a passing build are distinct from runtime adoption. Global harness configuration and live sessions are outside package publication. See the [overlay guide](guides/unh-overlay.md) and [entry guide](guides/project-web-entry.md).

The 128-seat ceiling is an implementation limit, not a validated capacity claim. Retention, backpressure, bounded journal growth, remote authentication and sustained contention require separate work. Verify the installed OpenRig version, exporter, immutable identity bindings and measured pilot before production use.

Licensed under [Apache-2.0](../LICENSE). Publication does not certify production readiness.
