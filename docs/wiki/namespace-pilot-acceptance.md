# Shared-server pilot: proposed acceptance

**Status: local `0.8.0a0` source candidate; not published, deployed or adopted.**
The released `0.7.0a0` package does not include this shared-server slice. This
page describes product requirements and acceptance gates; fixture verification
of a source candidate is not a release, deployment, capacity or pilot claim.

## Product purpose

One Sentinel server should serve explicitly registered project namespaces. Project-local integration should discover supported sources, show a reviewable instrumentation plan and preserve existing harness hooks. The operator should see supported evidence, freshness and missing coverage without confusing reported activity with task acceptance.

![Proposed shared service with namespace-bound history and operator selection.](../../site/assets/wiki/namespace-context.svg)

*Proposed component boundaries; storage and remote-mode behavior require qualification.*

## Operator journey and failure paths

Discover → review → apply → verify → operate → remove. Registration must be idempotent. Partial application, missing permissions, unsupported sources and failed verification must remain visible. Removal must preserve unrelated hooks, configuration and retained history.

![Project onboarding steps with explicit verification and rollback.](../../site/assets/wiki/project-onboarding.svg)

A failed source must never be replaced by simulated activity. Namespace changes must cancel or ignore late results for the previous selection. Reconnection must reconcile committed state and disclose gaps.

## Namespace interface and architecture

The proposed selector appears after `SENTINEL //`, with a monospace namespace label, a down caret, a bottom border at rest, hover feedback and visible keyboard focus. Selection should work with keyboard and assistive technology and remain readable on narrow screens.

![Namespace selector concept at rest and keyboard focus.](../../site/assets/wiki/namespace-selector.svg)

The server must enforce namespace identity and authorization independently of the dropdown. Local operation is the first qualification target; multi-host and multi-user modes require explicit principal bindings, transport protection, revocation and isolation checks before support is advertised.

## Acceptance matrix

The initial proposed workload is **8 projects, 32 declared agents per project, 64 active agents total and 8 viewers**. These are test targets, not current supported capacity.

| ID | Required behavior | Acceptance evidence |
| --- | --- | --- |
| SA-01 | One server explicitly registers and serves multiple stable project namespaces without conflating project and OpenRig agent identity. | Register two fixture projects, rename a display label, restart, and verify stable identities and distinct histories. |
| SA-02 | Selector immediately after SENTINEL // has bottom border at rest, hover treatment, downward caret, a true monospace label, keyboard focus and responsive behavior. | Browser checks at desktop/mobile widths, keyboard selection and focus return; compare rendered app to requested treatment. |
| SA-03 | Namespace-scoped requests, subscriptions, cursors, caches and late responses cannot expose another namespace. | Adversarial identifiers, stale cursors and rapid A/B switching with delayed responses; assert zero cross-namespace records. |
| SA-04 | Detect → plan → apply → verify → remove supports project-local instrumentation with exact writes, preserved existing hooks and idempotent rollback. | Fixture projects with existing hooks and configurations; repeat apply/remove, induce partial failure and verify restoration. |
| SA-05 | All four selected integrations have an actual supported end-to-end evidence path; unavailable individual signals are explicit. Entire missing integrations cannot be counted as passes. | Version-bound source receipt through ingestion to rendered UI for each integration; unsupported desktop capabilities stay visibly unavailable. |
| SA-06 | Coverage, source timestamp, receipt age, identity, observed vs simulated state and unavailable/stale states remain visible and consistent. | Feed actual supported fixture signals, source outage and conflicting age/connection signals; check evidence labels and provenance. |
| SA-07 | Local default and authenticated multi-host/multi-user modes share the namespace model; producer/viewer access, registration and revocation are qualified separately. | Separate local/remote/multi-user matrix with cross-namespace denial, principal revocation and TLS/trusted-proxy boundary checks. |
| SA-08 | Choose transport and daemon integration using measured requirements and supported OpenRig interfaces; reconnect and bounded backpressure cannot disrupt agent execution. | ADR compares HTTP/SSE and WebSocket options; test slow clients, disconnect/reconnect, failed exporter and exact pinned upstream compatibility. |
| SA-09 | Qualification uses 8 projects, 256 declared agents, 64 active agents total and 8 simultaneous viewers with documented rates, retention and resource envelope. | Repeatable concurrent workload records p50/p95 latency, loss/dedupe, stream limits, memory/CPU and storage; pass thresholds must be fixed before optimization. |
| SA-10 | Strict bounded contracts, pure domain transformations and explicit I/O boundaries preserve compatibility and avoid unnecessary dependencies or abstractions. | Independent design/diff review and failure-path tests; performance improvements require identical workload comparison. |
| SA-11 | Every accepted milestone keeps README, wiki, guides, references, schemas, ADRs and site status accurate, with real app UI imagery. | Build/link/reference checks and manual capability claim audit at each checkpoint; distinguish drafted, tested, published and adopted states. |
| SA-12 | Versioned increments culminate in 0.8.5a0 with verified Python artifacts, compatibility, provenance and chosen release cadence. | Installed package and supported Python matrix, source/resource parity, reproducible evidence and GitHub/PyPI readback when publication is authorized. |
| SA-13 | Persistent history, source identity, replay/dedupe, upgrade and rollback survive restart and partial failure without fabricating activity. | Throwaway migration/rollback fixtures, crash/replay checks and exact lifecycle target regression; actual pilot adoption remains separately scoped. |
| SA-14 | Specialist teams use bounded ready-work activation and independent review; monitoring-agent inference is budgeted separately from deterministic collection. | Validate roster/mission schemas, exact scope leases, distinct reviewer, provider/model/effort routing and separate execution/observation receipts. |
| SA-15 | After coherent accepted slices, bounded R&D/QA reviews feed a prioritized backlog; later GTM claims and assets have product evidence. | Record accessibility/security/cohesion/product-fit findings, explicit disposition and independent review before launch claims. |
| SA-16 | Seven days of hot metadata followed by a queryable colder archive; no automatic archive deletion. | Verify archive manifests/checksums and query parity before hot eviction; test crash recovery, tier-boundary pagination, namespace authorization and unavailable archive behavior. |

Metadata-only collection is the current content boundary. Prompt, transcript and tool-body collection is not implied. Exact cadence, storage patches, principal model and performance budgets require qualification.

## Current candidate evidence

The [integration upgrade plan](../design/integration-upgrade-plan.md) reconciles
this acceptance matrix with the current source. Exporter-compatible endpoint
aliases now pass exact pinned sender checks against synthetic journals. The
shared page also reuses the rich live dashboard with isolated selection and
replay; its source-specific intake/detail parity is still incomplete. The
remaining immediate blockers are full source parity, explicit task
scope and recoverable configuration evolution. Authentication is required before
the selected direct-LAN pilot; Tailscale Serve is excluded.

The local `0.8.0a0` candidate implements a narrow fixture-only starting point:
an explicit two-to-eight namespace registry, separate SQLite journal per
namespace, strict namespace paths and a local selector driving the existing live
dashboard. Its tests cover stable
identity after a display-name rename/restart, overlapping upstream IDs in
separate journals, unknown/malformed namespace rejection, namespace-labelled
SSE snapshots and selector response-identity checks. This is preliminary
source-level evidence for SA-01 through SA-03, not their full acceptance.
An isolated browser check now covers selection, keyboard switching, journal
replay and clearing prior comparison marks. Sustained subscriptions, two real project registrations,
load qualification, authentication and service lifecycle remain open.

See the [vertical-slice design record](../design/namespace-vertical-slice.md)
for exact route/storage limits and the deliberate no-launch boundary.

## Proposed version checkpoints

| Target | Deliverable | Exit evidence |
| --- | --- | --- |
| 0.8.0a0 | Local source candidate: stable registry, isolated journals and two-namespace server/UI slice | Fixture namespace isolation; browser/subscription/real-project qualification still pending |
| 0.8.1a0 | Project/harness onboarding | Idempotent application, verification and removal |
| 0.8.2a0 | Selected integrations and cohesive evidence UI | Real supported paths, source limits and accessibility |
| 0.8.3a0 | Transport and remote-mode qualification | Permissions, reconnection, revocation and bounded resources |
| 0.8.4a0 | Retention/archive and capacity qualification | Corruption/recovery, query parity and measured workload |
| 0.8.5a0 | Complete pilot and release qualification | Installed artifacts, reviewed adoption and documentation parity |

Only validated alpha checkpoints should be published. The [release status](../STATUS.md) remains authoritative; this table is not a release calendar or completed checklist.

## Documentation and delivery traceability

Requirements should link to actual implementation commits, review evidence and release artifacts. Missing issue/PR identifiers remain pending. Keep internal staffing, provider-account details, consumer inventories and workstation instructions out of public release documentation.

![Requirement-to-delivery traceability with missing evidence explicitly pending.](../../site/assets/wiki/traceability-chain.svg)

## Standards and reuse references

- [Storage/cache/archive decision](../research/DRTW-tiered-storage.md): recommended technology roles and open qualification.
- [WHATWG server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): invalidation and reconnection semantics.
- [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455): WebSocket semantics where bidirectional requirements justify them.
- [JSON Schema 2020-12](https://json-schema.org/draft/2020-12): strict versioned contracts.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): focus, keyboard and accessible interaction requirements.
- [Documentation reuse](../research/DRTW-planning-wiki.md): public explanation, reference and decision records.
