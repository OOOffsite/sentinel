# OpenRig compatibility roadmap

**Baseline: Sentinel 0.8.0a0.** Updated 2026-12-03. This roadmap reconciles the earlier 0.5.0 design with shipped repairs and remaining work. The supported native-source baseline remains OpenRig 0.7.21 plus the pinned exporter. Documentation for newer OpenRig versions does not by itself qualify them.

The [live UI incorporation plan](../wiki/openrig-ui-integration.md) expands the
product target to the full operational surface: projects/work/custody, attention,
proof/artifacts, resources/configuration, audit and native operation paths.
The earlier seat-first dashboard is a subset of that target.

## Delivered work

| Capability | Delivered in | Evidence |
| --- | --- | --- |
| Coherent startup assets, bounded reads and browser failure recovery | 0.6.0 | [Release guide](../guides/release-0.6.0.md) |
| SSE invalidation and intake diagnostics | 0.6.0 | [HTTP API](../reference/api.md) |
| Future-clock admission and recovery | 0.6.0 | [Clock design](future-clock-recovery.md) |
| GitHub/desktop source storage, API and UI | 0.7.0a0 | [Source contract](evidence-sources-v3.md) |
| Explicit OpenRig coverage association | Separate 0.7.21 patch | [Companion guide](../guides/openrig-companion.md) |
| Explicit local namespaces, guided setup, optional MCP/TUI and portable resources | 0.8.0a0 | [Release guide](../guides/release-0.8.0a0.md); shared-source coverage remains narrower |
| Private exporter identity receipts and offline binding epochs | 0.8.0a0 | [Identity receipts](exporter-identity-receipts.md), [configuration epochs](configuration-epochs.md); consumer custody and live adoption remain separate |

These delivered features should not be reimplemented merely because an older plan described them as future work.

## Remaining implementation

| Work | Required contract and acceptance |
| --- | --- |
| Project-proof evidence | Exact project/root/scope binding, bounded collection, separate admission/history and requirement denominators; proof is not a build result |
| Declared relationships | Preserve declaration provenance and immutable node identifiers; never render declared edges as observed message traffic |
| Complete multi-domain replay | Explicit independent cursors, source epochs, retained history and discontinuity semantics; do not reinterpret the legacy cursor |
| Broader OpenRig compatibility | Version/capability fixtures for each supported producer; unsupported versions stay explicit |
| Full shared-source parity and archival history | Local namespaces and independent hooks are released; shared intake/hooks/evidence parity, authenticated access and cold archive remain open in the [0.8 acceptance plan](../wiki/namespace-pilot-acceptance.md) |
| Full OpenRig operational experience | The [live UI capability inventory](../wiki/openrig-ui-integration.md) defines typed work/resource/attention projections, safe native action paths and acceptance journeys; navigation alone is not integration |

The current native transport cannot establish both immutable historical message endpoints and event-time membership. Richer observed communication needs upstream evidence, not a cosmetic graph change. Source-global health coverage cannot certify a selected project.

## Design constraints

Preserve the shared visual system, stable wire contracts and read-only authority. Reuse existing source APIs and exporter checkpoints. Add typed, separately versioned projections only when their evidence is authoritative. Keep missing, unsupported, waiting, stale, partial and unknown distinct.

A successful provider request, committed journal sample, rendered update and independently accepted task are different outcomes. Review migrations and rollback before changing identity, schema, storage or collection scope. Human controls and remote authentication require separate product and security design.

## Research basis

- [Transport and browser boundary](../research/openrig-lanes/transport-and-auth.md)
- [Evidence and identity](../research/openrig-lanes/evidence-and-identity.md)
- [Startup and capability compatibility](../research/openrig-lanes/startup-capabilities-and-review.md)
- [Declared specifications](../research/openrig-lanes/specs-and-guides-review.md)
- [Operating model](../research/openrig-lanes/operating-model-review.md)

The [release status](../STATUS.md) is the authority for shipped behavior and qualification limits. This roadmap is not evidence that remaining integrations are deployed.
