# OpenRig UI incorporation plan

**Status: broader acceptance plan, based on a live UI review on 2026-12-03;
release status reconciled 2026-12-08.** The reviewed interface displayed OpenRig
**0.7.21**. Sentinel **0.8.0a0** was the released comparison baseline;
**0.8.1a0** now publishes scoped task, fleet, source, navigation and storage
components. The [gap-to-delivery ledger](../planning/openrig-gap-delivery-ledger.md)
records their commits and remaining gates. This page retains the broader product
target; those components do not establish every proposed view, control or operator journey.

## Product correction

Sentinel needs the operational breadth of OpenRig's interface: fleet structure,
work and custody, attention, proof and artifacts, reusable resources, source
configuration, search, and access to native operations. A seat activity monitor
is only one part of that experience.

Sentinel adds independently sourced telemetry, retained history, cross-harness
coverage and evidence quality to that operational context. Its interface must
let an operator follow a real question from project to work item to owner to
evidence, then reach the appropriate native action. OpenRig remains the owner
of its agents and queues. That ownership is an integration boundary, not a
reason to omit its workflows from the product plan.

![Proposed Sentinel information architecture connecting fleet, work, attention, library and sources to a shared evidence inspector and native OpenRig actions.](../../site/assets/wiki/openrig-incorporation.svg)

*Proposed information architecture. This is a design diagram, not a screenshot
or a claim of implemented functionality. Live review screenshots contain
private operational context and are excluded from the public site.*

## Review method and limits

The review covers eight bounded areas plus an initial operator walkthrough. Screens, tabs,
filters and read-only detail views are inspected in the running interface.
Request metadata and source inspection identify candidate integration seams.
These are separate evidence types: a visible button does not prove its action
works, and a successful UI request does not qualify an API as a stable exporter
contract.

No agent launch, message send, queue change, approval, pairing, installation or
configuration action is part of this crawl. Representative populated and empty
states are covered; every live record and destructive/error path is not. The
upstream interface identifies itself as experimental and in maintenance mode,
with the CLI as the primary supported interface. Reuse must account for that
support boundary.

## Coverage inventory

**Partial** means Sentinel has a related component,
not equivalent end-to-end behavior. **Missing** means the released receiver and
UI have no supported projection for the reviewed workflow.

| Area | Observed OpenRig scope | Sentinel 0.8.0a0 | Required incorporation |
| --- | --- | --- | --- |
| Fleet and seats | Host → rig → pod → seat; archived inventory; graph/table/terminal/current-configuration modes; seat overview/details | Partial: declared teams, bound sampled seats, constellation and inspector | Native hierarchy and typed relationships; table alternative; runtime/model/profile/spec, context/token age, startup/resource delivery, transcript pointers and native seat handoff |
| Projects and work | Workspace → mission → slice; Overview, Story, Progress, Artifacts, Proof, Queue, Workflow; scope-specific Review and Steering | Missing operational hierarchy; mission panel reports its current unsupported coverage | Scoped work catalog, custody story, acceptance heat map, proof contracts, plan/proof locks and review gates; authored progress, queue state and accepted proof remain distinct |
| Resource library | Rig/workspace/workflow specifications, context packs, AgentSpecs/images, applications, plugins and skills; representative details plus empty/unwired types | Partial: project preparation and installed Sentinel resources; no native library browser | Readable resource catalog with source-qualified versions, imports/profiles, effective configuration, hook declarations, workflow gates and managed-service dependencies |
| Attention | Required human action, approvals, ships, progress and audit categories; subscriptions versus local lenses; queue context and terminal affordances | Partial: needs-input samples and bounded incident metadata | Typed attention inbox with stable obligation/episode references, deduplication, cause, owner, independent acceptance and native resolution path |
| Settings and policies | Settings, Policies, Log and Status; effective/source/default config values; staged compaction policy; daemon and terminal-adapter health | Partial: CLI/TUI setup and declared source coverage | Configuration provenance, declared versus executed policy lifecycle, native event view and separate capability health; native setup/action handoffs |
| Search and audit | Search & Audit is a Mission Control audit browser: work item, verb, actor and time filters, pagination | Partial: retained event history and local roster filtering | Native action audit with actor/target/time and admitted reason codes; private freeform reasons stay native by default; add separately scoped cross-domain search |
| Host and operator | Kernel readiness, seat readiness, hosts, native restore/pair controls, Advisor and Operator entry points | Partial: receiver and source diagnostics | Host/source health and explicit native action paths; distinguish connection, process, telemetry and accepted work |
| Authoring and import | Add spec/Create rig opens a rig review without a selected spec; Generate workflow opens agent review; AgentSpec validation; YAML import with Validate → Preflight → Instantiate stages | Partial: schema-driven project generator and CLI/TUI preparation | Connected setup journey with explicit schema/type, prerequisites, input generation, validation, preview, native application and observed-effect receipts; verify destination labels |
| Cross-surface behavior | Shared navigation and context relationships | Partial: namespace switching, replay and source-specific components | Consistent entity URLs, scope-preserving navigation, keyboard/table access and honest unavailable states |

### Required detail coverage

The new views must preserve the information beneath the navigation labels:

| Domain | Fields and relationships needed |
| --- | --- |
| Seat and session | Native stable identity and current session; runtime/model/profile; AgentSpec reference; process presence, sampled activity and needs-input separately; context used/remaining/window and token counts with sample age; current work; startup/restore state; required resource delivery and transcript pointer |
| Rig and pod | Intended library template versus materialized instance configuration versus observed runtime; semantic edge kinds; archived state; declared and ready seat counts with explicit denominators |
| Mission and slice | Intent/steering source; current workflow binding; plan compliance; acceptance items and denominator; delivered contract; artifacts/proof; guard, QA and review gates; proven/merged/main-tip lineage; publication as a separate state |
| Queue and custody | Stable item ID; source/destination/current owner; state and cause; parent/successor/handoff/recovery relations; closure reason; event and observation times; unresolved owner or missing successor |
| Artifacts and proof | Source root/scope; file/type/size/version; frontmatter and safe rendered/raw views; artifact references; actual verification receipt and gate lineage, separate from authored text and file existence |
| Resource and capability | Source-qualified native ID/version; declared imports/profiles/resources; resolved and installed state; observed use; required/optional hooks; workflow role/step/gate; service health requirements versus actual sampled health |

### Correctness lessons from the live review

These are bounded UI observations, not a general claim that the upstream
product is defective. They become explicit Sentinel regression cases:

- A placeholder proof document displayed **PASS** while the overview counted no
  proof packets and the review gates were missing. Placeholder text, a file name
  or the word “pass” must never establish accepted work.
- A workflow labeled associated seats **ACTIVE SEATS** while another view showed
  the rig stopped. Associated, assigned, holding work, process-running and
  observed-working need separate labels and source evidence.
- One stale seat had detached/down/idle values across views, and a stale zero
  context sample looked healthy in summary. Conflicting sources and freshness
  must remain visible at every level, not only in a detail panel.
- A library bundle rendered content while its file drawer reported that no
  configured root could resolve a file. Catalog presence, preview availability,
  materialization and runtime adoption are separate checks.
- Resource headline counts differed from referenced resources or visible files.
  Every count needs a definition: declared, resolved, installed, observed or
  returned in a bounded page.
- An expanded explorer obscured graph controls. Dense fleet views need usable
  keyboard/table alternatives and controls that remain reachable.
- The Shipped feed category included a completed recovery diagnostic. Diagnostic
  closure is neither completion of the original obligation nor release evidence.
- Audit showed an empty state while its subscription was off. Disabled,
  filtered, empty-current, partial and unavailable are separate states.
- The feed's large display-mode radios change persisted subscriptions, while its
  category chips are local filters. Sentinel must make that distinction obvious.
- A source was reachable while its terminal-control adapter was unavailable.
  One green connection indicator cannot stand for all operational capabilities.
- The Advisor shortcut returned 404 while its inventory-derived canonical seat
  route resolved. The Operator shortcut targeted a missing settings anchor.
  Native handoffs must use verified source and entity identity, with explicit
  renamed/retired/missing-target handling and an inventory-based fallback.
- Historical startup-ready state coexisted with a detached session and stale
  context, while a terminal-control button remained enabled despite unavailable
  adapter health. Startup success and a visible button do not prove present
  operational capability.
- An audit record used a verb absent from its filter choices. Preserve unknown
  source values and do not make records unreachable through an incomplete enum.
- The audit browser's second date control clipped at a narrow viewport, and a
  configuration editor field lacked an accessible label. Responsive layouts
  and associated form labels are acceptance criteria for the new interface.

One topology preview used a POST request that the crawler blocked. Its pending
preview is a review limitation, not evidence of an upstream failure. No native
mutation or typeable terminal was tested.

## Proposed navigation and operator journeys

Preserve Sentinel's visual identity and the compact monospace namespace selector
after `SENTINEL //`. The namespace is the persistent scope, not a substitute for
the work hierarchy. Use these connected product areas:

- **Overview:** attention summary, active work, source health and changes since
  the operator's last visit. Counts must show scope and completeness.
- **Fleet:** hosts, rigs, teams/pods and seats; graph and table views; one seat
  inspector with runtime, source state, workload and related evidence.
- **Work:** workspace, mission and slice explorer with overview, custody story,
  progress, artifacts, proof, queue and workflow views.
- **Attention:** items that need a person, approvals, failed delivery, stalled
  custody and reported completion awaiting independent evidence.
- **Library:** native specifications and reusable resources, connected to the
  seats and workflows using them; origin/version/effective state are visible.
- **Sources:** harness hooks, native adapters, receiver intake, identity,
  configuration, runtime health and collection limits.

Search spans these areas within the selected namespace. A shared detail drawer
shows identity, source time, receipt time, source revision, coverage, related
entities and native links. Evidence history remains reachable from every
applicable entity rather than being isolated in an unrelated dashboard.

The primary acceptance journey is: **attention item → scoped work item → custody
and owner → current seat → evidence/proof → native resolution → observed result**.
A second journey is **project → expected sources/resources → missing coverage →
setup or repair path → fresh verified observation**. A third is **search →
historical entity → source/configuration epoch → related artifact and acceptance**.

## Integration architecture

Reuse the existing native exporter for the signals it actually supplies. Add
separately versioned, bounded read adapters for domains absent from that export.
Do not reinterpret old OTLP rows as complete queue records, invent mission
acceptance, or scrape private databases. The [source coverage reference](../reference/source-coverage.md)
already records the gaps between source, exporter, normalization and UI.

| Layer | Responsibility | Required boundary |
| --- | --- | --- |
| Source adapters | Exact-version/capability reads for projects, work, resources, attention and native status | Explicit source binding; bounded pages/bytes/time; known side effects and privacy policy; no arbitrary proxy |
| Typed domain records | Immutable identity, relationships, source state and separately observed outcomes | Namespace/project membership evidence, source boot/revision, sample and receipt times, completeness and failure state |
| Retained read models | Search, work history, attention grouping, relationships and source diagnostics | Independent domain cursors and epochs; old journal meaning preserved; cache is not the source of truth |
| Shared UI/MCP readers | The same scope and evidence semantics across interfaces | Cancellation and late-response isolation on navigation; no unsupported field silently shown as zero |
| Native action integration | Reach the correct OpenRig operation from the relevant Sentinel entity | Resolve exact target and source instance; preserve native permission checks; distinguish opened, submitted, acknowledged and completed |

The data model needs typed relationships for host/rig/pod/seat, project/workspace/
mission/slice, work-item parent/child and custody, declared spec/resource usage,
and artifact/proof references. Declared edges, observed routing and accepted
delivery are different edge types. Display names and matching timestamps cannot
establish identity or historical membership.

Daemon-wide audit and events without authoritative project attribution belong
in an explicitly unscoped host/source domain, visible only to a principal
authorized for that domain. They must not be copied into each namespace or
attributed from freeform titles or tags. A project view reports the resulting
coverage gap and offers the permitted native context path.

Collection is shared across viewers: one bounded collection owner per source,
domain and authorized scope, with coalesced invalidation, bounded reconciliation,
backoff and a cache keyed by identity/revision/scope. Fans of the same read model
must not trigger per-viewer all-rig polling or eager per-card hydration. Persist
the admitted evidence first; cache loss must not erase history or create fresh
source timestamps. Measure request counts and fan-out at the selected workload.

### Native controls and private content

The complete capability inventory includes terminal access, Advisor/Operator,
messages, approvals, restore, pairing, configuration and resource operations.
The first integration uses verified native navigation/handoffs for these
operations. A generic link to the OpenRig homepage is insufficient: the target
entity, source instance and route must resolve, or the interface must explain why
it cannot resolve them.

Directly executing native operations inside Sentinel needs an explicit command
adapter with an action allowlist, native authorization, target identity check,
preview/confirmation where required, request/result receipts and reconciliation.
This is a proposed extension to the current read-only application boundary, not
an implemented or implicitly enabled controller. Never add a second scheduler,
queue, permission policy or terminal owner to make a button appear functional.

Live terminal panes, message bodies, queue titles, freeform audit reasons,
policy prompts and artifact/proof contents can all carry private context. The
current metadata collection policy does not silently expand to retain them.
Each adapter needs an explicit field projection; admit documented reason codes
separately from freeform text. Native handoffs are the default for content outside
the projection and can expose authorized context without copying it into the
journal. Any later in-Sentinel content preview needs explicit source-level
enablement, bounded content handling, redaction and a separate retention decision. A terminal
integration must use the source's supported transport, never another reader of
an active terminal device.

## Concurrent implementation tracks

These are local planning keys, **not external PM issue IDs**. The
[delivery ledger](../planning/openrig-gap-delivery-ledger.md) maps the scoped
implementations to their actual PRs; the full track exits below remain separate.
Teams can work concurrently against fixed fixtures and contracts; one integration
owner serializes shared router, schema and navigation changes.

| Track | Owner class / reviewer | Responsibility and existing plan relationship | Exit evidence |
| --- | --- | --- | --- |
| OI-01 Source and identity contracts | Native integration / protocol QA | Capability matrix; source bindings; entity/relationship envelopes. Extends SU-01, SU-05 and SU-06. The [receiver binding read](../design/receiver-binding-state.md), published in **0.8.1a0** as `64d1d61`, supplies atomic applied mapping and per-field evidence; native owner qualification remains open | Exact-source fixtures; invalid/missing/cyclic/foreign-scope relationships rejected or explicitly incomplete; boot/revision changes cannot cross-bind |
| OI-02 Work, custody and proof | Workflow integration / domain QA | Workspace/mission/slice catalog; queue story; artifacts/proof. Extends SU-05 | A real scoped work item joins to its owner and evidence; queue done, reported result and accepted proof remain distinct; orphan/truncation cases visible |
| OI-03 Fleet, resources and configuration | Topology/resource integration / source reviewer | Native hierarchy; runtime/context/usage; resource catalog and effective configuration | Declared and observed graph/table views agree on identity and scope; resource origin and installed/configured/effective states are not conflated |
| OI-04 Unified interface and attention | UI/interaction / independent accessibility QA | Navigation, common inspector, work views, attention, native handoffs. Extends SU-04 | Complete operator journeys; keyboard and narrow-screen paths; repeated A/B namespace changes cannot show stale foreign records |
| OI-05 Retention, search and source parity | Storage/adapters / recovery QA | Typed read models; independent source revisions; shared hooks/intake/MCP parity; search. Extends SU-03, SU-06, SU-08 and SU-10 | Same entity and evidence meaning in UI/API/MCP; replay/search scope tests; archive query parity before hot eviction |
| OI-06 Native action integration | Native control integration / security QA | Exact-target handoffs first; command adapter separately qualified. Extends SU-07 | Native target resolves; denied/expired/unavailable actions remain denied; no duplicate submission or authority bypass; completion requires readback |
| OI-07 Integration and product qualification | End-to-end QA / independent acceptance | Full capability ledger, usability, failure injection and measured workload. Extends SU-09 and SU-11 | Every capability has an implemented read view, verified native path, or explicit unresolved blocker; critical journeys pass on actual source data |
| OI-08 Documentation and delivery | Docs/release / public-claim reviewer | Wiki, setup instructions, source limitations and validated alpha checkpoints. Extends SU-12 | Public docs match installed behavior; private operational evidence stays excluded; release/adoption evidence remains separate |

OI-01 contract decisions unblock adapter integration, but OI-02 through OI-06
can develop fixture-backed slices concurrently. UI, protocol and failure-path
review run alongside implementation. OI-07 integrates completed vertical slices;
OI-08 updates the wiki throughout. The existing remote identity, direct LAN /
optional tailnet, storage and capacity tracks continue with their own gates;
this breadth expansion does not declare those gates complete.

### First useful vertical slice

Deliver one typed project/work/attention path before filling every screen:

1. Bind two explicit namespaces to authoritative native project/work identities.
2. Collect bounded queue/custody and project hierarchy metadata with independent
   revisions; preserve existing exporter checkpoint and journal semantics.
3. Render work lists, one custody story and attention items with stable IDs,
   source/receipt times, current owner and coverage.
4. Navigate to the exact native seat/work context, then show separately observed
   state changes after a native operator action.
5. Exercise foreign-scope rejection, stale/error/partial states, source reboot,
   delayed responses, replay and journal migration/rollback.

Adapter, UI, fixtures and native-link resolution work proceed in parallel.
Integration waits only on their actual dependencies. This is functional data
integration; a populated mockup or a set of navigation tabs cannot close it.

## Acceptance and rollout

Use the existing [0.8 pilot gates](namespace-pilot-acceptance.md), expanded with
the capability ledger on this page. The proposed 0.8.1–0.8.5 checkpoints remain
evidence gates, not dates or a promise that a particular scope fits one release.
Publish each validated alpha as selected in the [delivery plan](../design/integration-upgrade-plan.md).

- Every reviewed surface has a disposition and an end-to-end acceptance case.
  A native action link counts only as a verified handoff, never as execution parity.
- The selected workload remains eight projects, 32 declared agents per project,
  64 active agents overall and eight viewers. Capacity is still unqualified until
  measured against the expanded domain workload.
- An unavailable adapter, unresolved owner, blocked permission, empty proof set,
  partial search, stale source or disconnected terminal has an explicit useful
  next step. It must not become a healthy empty state.
- Fixture/source/browser/installed-package/live-adoption evidence is recorded
  separately. The public site contains only sanitized product documentation.
- Keep old journal data and configurations recoverable. Do not rewrite the
  observation 1.1.0 or simulation 1.0.0 contracts to pretend the new domains were
  previously collected.

## Reuse and references

The reuse decision is to adapt the existing Sentinel components, route contexts,
typed evidence boundaries and documentation builder, together with native
OpenRig interfaces. No new UI framework, graph engine, state library or exporter
replacement is selected by this review. New dependencies require a separate
measured fit and compatibility decision; the crawl is not a package-security
audit or a claim of upstream API stability.

- [Current source coverage](../reference/source-coverage.md): what the pinned
  exporter reads, omits and retains.
- [Integration decision](../INTEGRATION.md): released authority and privacy boundaries.
- [Existing integration upgrade plan](../design/integration-upgrade-plan.md):
  migration, shared-source parity, authentication, storage and rollout work.
- [OpenRig operating-model review](../research/openrig-lanes/operating-model-review.md)
  and [public documentation inventory](../research/openrig-what-is-navigation-2026-12-02.md):
  conceptual references, separate from the live UI observations.
- [OpenRig AgentSpec](https://openrig.dev/specs/agentspec),
  [RigSpec](https://openrig.dev/specs/rigspec) and
  [edge types](https://openrig.dev/specs/edge-types): declaration vocabulary.
- [OpenRig telemetry](https://openrig.dev/docs/telemetry): native source boundary.
- [Public documentation reuse](../research/DRTW-public-documentation.md): existing
  Markdown/static-site pipeline and publication checks.
