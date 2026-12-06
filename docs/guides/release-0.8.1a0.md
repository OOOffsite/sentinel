# 0.8.1a0 candidate: OpenRig gap integration

Prepared **2026-12-05**. **This candidate is unpublished.** The latest verified
GitHub/PyPI package remains [0.8.0a0](release-0.8.0a0.md). The source version
identifies the work being qualified; it is not a registry pin or evidence that
a consumer has upgraded.

This candidate brings the scoped OpenRig gap implementations into one package:
shared source/stream parity, explicit task/fleet/recovery evidence, credential
and checkpoint helpers, separate protected observation listeners and an opt-in
local archive. The [delivery ledger](../planning/openrig-gap-delivery-ledger.md)
maps the original findings and broader requirements to commits and worktrees.

## What changes

| Area | Candidate behavior | Important boundary |
| --- | --- | --- |
| Exporter and diagnosis | Separate private source/destination credentials, exact-target checks and explicit offline checkpoint prepare/commit | Same byte-pinned upstream module; no upstream edit or automatic producer transition |
| Shared sources | Registry 1.1 opt-ins for independent sources, hooks, task/fleet/recovery and archive; intake/detail reads and bounded sustained v2/v3 streams | Registry 1.0 and legacy one-shot reads stay supported; no automatic discovery |
| Work | Explicit task roots and source-proven handoff successors, finite transition/event/tenure pages and independent replay | Handoff successor is not arbitrary child ancestry; compact source omits proof; rig/global data is not project-exclusive |
| Fleet/resources | Passive hierarchy, declared edges, runtime/context summary and admitted skill/plugin metadata; safe native navigation | No traffic inference, effective-use claim, native command or unknown context-age substitution |
| Recovery | Retained receipts, independent revisions, source continuity guards and bounded collection through the existing coordinator | No liveness/health inference or service restart controls |
| Remote observations | Optional OIDC HTTPS gateway and external OAuth MCP resource server; exact principal/grant filtering and revocation | Actual provider, certificate/bind and client qualification remain separate |
| Archive | Explicit offline copy to a new local store, verified Parquet/catalog before ordinary-row eviction and bounded hot/cold reads | Optional evidence remains hot; no automatic cold deletion or qualified production-scale backend |
| Binding evidence | Atomic current binding state and bounded witness comparisons | Native qualified owner acquisition remains unavailable |

The receiver, UI and local MCP expose configured task/fleet/recovery domains.
Remote MCP serves restricted project views and project-bound recovery; raw fleet,
rig events/tenures and global metrics are excluded. The browser gateway requires
a separate daemon-wide namespace grant for raw daemon-scoped projections.

## Choose the upgrade path

1. **Ordinary package evaluation:** use an isolated environment and a reviewed
   source checkout or checked local wheel. Preserve the current journal,
   configuration, exporter checkpoint and service declaration. Installing the
   package does not enable optional sources or listeners.
2. **Optional evidence:** supply exact reviewed configuration for each domain.
   Keep project/namespace/instance/rig identity consistent on the receiver and
   exporter. A changed domain binding requires a new explicitly bound journal;
   it is not silently applied to retained history.
3. **Exporter destination/scope changes:** use the separate
   [offline transition guide](exporter-transitions.md). Endpoint-only continuity
   and a deliberately new source epoch have different preconditions.
4. **Archive adoption:** use the explicit offline `sentinel-archive` migration
   into a new nonexistent directory. The original journal remains the rollback
   source. Select that store explicitly at receiver startup; opt into maintenance
   separately. See [operations](openrig-gap-operations.md#archive-selection).
5. **Remote access:** configure the reviewed issuer, exact account admission,
   namespace grants, TLS and owned listener declaration. Package installation
   neither creates an account nor activates a gateway or remote MCP server.

From a reviewed source checkout, select only required extras:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[mcp,remote,archive]'
sentinel-openrig --help
sentinel-gateway --help
sentinel-remote-mcp --help
sentinel-archive --help
```

These are source-evaluation instructions. No `pip install ...==0.8.1a0` registry
command is presented until publication is verified. `mcp`, `remote` and
`archive` are optional; the core stays standard-library only. Existing `tui`
and `project` extras remain available. Node.js 22/24, OpenRig and the exporter
are separate prerequisites.

## Compatibility and rollback

Observation/configuration **1.1.0**, native evidence **1.0.0**, snapshot v2
**2.0.0**, evidence-v3 and simulation **1.0.0** retain their meanings. Task,
fleet, recovery and archive schemas have separate versions and cursors. Their
revision numbers cannot be substituted for ordinary history sequence numbers.

The exact source basis remains OpenRig **0.7.21** at
`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, with exporter
`1beecce96befec880a93f60b11d83b44d7347620`, SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
A later installed version needs separate qualification.

The existing bindings-only migration remains distinct from exporter transitions
and archive conversion. Archive stores use internal projection **1001** and
refuse legacy readers and binding planners so cold history cannot disappear
silently. Ordinary rollback can retain a previous package and matching source
configuration. Once a new store or source epoch accepts writes, rollback needs
reconciliation of those writes; restoring an old backup over them is data loss.

## Candidate verification record

Populate this table only from the final candidate's actual evidence. Component
fixtures and earlier releases do not qualify a later combined artifact.

| Evidence | Current receipt |
| --- | --- |
| Final integration commit and implementation PR | `77ba401` integration; [PR #6](https://github.com/OOOffsite/sentinel/pull/6) carries final fixes |
| Full source Python and Node suites | 601 Python tests passed; 244 Node tests passed,3 optional source-only Pages browser checks skipped; final installed qualification pending |
| Exact pinned exporter and checkpoint preservation | Actual pinned exporter exercised in combined suites; credential/task/fleet tests preserve upstream checkpoint boundaries |
| Independent security/storage review and fixes | Independent security/storage review completed; routing overrides, logout/expiry races, request deadlines, crash-resume, no-overwrite publication and fleet migration custody addressed |
| Rendered desktop/mobile/keyboard and namespace isolation | Synthetic shared dashboard verified at desktop and390×844: scoped tasks/fleet/resources, stale-link refusal, historical recovery label and namespace clearing; served asset hashes matched generated inputs. No live adoption claimed |
| Capacity workload | Isolated 60-second metric/snapshot fixture passed at 8 projects, 256 declared / 64 active agents and 8 viewers; optional-domain and full pilot qualification remain open |
| Wheel/sdist source-resource parity and installed tests | Pending candidate artifacts |
| Supported Python 3.11–3.14 matrix | Pending candidate matrix |
| Tag, GitHub release/assets and PyPI readback | **Unpublished** |
| Wiki/site deployment and public readback | Pending publication receipt |
| Consumer application/migration/live observation | No new adoption or live qualification claimed |

The [capacity receipt](../research/qualification-0.8.1a0-capacity.json) and [synthetic browser receipt](../research/qualification-0.8.1a0-browser.json) retain the workload, input hashes and boundaries.

The bounded capacity run committed **7,680/7,680 unique observations** despite
duplicate retries, completed **936 reads / 96 writes**, and reported no request
errors. Read p95 was **44.05 ms**, ingest p95 **53.67 ms**, sampled peak RSS
**39,501,824 bytes**, and maximum sampled CPU **15.6%**. The throwaway child was
confirmed stopped. The run retained its input source hashes; source version
metadata changed after it started, so this is a measured fixture receipt rather
than proof of final artifact equivalence. Its payload was ordinary metrics and
snapshot reads: it did not exercise task/fleet/recovery/remote/archive workloads,
seven-day retention or sustained production contention.

## Remaining pilot gates

The [0.8.2–0.8.5 plan](../wiki/namespace-pilot-acceptance.md#proposed-version-checkpoints)
still requires complete selected integration journeys, real remote-provider/TLS
behavior, retention/workload qualification and two reviewed consumer adoptions.
The native owner protocol and project-bound passive mission/proof acceptance
need supported source authority. No placeholder proof, queue `done`, catalog
entry, receipt freshness or published wheel supplies that authority.

See [candidate operations](openrig-gap-operations.md),
[authenticated gateway](authenticated-gateway.md),
[remote MCP](remote-mcp.md), [archive](tiered-archive.md) and
[status](../STATUS.md) for the current boundaries.
