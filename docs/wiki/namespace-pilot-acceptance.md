# Shared-server pilot: proposed acceptance

**Status: `0.8.1a0` is published; full pilot acceptance remains open.** The alpha
prerelease was published on **2026-12-05 (America/New_York)** to
[GitHub](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.1a0) and
[PyPI](https://pypi.org/project/sentinel-openrig/0.8.1a0/) from source
`1a303810af2bf379afb586fe4fd0e48e778a742d`. Both actual package downloads match
the checked artifacts. A fresh official-index core installation passed six CLI
help checks and `pip check`, with all 305 packaged files matching. The
[upgrade and release guide](../guides/release-0.8.1a0.md) records qualification
and remaining deployment limits. Package and documentation delivery do not
establish consumer adoption, remote deployment, capacity or the complete
acceptance matrix below.

The original local `0.8.0a0` checkpoint was published on **2026-12-03**. Its
[upgrade guide](../guides/release-0.8.0a0.md) and
[release record](../guides/releasing.md#080a0-release-preparation) retain that
checkpoint's qualification and separate Pages evidence.

## Product purpose

One Sentinel server should serve explicitly registered project namespaces. Project-local integration should discover supported sources, show a reviewable instrumentation plan and preserve existing harness hooks. The operator should see supported evidence, freshness and missing coverage without confusing reported activity with task acceptance.

![Proposed shared service with namespace-bound history and operator selection.](../../site/assets/wiki/namespace-context.svg)

*Proposed component boundaries; storage and remote-mode behavior require qualification.*

## Operator journey and failure paths

Discover → review → apply → verify → operate → remove. Registration must be idempotent. Partial application, missing permissions, unsupported sources and failed verification must remain visible. Removal must preserve unrelated hooks, configuration and retained history.

![Project onboarding steps with explicit verification and rollback.](../../site/assets/wiki/project-onboarding.svg)

A failed source must never be replaced by simulated activity. Namespace changes must cancel or ignore late results for the previous selection. Reconnection must reconcile committed state and disclose gaps.

## Namespace interface and architecture

The released local selector appears after `SENTINEL //`, with a monospace namespace label, a down caret, a bottom border at rest, hover feedback and visible keyboard focus. Selection must continue to work with keyboard and assistive technology and remain readable on narrow screens. The retained illustration shows the original design concept.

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

## Released checkpoint evidence

### Deployment and access decisions under review

The selected pilot direction is authenticated LAN access with optional direct
Tailscale connectivity; Tailscale Serve is excluded. Internet/hosted deployment
is a later stage. Setup must offer individual namespace grants and team-based
namespace grants, with subsequent changes available through an administrative
surface. Initial users are an owner across devices and named collaborators;
invitations remain a separate explicit action. Personal contact details are not
published.

The [identity reuse research](../research/DRTW-gate3-agent-auth.md) recommends
OIDC browser login and separate producer credentials. The selected direction is
a reusable self-hosted identity service with optional Google sign-in;
[Keycloak deployment preparation](../design/identity-service.md) records the
provider recommendation, organization boundary and operating requirements.
A stable identity hostname and **separate realm per organization** are selected.
Deployment-specific hostname details remain in the private operational record.
Application authorization must bind each tenant to its exact approved realm
issuer; realms share infrastructure and do not provide dedicated databases.
The initial realm uses [Google sign-in with protected local recovery](../guides/identity-google-login.md);
account admission, proof-of-control linking and outage recovery require
qualification, and invitations remain separately gated.
TLS is required for the authenticated LAN pilot, rather than
being deferred entirely to hosted deployment. The
[OpenRig source analysis](../research/openrig-gate3-analysis.md) identifies
exporter URL/header incompatibility and daemon-wide queue attribution as
additional pilot blockers. None of these decisions establishes live support.

### Published local slice

The **0.8.0a0** local slice provides an explicit two-to-eight namespace registry,
a separate SQLite journal per namespace, strict namespace paths and the rich
live dashboard. Exporter-compatible endpoints pass exact pinned sender checks
against synthetic journals. Tests cover stable identity after a display-name
rename/restart, overlapping upstream IDs in separate journals, malformed or
unknown namespaces, namespace-labelled event snapshots and response-identity
checks. The independent installed-wheel browser journey passed **19/19 checks**,
including selection, keyboard switching, replay, cleared comparison marks and
correct activity proportions, with no CSP violations or console errors.

The [published verification](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/VERIFICATION.md)
and [release record](../guides/releasing.md#080a0-release-preparation) also cover
the Python 3.11–3.14 installed-wheel matrix, exact packaged-source equivalence
and actual-0.6.0 journal compatibility fixtures. This is released, bounded
evidence toward SA-01 through SA-03 and SA-13; it does not pass every pilot gate.

Guided setup, optional Claude Code hooks, read-only MCP, portable resources,
private identity receipts, offline bindings-only epochs and one-shot recovery
inspection also ship in 0.8.0a0. The
[upgrade guide](../guides/release-0.8.0a0.md#choose-the-upgrade-path) distinguishes
normal package upgrades from reviewed binding migration. Roster changes and
exporter/checkpoint identity transitions remain outside that migration interface.

At the **0.8.0a0 checkpoint**, shared mode lacked intake diagnostics, independent
evidence-v3 detail/collection, hook reads and sustained subscriptions; it polled
snapshots and coverage. That checkpoint also lacked task scope, authenticated
remote access and the seven-day hot/cold archive. The 0.8.1a0 implementation
below addresses these source capabilities. Two real project adoptions,
deployment-specific authentication and archive qualification, and measured
capacity remain open. Tailscale Serve remains excluded; Redis is not implemented.

The dated [integration upgrade plan](../design/integration-upgrade-plan.md)
preserves development decisions and remaining work. Use the current release
guide and [vertical-slice design](../design/namespace-vertical-slice.md) for
released scope and route/storage limits. Consumer configuration, lifecycle and
source-to-screen observation require their owners' separate adoption evidence;
no release command activates them.

## Candidate implementation after the published checkpoint

This heading preserves the earlier development record's link anchor. The
[0.8.1a0 alpha](../guides/release-0.8.1a0.md) is now **published** and implements
shared source/stream parity, scoped tasks, fleet/resources, retained recovery,
optional protected gateway/MCP and local seven-day archive operations. Its
[hosted build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/47609595571)
passed 609 Python and 194 Node tests on each Python 3.11–3.14 job, with zero
skips. The preceding “published local slice” describes 0.8.0a0 only.

Package qualification does not qualify actual identity-provider deployment, two
consumer adoptions or the sustained full pilot. The
[gap delivery ledger](../planning/openrig-gap-delivery-ledger.md) maps each
addition and remaining gate to its source and target.

## Proposed version checkpoints

The local checkpoint and 0.8.1a0 integration alpha are released. Later rows
remain proposed qualification targets; several source capabilities originally
planned for those increments now ship in 0.8.1a0. Their presence does not satisfy
all end-to-end pilot gates or promise a release date.

| Target | Deliverable | Exit evidence |
| --- | --- | --- |
| 0.8.0a0 | Published local checkpoint: stable registry, isolated journals, shared dashboard and bounded setup/integration/migration interfaces | Checked installed artifacts, isolated namespace/browser and compatibility fixtures, GitHub/PyPI readback; full pilot and real consumer adoption remain open |
| 0.8.1a0 | Published integration alpha: shared source/stream parity, scoped tasks, fleet/resources, retained recovery, optional gateway/OAuth MCP and local archive operations | Hosted installed-wheel matrix and verified GitHub/PyPI bytes; fresh core installation and 305-file parity; project adoption, real identity-provider deployment and full pilot remain open |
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
