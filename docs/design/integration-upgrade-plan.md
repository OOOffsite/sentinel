# Integration upgrade plan: useful observation

Initial inventory reviewed 2026-12-02 against Sentinel source `2d24e15`;
the binding migration contract and operational UI scope were updated 2026-12-03.
Release status reconciled 2026-12-08: the current published alpha is **0.8.1a0**.
This implementation plan preserves the initial gaps and the wider 0.8-series
acceptance criteria. The [gap-to-delivery ledger](../planning/openrig-gap-delivery-ledger.md)
maps completed components to commits and releases, including later unreleased
source changes. Implementation, fixture qualification, release and live adoption
have separate exit checks. SU identifiers are local planning keys, not external issue IDs.

The [OpenRig UI incorporation plan](../wiki/openrig-ui-integration.md) expands
this plan with the actual operational workflows found in the running interface.
It adds work/custody, proof/artifacts, resource/configuration, attention and
native action paths. The two-project telemetry slice below remains a useful
integration prerequisite; it is not the complete product target.

## Product outcome and first delivery

An operator should be able to select a project and answer: which agents and
tasks belong here, what evidence has changed, what needs attention, how fresh
and complete that evidence is, and which results have independent acceptance.
The first useful delivery is two explicitly registered local projects, receiving
the pinned exporter's supported signals, using the existing rich dashboard with
correct namespace switching and visible source failures.

The initial shared candidate isolated journals and enforced explicit paths. Its first
UI increment now reuses the rich live dashboard with disposable namespace
sessions, polling and replay reset. The first transport increment adds routes
compatible with the pinned exporter's URL derivation; synthetic sender-to-journal
verification is complete, while real source collection remains open. The existing single-project live components,
adapters, replay and reconnect behavior are the reuse baseline.

## Initial gap inventory

The following table records the original source findings and required
corrections. It is historical planning evidence, not a current list of missing
features. Consult the [delivery ledger](../planning/openrig-gap-delivery-ledger.md#the-ten-original-gate-3-findings)
for the released response and the remaining qualification for each boundary.

| Gap | Source evidence | Required correction |
| --- | --- | --- |
| Shared page previously read registry/status only | `web/assets/namespaces.js`, `web/assets/live-adapter.js` | Rich live shell now reused with an immutable namespace request context. Browser selection, switching and replay pass with synthetic journals; source parity and real pilot remain pending. |
| Shared SSE sends one snapshot then closes | `tools/namespaces.py` | Bounded invalidation/reconciliation with reconnect, cancellation and late-result isolation. |
| Exporter requires an endpoint ending in `/v1/logs` | [Pinned exporter][exporter], `deriveSignalEndpoints`; `tools/namespaces.py` | Compatible namespace-prefixed routes added; exact pinned sender and synthetic journal checks pass. Real source collection remains pending. |
| One task filter, no descendant allowlist | [Pinned exporter][exporter], argument parser and transition requests | A separately versioned task-scope projection over supported parent/child APIs; fail closed on unprovable membership. |
| Task IDs are dropped during normalization | `tools/sentinel.py` normalization | Retain reviewed task identity in a new contract without reinterpreting old journal rows. |
| Roster/binding changes invalidate journal configuration | `tools/sentinel.py` Store initialization | [Offline binding epochs](configuration-epochs.md) provide explicit recoverable transitions in development source. Roster and identity changes remain outside this first interface. |
| Raw registered IDs may differ from exported seat IDs | Pinned exporter `sampleSeatInventory` applies checkpoint-bound pseudonymization | Optional [private mapping receipts](exporter-identity-receipts.md) prepare separate identity samples. Version 1.1 names the reviewed whole-array contract for complete responses through 64 nodes. Invocation custody, receiver corroboration and journal migration remain separate prerequisites. |
| Shared mode loses legacy source capabilities | `tools/namespaces.py` registry and routes, `web/assets/live-adapter.js` | Intake, hooks, independent evidence, native health and MCP parity under each namespace. |
| Hook and recovery evidence are disconnected from the primary view | `tools/hook_capture.py`, `tools/recovery_evidence.py` | Bounded, explicit source projection; preserve receipt time and unsupported states. |
| Custom integrations need resources without competing receiver defaults | `tools/onboarding.py` resources profile; pure `tools/suite_install.py` projection | [Resources-only planning, verification and removal](../guides/specialist-suite.md#existing-custom-integrations) separates skill targets from hooks. Source/fixture qualification and consumer adoption remain separate; legacy-init profile migration is unsupported. |
| Current access boundary is local account trust | [Security](../SECURITY.md), [integration](../INTEGRATION.md) | TLS, authenticated principals, filtered registry and namespace authorization before direct LAN access. |
| Seven-day archival and workload capacity are unqualified | [Storage research](../research/DRTW-tiered-storage.md), [pilot criteria](../wiki/namespace-pilot-acceptance.md) | Verified archive before eviction, query parity and measured resource budgets. |

The exporter reviewed for this analysis is commit
`1beecce96befec880a93f60b11d83b44d7347620`, module SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
Its source and destination HTTP headers have no credential configuration.
Repeating `--qitem` replaces the previous value; `--rig` does not make queue
transitions project-confidential. The native wrapper currently checks OpenRig
0.7.21 exactly. The [94-route documentation index](../research/openrig-what-is-navigation-2026-12-02.md)
helps discovery; it does not establish compatibility with later versions.

## Concurrent delivery tracks and ownership

The integration lead owns boundary decisions and merge order. The specialist
labels below are proposed role classes, not claims that agents are executing.
Use separate worktrees and a distinct reviewer for each implementation packet.

| Packet | Owner / reviewer role | File responsibility | Prerequisites | Concrete exit evidence |
| --- | --- | --- | --- | --- |
| SU-01 Reconcile source and runtime | Integration lead / release reviewer | Delivery ledger, service declarations and source pins | None | Accepted source inventory, exact service owner, receiver/source identities, safe restart or recovery plan and current endpoint evidence. |
| SU-02 Exporter-compatible namespace transport | Backend transport / protocol reviewer | `tools/namespaces.py` ingest routes and compatibility fixtures | SU-01 | Exact pinned exporter sends logs and metrics to two journals; wrong-scope requests fail; retries/replay have no duplicate committed records. |
| SU-03 Configuration and journal evolution | Storage / migration reviewer | `tools/sentinel.py` Store migration and new config epoch contract | SU-01 | Add/retire a binding without rewriting history; migration crash/retry and rollback preserve a recoverable journal; changed exporter identity requires an explicit checkpoint transition. |
| SU-04 Full shared dashboard | UI integration / interaction reviewer | `web/live.html`, live adapter, shared components and selector | SU-01; fixture work in parallel; integrated exit after SU-02/SU-03/SU-06 | Desktop/mobile and keyboard evidence; roster/history/replay/intake render for the selected namespace; delayed A/B responses, reconnect and hidden-tab return never leak prior scope. |
| SU-05 Explicit project task scope | Evidence adapters / scope reviewer | New task-scope contract/adapter; upstream proposal when necessary | SU-01 | Multiple roots; duplicate/cyclic/missing/orphan/truncated/stale/boot-change cases; zero unrelated task rows; exact authoritative parent-membership evidence. |
| SU-06 Shared source and MCP parity | Source integration / contract reviewer | Namespace source configuration, additive read routes, MCP mapping | SU-02/SU-03; shared router edits serialized | Intake/hooks/native/independent sources agree across UI and MCP; unconfigured sources remain unavailable; source epochs and freshness survive namespace changes. |
| SU-07 Application identity and LAN access | Identity/security / independent security reviewer | Prepared identity deployment plus separate application-auth module | SU-01; activation after SU-02/SU-05 | Exact issuer/audience, browser sessions/CSRF, producer/viewer separation, per-namespace authorization, TLS and revocation including open streams; filtered registry; bounded connections/concurrency, header/body/read timeouts, producer rate limits and slow-client/isolation failure tests before LAN activation. |
| SU-08 Harness and recovery evidence | Harness adapters / source reviewer | Onboarding, bounded hook/recovery projections and supported-version fixtures | SU-05/SU-06 | Admitted source receipt rendered for each supported OpenRig, Claude Code and Codex CLI/Desktop path; explicit capability limits; removal preserves existing hooks. |
| SU-09 Real pilot qualification | QA/integration / independent acceptance reviewer | Isolated fixtures and owner-approved consumer configuration | SU-02/SU-03/SU-04/SU-05/SU-06 | Two real projects from source to journal to rendered UI; exporter outage/stale state/recovery and restore; deployed commit/config/process identity recorded. |
| SU-10 Cache and cold archive | Storage/performance / recovery reviewer | Tiered storage and cache boundary | SU-03/SU-09 | Seven-day hot boundary; checksum manifest and cold query parity before eviction; cache outage cannot lose source-of-truth evidence; no automatic archive deletion. |
| SU-11 Capacity and accessibility | QA/performance / accessibility reviewer | Fixed load fixtures and browser checks | SU-07/SU-08/SU-10 | 8 projects, 256 declared/64 active agents and 8 viewers; p50/p95 latency, loss/dedupe, backlog, CPU/memory and storage amplification; WCAG keyboard/focus checks. |
| SU-12 Release and adoption | Packaging/docs / independent release reviewer | Artifacts, guides, wiki, public site, upgrade receipts | Accepted checkpoint evidence; full exit requires SU-09/SU-11 | Installed wheel/source/resource parity, Python matrix, exact source/exporter interoperability, public claim audit, published artifact readback and owner-approved adoption. |
| SU-13 Remote-ready deployment | Remote infrastructure / security reviewer | Separate remote worktree and deployment configuration | SU-07/SU-11 | Remote identity, TLS, revocation, backup/restore, failure handling and hosted-mode isolation qualified independently. |

SU-02, SU-03, SU-04 and SU-05 can begin concurrently with fixed interfaces.
SU-07 can advance against the accepted identity boundary in its existing track.
SU-02 and SU-06 both touch the shared router, so their implementation edits must
be serialized or integrated through one owner. UI work uses injected route
contexts until backend parity is accepted. Speculative R&D and GTM do not
preempt the source-to-screen path.

### Current binding prerequisites

SU-03 has a [bindings-only offline interface](configuration-epochs.md) released
in 0.8.0a0: preview, commit, reconcile and compensating-epoch rollback.
It retains immutable full configurations for cursor replay and creates a
separate operational config. `bind` still changes only a configuration file and
must not be used to evolve an existing journal. Package delivery, reviewed
consumer migration and live verification remain separate acceptance gates.
Roster changes and checkpoint identity transitions remain outside this first
interface. A separately reviewed new journal preserves old history but is not
a migration of it.

The identity receipt's supported invocation interface is a startup option on
the existing wrapper. It does not attach to an already-running exporter or
produce an authoritative invocation record after the fact. An existing enabled
producer needs its service owner's approved launch/code/checkpoint-scope record
and designated private output path. If either receipt generation or custody is
missing, that producer prerequisite remains unmet; consumer import validation
does not close it. `--once` performs export/checkpoint work, so it is not a
read-only alternative. These limits are detailed in the
[receipt contract](exporter-identity-receipts.md#consumer-custody-and-corroboration).

## Transport and task-scope decisions

Retain the existing HTTP ingestion and read APIs. Extend the current invalidation
and reconciliation design before adding WebSockets; a WebSocket requires a
measured bidirectional need, explicit authorization and bounded backpressure.
An additive compatible route may use
`/namespaces/<id>/v1/logs` and `/namespaces/<id>/v1/metrics`.
Endpoint, source, namespace, filter, signal and rig changes affect exporter
checkpoint identity. Never silently rewrite a live checkpoint.

Task evidence needs a new versioned envelope containing root allowlist, scope
revision, source epoch, observed task ID/state/owner, authoritative relationship
provenance, capture time and completeness. Bound pagination, depth, node count
and elapsed collection time. Missing parent membership is a coverage limitation.
A declared task, queue state, running process, advancing telemetry and
independently accepted result must retain separate fields and presentation.
An upstream API limitation must be returned to its owner; private database
scraping or daemon-wide relabeling cannot repair it.

## Authentication and deployment decisions already made

The target is direct authenticated LAN access. Optional Tailscale connectivity
uses the host's tailnet address and policy; Tailscale Serve is excluded. Ordinary
LAN clients still require protected transport and application authorization.
The existing identity preparation selects a reusable self-hosted identity
provider, separate organizational realms, selected initial Google sign-in and local
recovery. Preserve that staged work and qualify it before integrating it.

Human sessions, observation clients and producer credentials require distinct
permissions. Producer secrets belong in references to an approved secret store,
never URLs, command examples, public docs or logs. The pinned exporter needs a
reviewed credential transport extension before authenticated source/destination
support can be claimed. Credential creation, host/TLS selection and live login
remain with their existing owner. Remote-ready deployment stays a separate
track; a local proof does not qualify it.

## Acceptance, rollback and version checkpoints

Each checkpoint updates the existing [SA-01 through SA-16 matrix](../wiki/namespace-pilot-acceptance.md#acceptance-matrix).
Keep the accepted version progression:

- `0.8.0a0`: published alpha baseline; complete the useful local namespace path before calling a consumer adopted.
- `0.8.1a0`: durable registration/configuration evolution and project instrumentation.
- `0.8.2a0`: supported source/task evidence and the unified live interface.
- `0.8.3a0`: authenticated LAN, transport and direct tailnet qualification.
- `0.8.4a0`: cache/archive and capacity qualification.
- `0.8.5a0`: complete pilot, installed artifacts, operator evidence and release qualification.

Publish validated alpha checkpoints as previously selected; no incomplete
checkpoint becomes releasable merely because its number appears here. Work
within an unreleased checkpoint may resolve prerequisites in a different order.

Before optimizing, freeze measurable budgets and the exact source workload.
The acceptance workload is already selected; throughput and latency budgets
remain to be set from the baseline. Report unknown capacity honestly. Archive
publication/query verification must precede hot eviction. Slow viewers,
collector failures and cache loss must not block agent execution or durable
ingest.

Back up journal/checkpoint/config together before migration. Preserve original
source identity, schema and binary pin for rollback. Restart only through the
registered service owner's existing controls, then verify process, endpoint,
source cursor, retained record and rendered output independently. A listener
alone cannot satisfy the pilot exit.

## Monitor and delivery evidence

The upgrade plan belongs in the existing operational monitor as explicitly
declared work, with owner, dependencies, acceptance, evidence and recorded time.
It must not increase observed fleet/task activity or mark implementation complete.
Track at least these separate facts: source integrated; targeted tests accepted;
artifact released; runtime installed; project configured; source observed; UI
verified; independent acceptance.

Detailed workstation paths, project consumers, session identifiers, worktree
inventory and private runtime receipts belong in local evidence, excluded from
public publication. Keep a stable public plan link and the local integration
ledger aligned. OpenRig remains the queue/session authority, UNH remains the
service lifecycle owner and Sentinel remains the evidence observer.

Use Astra for architecture, task scope, migrations and security review. Once
interfaces are fixed, step down repetitive fixtures, documentation and package
checks to a verified smaller-model route. A provider error is an unavailable
route, not evidence that a worker ran.

[exporter]: https://github.com/smota/openrig-telemetry/tree/1beecce96befec880a93f60b11d83b44d7347620

