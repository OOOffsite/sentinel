# Status and readiness

Publication verified **2026-12-05 (America/New_York)**. **0.8.1a0 is published
as an alpha prerelease on GitHub and PyPI.** All five initial GitHub assets and
both actual PyPI package downloads match the checked files. A fresh official-index,
no-cache, core-only installation passed all six CLI help paths and `pip check`;
all **305 installed package files** match the checked wheel. Consumer rollout
and live operation remain separate.

## Unreleased issuer-binding hardening

The next source increment binds browser and remote MCP grants to the exact
provider alias, issuer and subject. Access policy `/2` persists the approved
issuer map independently of gateway configuration and rejects alias reassignment
at startup, reload and authorization. The closed `/1` schema is preserved;
existing policies require explicit offline migration using historical approval
evidence or deliberate fresh admission. See
[issuer-bound policy qualification](guides/identity-qualification.md).

Independent source and documentation review found no blocking issues. The
combined source passed 648 Python fixture tests on Python 3.14. Hosted matrix
checks, package publication and actual identity-provider qualification are
separate gates. This does not change the published 0.8.1a0 package or establish
consumer adoption of policy `/2`.

## Published 0.8.1a0 gap integration

The release integrates the scoped gaps identified by the OpenRig analysis:

| Source capability | Current boundary |
| --- | --- |
| Credential wrapper, offline checkpoint transitions and explicit-target diagnostics | Exact pinned exporter; private credentials; no upstream modification or automatic producer transition |
| Shared independent sources, hooks, intake and sustained v2/v3 streams | Explicit registry 1.1 configuration; original registry and one-shot APIs preserved |
| Task roots/handoff successors, finite history and optional metric details | New independent domains; rig-wide events/tenures and source-global aggregates stay outside project-only remote views |
| Fleet/context metadata, admitted catalogs and native links | Passive reads and declared topology; catalog presence is not resource use; missing context source age remains unknown |
| Recovery journal and bounded collection | Original receipt freshness and independent continuity; no health inference, restart or service control |
| Optional OIDC gateway and external OAuth MCP | Explicit provider/subject/grants, protected transport and bounded requests; live provider/TLS/client qualification pending |
| Optional local archive and explicit offline CLI | New destination, verified cold publication before ordinary-row eviction; no automatic migration or cold deletion |

See [operations](guides/openrig-gap-operations.md), the
[0.8.1a0 guide](guides/release-0.8.1a0.md) and the
[gap-to-commit/worktree/version ledger](planning/openrig-gap-delivery-ledger.md).
Tag `v0.8.1a0` identifies source `1a303810af2bf379afb586fe4fd0e48e778a742d`,
merged through [PR #6](https://github.com/OOOffsite/sentinel/pull/6) and the
[package-description follow-up #7](https://github.com/OOOffsite/sentinel/pull/7).
[Source CI](https://github.com/OOOffsite/sentinel/actions/runs/47609587795)
passed on Python 3.11–3.14. The
[final release and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/47609595571)
passed **609 Python and 194 runtime Node tests per Python version**, zero skips.
The source Node suite passed 244 tests, with three optional Pages browser checks
skipped. The guide retains separate synthetic browser and bounded capacity receipts.
[Publication readback](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/PUBLICATION.json)
records registry and fresh-install verification; the
[Pages receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/PAGES.json)
tracks documentation delivery separately.

The local macOS full installed run had one MCP startup timeout; three unchanged
focused reruns passed. Its cause remains unproved, and it is not reported as a
passing full local run. Complete installed qualification is supplied by the
passing hosted matrix.

The source delivery does not complete the wider pilot. Native qualified owner
acquisition and project-bound mission/proof acceptance remain unavailable;
actual identity-provider setup, two real consumer adoptions, every selected
integration journey and production retention/capacity need independent evidence.
The proposed 0.8.2–0.8.5 checkpoints remain qualification gates.

## Published 0.8.0a0 baseline

Publication verified **2026-12-03**. **0.8.0a0 is published as an alpha prerelease on
GitHub and PyPI.** Both registries serve the checked package bytes, and a fresh
official-PyPI installation passed. GitHub's latest non-prerelease remains
**0.6.0**. Consult the [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json)
for its exact documentation source and public readback.

The [0.8.0a0 guide](guides/release-0.8.0a0.md) covers explicit local namespaces
and the rich shared dashboard, guided setup/TUI and optional metadata hooks,
read-only MCP and portable resources, private identity receipts, offline binding
epochs and one-shot recovery evidence. Final source
`ec4994b57e029694dcae4b89d01e0ba115764332` passed
[source CI on Python 3.11–3.14](https://github.com/OOOffsite/sentinel/actions/runs/47204639620).
The [release build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/47204695837)
passed on Python 3.11–3.14. Each hosted wheel job passed **366 Python and 139
Node tests**, zero skips, matching the checked local installed-wheel result. The
independent browser run passed **19/19 checks**, with accurate activity-bar
proportions and no CSP violations or console errors.

All **235 packaged source/resource files** in the hosted wheel match the checked
local candidate and final source; the **142 non-documentation files** also match.
A five-phase check with the actual 0.6.0 package verifies a small unchanged-map
journal upgrade/downgrade and deliberate old-reader refusal after an explicit
binding epoch. Its exercised **110 runtime/schema resources** are byte-identical
to the checked candidate. These are isolated fixtures, not a consumer rollout.

The [GitHub prerelease](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.0a0)
was published at **2026-12-03 21:22:35 UTC**; all five initial asset hashes match
the checked artifacts. The
[release record](guides/releasing.md#080a0-release-preparation) links provenance,
verification and checksums. [PyPI](https://pypi.org/project/sentinel-openrig/0.8.0a0/)
uploaded the wheel at **21:23:08.289960 UTC** and source archive at
**21:23:09.414926 UTC** on the same day; metadata and actual downloaded bytes
match the checked hashes. At **21:24:43 UTC**, a fresh official-index, no-cache,
core-only install passed both core CLI help commands and `pip check`; all
**235 installed package files** match the final wheel. Optional extras are
covered separately by the hosted matrix. Documentation deployment is tracked separately; each consumer's installation,
ownership, migration and live observation
still require separate evidence.

## Receiver binding and witness boundary

The 0.8.1a0 release includes a [current binding-state read](design/receiver-binding-state.md)
that joins applied configuration and per-field observation provenance in one
transaction. It is not in the published 0.8.0a0 package. Source checks, release
qualification, publication, owner integration and live consumer verification
remain separate. This projection cannot supply the missing qualified
declaration/source-map/native-owner witness.

Released [witness-content validation](design/owner-witness-validation.md) now
checks independent byte/semantic joins and provides bounded single-use local
comparison contexts. It does not qualify imported candidates, acquire an owner,
or establish record-specific native lineage. The owner protocol remains an
unaccepted proposal.

## Published 0.7.0a0 baseline

**0.7.0a0 is published as an alpha prerelease on GitHub and PyPI.** Tag `v0.7.0a0` identifies `ea62f1e2e51403549050890115fd6adb4debde98`; all ten GitHub asset digests and both PyPI package hashes match the [publication record](guides/releasing.md#070a0-publication-record). GitHub's latest non-prerelease route remains **v0.6.0**.

The prerelease adds default-off GitHub and desktop sources, independent evidence revisions, and a coverage API. Final source and installed local checks pass 153 Python and 117 Node tests with no skips; all 61 runtime files match the final CI wheel. [Source CI](https://github.com/OOOffsite/sentinel/actions/runs/46400210717) and the [release build and Linux Python 3.11–3.14 wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/46400216388) passed. See the [qualified acceptance record](guides/release-0.7.0a0.md#acceptance-record-and-remaining-checks).

The final installed-wheel executable headless Chrome run passed 18/18 checks: source-only updates, Pause/Follow, actual aged staleness, regressing/future/invalid evidence and browser-local failed-read recovery. Actual 1440-pixel desktop and 390-pixel mobile renders had no timestamp/title overlap or horizontal overflow. Inputs were actual historical public GitHub metadata and synthetic desktop reports. These checks are independent of the earlier hook-affected native Playwright calls, whose results remain unverified. The separate [OpenRig companion patch](guides/openrig-companion.md) passed 104 tests, builds, typecheck and wide/narrow fixture rendering; no live Sentinel/OpenRig pair is qualified. Package installation does not modify OpenRig.

## Distribution and provenance

- [GitHub 0.8.1a0 prerelease](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.1a0)
- [PyPI 0.8.1a0 distribution](https://pypi.org/project/sentinel-openrig/0.8.1a0/)
- [0.8.1a0 upgrade and verification guide](guides/release-0.8.1a0.md)
- [GitHub 0.8.0a0 prerelease](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.0a0) — five asset hashes verified
- [PyPI 0.8.0a0 distribution](https://pypi.org/project/sentinel-openrig/0.8.0a0/) — metadata, actual package downloads and fresh index installation verified
- [0.8.0a0 upgrade guide](guides/release-0.8.0a0.md)
- [0.8.0a0 release record](guides/releasing.md#080a0-release-preparation)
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

These rows cover the 0.8.1a0 release. Historical release evidence above
qualifies only its original source and artifacts.

| Surface | Current baseline |
| --- | --- |
| Python | 3.11+; no third-party dependencies for the core receiver; optional `mcp`, `tui`, `project`, `remote` and `archive` extras |
| Observation/configuration | 1.1.0; preserved |
| Simulation | 1.0.0; separate and preserved |
| Combined snapshot | Additive v2 API, envelope 2.0.0 |
| Internal journal projections | Original version 1 plus admission version 1; transactional first-open backfill |
| Binding migration | Explicit offline operation 1.0.0; unchanged maps need no migration; committed epochs reject older receiver startups |
| Shared local registry | Preserved 1.0.0; additive 1.1.0 enables explicit sources/task/fleet/recovery/archive; 2–8 namespaces |
| Optional evidence domains | Separate task, fleet and recovery schemas/revisions; optional source-global metric-detail history |
| Remote boundary | Separate optional OIDC/HTTPS gateway and external OAuth MCP resource server; loopback backend remains locally trusted |
| Archive journal | Explicit offline new-store migration, internal projection 1001; legacy readers/planners refuse; ordinary observation rows only |
| Private identity receipt | Writer 1.1.0; historical 1.0.0 interpretation preserved; independent custody and corroboration required |
| OpenRig native API reviewed | 0.7.21, commit `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`; verify the owned installation |
| Exporter commit | `1beecce96befec880a93f60b11d83b44d7347620` |
| Exporter SHA-256 | `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7` |
| Integration prerequisites | OpenRig, Node.js 22/24 and the separately obtained exporter |

The Python package does not install or patch OpenRig. A normal package upgrade
preserves its configuration, journal and exporter checkpoint. Moving an existing
producer to a shared endpoint changes checkpoint identity and needs its own
review; binding-only migration does not perform that transition.

## Verification of the 0.6.0 baseline

The release passes 97 Python tests and 85 Node tests with zero skips, including 16 future-clock regression cases and 23 independent wire tests, with the exact pinned upstream exporter. Browser fixtures cover notification coalescing, fallback, replay, error visibility and strict intake diagnostics. The installed local wheel passed the same complete suites; the final [release build and all four Linux Python 3.11–3.14 wheel jobs](https://github.com/OOOffsite/sentinel/actions/runs/46392238372) also passed. Both registry artifact hashes were verified; a fresh index installation is a separate check. Earlier native browser sessions were subsequently identified as hook-affected; their dynamic multi-tab, update, restart and navigation claims remain unverified.

A bounded compatibility check using the actual 0.5.0 PyPI-installed module verified unchanged no-future snapshots and raw rows, reopening the migrated journal with the old package, appending observations, and reading those observations with the new projection. The installed candidate on an isolated real OpenRig repair rig also verified exporter outage, durable pending replay, duplicate retry and unchanged checkpoint identity/history. Automatic browser updates after Follow and console cleanliness from the hook-affected session remain unverified. All 47 final-wheel runtime files match that candidate byte-for-byte. This is bounded core acceptance, not adoption by unrelated consumers. Real hidden-tab behavior, Safari/Firefox and the optional overlay under COOP remain unqualified.

First-open backfill needs a consistent backup, storage headroom and a controlled service-owner rollout. The [clock design](design/future-clock-recovery.md) explains the intentional behavior change for any source timestamp ahead of its receipt. The completed [0.6.0 scale comparison](PERFORMANCE.md#060-clock-recovery-measurement) used 1,291,336 metric rows across 128 nodes: first open took 31.818 seconds and the reported database grew by 124,760,064 bytes. Ingest cost increased; the maximum measured 1,271-row ingest was 4,654.69 ms, close to the exporter's five-second request timeout on the loaded shared host. Peak WAL, concurrent exporter timeouts and sustained throughput were not measured. These results do not certify capacity. The [follow-up index comparison](reference/async-performance.md) recommends retaining the index; one maximum-size direct ingest reached 6.5 seconds on the loaded host.

## Supported evidence and limits

Shared native UI components power observation, simulation and the static product preview. Observed mode never fills missing activity from simulation. Native evidence is opt-in and limited to retained transport receipts and bounded rig health. Immutable communication edges, accepted tasks and project-bound mission outcomes remain unavailable where authoritative evidence is absent. The 0.7.0a0 prerelease adds selected GitHub job outcomes and reported desktop turns as separately bound domains; neither establishes mission acceptance or fleet node ownership. Real desktop publishers, a live Sentinel/OpenRig pair, real tab hiding, Safari/Firefox and source-coordinator load remain unqualified.

Published 0.8.0a0 supplies namespace-scoped routing/polling and local trust.
Candidate 0.8.1a0 adds shared independent evidence/hook/intake parity and bounded
sustained streams, plus the separate authenticated remote surfaces. Raw queue,
histogram and rig metadata require daemon-wide access remotely; root-scoped
tasks have their own restricted project projection. Local stdio/backend access
retains local OS custody. No skill, resource, catalog or setup check establishes
live telemetry, applied native control or task acceptance.

UNH overlay and project-owned entry selection are explicit. Source inspection, successful file creation, a listening port and a passing build are distinct from runtime adoption. Global harness configuration and live sessions are outside package publication. See the [overlay guide](guides/unh-overlay.md) and [entry guide](guides/project-web-entry.md).

The published [UNH recovery inspector](guides/recovery-evidence.md) remains
one-shot. Candidate [retained recovery](design/recovery-retention.md) adds
explicit receiver/UI/MCP reads, journal history and collection through the
existing coordinator. Its persisted identity/receipt checks do not make it a
recovery controller or a source of process health. No published UNH version or
live recovery is certified here; consumers retain exact source-contract and
service ownership.

The 128-seat ceiling is an implementation limit, not a validated capacity claim.
Candidate request/stream limits and archive bounds are implemented controls;
full sustained workload, hot/cold growth, live remote operation and consumer
recovery remain qualification work. Archive maintenance moves only ordinary
observation rows; independent evidence and configuration anchors remain hot.
Verify the installed OpenRig version, exporter, immutable identity bindings and
measured pilot before production use.

Licensed under [Apache-2.0](../LICENSE). Publication does not certify production readiness.
