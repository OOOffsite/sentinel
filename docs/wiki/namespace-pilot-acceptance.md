# Shared-server pilot: acceptance and delivery plan

**Draft · reviewed 2026-11-30 · target 0.8.5a0.** This is a proposed acceptance and delivery plan. No 0.8 feature, capacity result, fleet launch or project adoption is established by publishing it. The shipped starting point is [0.7.0a0](../guides/release-0.7.0a0.md). [Return to the wiki](index.md).

## Product purpose

An operator should be able to connect a project, identify its harness and workflow, inspect a project-local instrumentation plan, and verify the evidence arriving in one shared Sentinel server. The intended benefit is broader, traceable telemetry across OpenRig, Claude Code and Codex CLI/Desktop, with a cohesive investigation interface.

Namespaces identify registered projects. They do not fabricate OpenRig agent nodes. The monitored qualification target is **eight projects, 32 declared agents per project, 64 active agents total and eight viewers**. Declared roster size is distinct from concurrent activity and from the agent team developing Sentinel. These numbers are acceptance targets, not measured capacity.

The pilot definition comes from the agreed Sentinel scope below. An earlier Appendix A reference was withdrawn because it belongs to a separate project; there is no missing external appendix dependency for Sentinel.

## Operator journey and failure paths

![Draft journey: detect a project, review its instrumentation plan, apply approved project-local changes, verify actual telemetry, then observe or remove the owned changes. Unsupported sources remain explicit and failed application returns to a recoverable state.](../../site/assets/wiki/project-onboarding.svg)

*Draft workflow, not a screenshot or an implemented feature. Each step produces separate evidence; installing a hook does not prove that telemetry arrived.*

| Step | Required behavior | Failure or reversal |
| --- | --- | --- |
| Detect | Identify project, supported harness version and existing instrumentation | Unknown capabilities remain unavailable; do not infer a Desktop publisher from CLI support |
| Plan | Show exact owned writes, source coverage, identity binding and removal behavior | Conflicting hooks/configuration require reconciliation before apply |
| Apply | Explicitly apply a reviewed, project-local, idempotent plan | Preserve unrelated configuration and record partial completion |
| Verify | Trace a real supported signal from source to intake and rendered view | A process or listener alone cannot establish coverage, freshness or task progress |
| Observe | Switch namespaces, inspect coverage, freshness, provenance and uncertainty | Cancel old requests/streams; reject late responses and unknown namespaces |
| Remove | Remove only the instrumentation owned by the plan | Retain reviewed backups and restoration receipts; preserve independent edits |

Deterministic collectors should not require a model session per project. Optional interpretive monitoring roles have separate inference budgets; their explanations are not automatically observed facts or accepted task outcomes.

## Namespace interface and architecture

![Selector concept: SENTINEL // followed by a monospace namespace and downward caret; bottom border at rest and visible keyboard focus.](../../site/assets/wiki/namespace-selector.svg)

*Design concept, not a live control; accessibility behavior still needs implementation checks.*


Place the namespace selector immediately after **SENTINEL //**. Use a bottom border at rest, hover treatment, a downward caret, true monospace text and visible keyboard focus. Reuse the [existing application visual language](../brand/style-guide.md). Lucida Console or the existing monospace token meets the requested intent; Lucida Sans Unicode is proportional.

![Proposed system context: supported producers submit namespace-bound evidence to one service; the registry and access policy route to isolated history and selected-namespace views.](../../site/assets/wiki/namespace-context.svg)

*Logical isolation diagram; it does not prescribe one physical database per namespace.*

The [storage DRTW recommendation](../research/DRTW-tiered-storage.md) selects PostgreSQL for the shared-server design, a Redis-compatible cache and queryable Parquet/DuckDB archives, while retaining SQLite compatibility. These components remain unimplemented and unqualified for Sentinel. This supersedes the earlier assumption that the shared server should necessarily retain one physical SQLite journal per namespace. Stable project, host, rig, exporter and agent identities remain distinct. Every request, stream, cache and cursor is bound to a namespace; switching must cancel the previous subscription and prevent late responses from rendering under the new label. Unknown namespaces fail explicitly.

Local use is the default. Multi-host and multi-user modes share that domain model and require separately qualified authenticated producer/viewer permissions, registration, revocation and transport boundaries. The [current security model](../SECURITY.md) remains the shipped behavior until these modes are implemented and verified.

Transport selection is open. Existing HTTP intake and SSE, a maintained asynchronous server with SSE, and WebSockets will be compared against actual bidirectional needs, reconnect behavior, bounded resources and the fixed workload. Registration itself can be explicit HTTP. Reuse supported OpenRig lifecycle/identity APIs where version-compatible; telemetry failure must not block agent execution. See the [earlier transport decision](../research/DRTW-async-transport-decision.md) and [OpenRig integration plan](../design/openrig-compatibility-refactor-plan.md). Earlier single-project results do not certify this new workload.

## Acceptance matrix

All rows are **proposed operational interpretations**, with no completed implementation or verification claimed. Each must retain an owner, independent reviewer, implementation reference, verification method, actual result, evidence link and remaining limitation. An unavailable required integration is not a passing result. No polished demonstration or partial score establishes a usable pilot while required criteria remain open.

| ID | Acceptance criterion | Mission references | Verification |
| --- | --- | --- | --- |
| SA-01 | One server explicitly registers and serves multiple stable project namespaces without conflating project and OpenRig agent identity. | S08-001, S08-004, S08-005 | Register two fixture projects, rename a display label, restart, and verify stable identities and distinct histories. |
| SA-02 | Selector immediately after SENTINEL // has bottom border at rest, hover treatment, downward caret, a true monospace label, keyboard focus and responsive behavior. | S08-002, S08-006 | Browser checks at desktop/mobile widths, keyboard selection and focus return; compare rendered app to requested treatment. |
| SA-03 | Namespace-scoped requests, subscriptions, cursors, caches and late responses cannot expose another namespace. | S08-001, S08-004, S08-006 | Adversarial identifiers, stale cursors and rapid A/B switching with delayed responses; assert zero cross-namespace records. |
| SA-04 | Detect → plan → apply → verify → remove supports project-local instrumentation with exact writes, preserved existing hooks and idempotent rollback. | S08-007, S08-009, S08-010 | Fixture projects with existing hooks and configurations; repeat apply/remove, induce partial failure and verify restoration. |
| SA-05 | All four selected integrations have an actual supported end-to-end evidence path; unavailable individual signals are explicit. Entire missing integrations cannot be counted as passes. | S08-008, S08-009, S08-010, S08-011 | Version-bound source receipt through ingestion to rendered UI for each integration; unsupported desktop capabilities stay visibly unavailable. |
| SA-06 | Coverage, source timestamp, receipt age, identity, observed vs simulated state and unavailable/stale states remain visible and consistent. | S08-012 | Feed actual supported fixture signals, source outage and conflicting age/connection signals; check evidence labels and provenance. |
| SA-07 | Local default and authenticated multi-host/multi-user modes share the namespace model; producer/viewer access, registration and revocation are qualified separately. | S08-013 | Separate local/remote/multi-user matrix with cross-namespace denial, principal revocation and TLS/trusted-proxy boundary checks. |
| SA-08 | Choose transport and daemon integration using measured requirements and supported OpenRig interfaces; reconnect and bounded backpressure cannot disrupt agent execution. | S08-003, S08-008, S08-013 | ADR compares HTTP/SSE and WebSocket options; test slow clients, disconnect/reconnect, failed exporter and exact pinned upstream compatibility. |
| SA-09 | Qualification uses 8 projects, 256 declared agents, 64 active agents total and 8 simultaneous viewers with documented rates, retention and resource envelope. | S08-003, S08-014 | Repeatable concurrent workload records p50/p95 latency, loss/dedupe, stream limits, memory/CPU and storage; pass thresholds must be fixed before optimization. |
| SA-10 | Strict bounded contracts, pure domain transformations and explicit I/O boundaries preserve compatibility and avoid unnecessary dependencies or abstractions. | S08-001, S08-014 | Independent design/diff review and failure-path tests; performance improvements require identical workload comparison. |
| SA-11 | Every accepted milestone keeps README, wiki, guides, references, schemas, ADRs and site status accurate, with real app UI imagery. | S08-016 | Build/link/reference checks and manual capability claim audit at each checkpoint; distinguish drafted, tested, published and adopted states. |
| SA-12 | Versioned increments culminate in 0.8.5a0 with verified Python artifacts, compatibility, provenance and chosen release cadence. | S08-017 | Installed package and supported Python matrix, source/resource parity, reproducible evidence and GitHub/PyPI readback when publication is authorized. |
| SA-13 | Persistent history, source identity, replay/dedupe, upgrade and rollback survive restart and partial failure without fabricating activity. | S08-004, S08-015 | Throwaway migration/rollback fixtures, crash/replay checks and exact lifecycle target regression; actual pilot adoption remains separately scoped. |
| SA-14 | Specialist teams use bounded ready-work activation and independent review; monitoring-agent inference is budgeted separately from deterministic collection. | S08-001, S08-007, S08-015 | Validate roster/mission schemas, exact scope leases, distinct reviewer, provider/model/effort routing and separate execution/observation receipts. |
| SA-15 | After coherent accepted slices, bounded R&D/QA reviews feed a prioritized backlog; later GTM claims and assets have product evidence. | S08-012, S08-016, S08-017 | Record accessibility/security/cohesion/product-fit findings, explicit disposition and independent review before launch claims. |
| SA-16 | Seven days of hot metadata followed by a queryable colder archive; no automatic archive deletion. | S08-004, S08-014, S08-015 | Verify archive manifests/checksums and query parity before hot eviction; test crash recovery, tier-boundary pagination, namespace authorization and unavailable archive behavior. |

## Specialized teams and activation

The proposed roster contains 16 specialized role profiles across five teams, plus the coordinating session. It is a capability inventory over the development cycle, not a request to run 16 sessions concurrently. Reuse [Sentinel's existing registry contracts](../reference/contracts.md) and native OpenRig AgentSpec model/effort profiles instead of adding an execution framework to telemetry schemas.

| Team | Role classes |
| --- | --- |
| Server and data | Namespace identity; journal/query; transport/runtime |
| Harness telemetry | OpenRig; Claude hooks; Codex CLI; Codex Desktop |
| Experience | Onboarding; namespace shell; evidence views |
| Assurance | Isolation/security; recovery/integration; performance |
| Delivery and documentation | Contracts/DocsMax; packaging/release; migration/pilot |

Activate independent ready work within the selected host/provider budget. Exact per-file leases precede parallel edits; overlapping scopes serialize. Authors do not accept their own work. A growing review queue, provider failures, host pressure or telemetry regression reduces activation. Expand noncritical work only when critical-path and independent-review capacity permit it.

The selected baseline is Codex GPT-6 Astra and Claude Opus with high reasoning and cross-model review, subject to exact runtime/model/provider validation. API-routed Codex usage and Claude account allowance/extra usage are separate billing mechanisms. CLI sign-in does not establish that a separately configured API route is subscription-covered. Account rates, quota and any spending limits must be made explicit in the private launch plan; this public plan makes no free or unlimited-use claim.

Optional self-hosted model research has not established an admitted native tool/streaming route or dependable capacity. A possible single Hermes evaluation role is held for later qualification; GLM contributes no pilot capacity. No pilot-critical mission depends on restoring that optional route. Historical text inference is not coding quality, tool reliability, throughput or cost evidence.

## Mission ownership and dependencies

These local planning IDs are not Plane issue keys, GitHub issues or completed work. Write paths in the private proposal are preliminary bounds; exact grants are required before dispatch.

| Mission | Scope | Owner | Independent reviewer | Depends on |
| --- | --- | --- | --- | --- |
| S08-001 | Define namespace/source identity and access contracts | `core.namespace-identity` | `assurance.isolation-security` | None |
| S08-002 | Implement a reviewed selector prototype against explicit fixtures | `experience.namespace-shell` | `assurance.recovery-integration` | None |
| S08-003 | Establish fixed workload and baseline measurements | `assurance.performance` | `core.journal-query` | None |
| S08-004 | Implement isolated namespace registry/journals | `core.journal-query` | `assurance.recovery-integration` | S08-001 |
| S08-005 | Serve the first shared two-namespace slice | `core.transport-runtime` | `assurance.isolation-security` | S08-004 |
| S08-006 | Connect selector to shared server | `experience.namespace-shell` | `assurance.recovery-integration` | S08-002, S08-005 |
| S08-007 | Implement project instrumentation planning and receipts | `experience.onboarding` | `assurance.isolation-security` | S08-001 |
| S08-008 | Integrate supported OpenRig source lifecycle | `telemetry.openrig` | `assurance.recovery-integration` | S08-005, S08-007 |
| S08-009 | Implement Claude project-local instrumentation | `telemetry.claude-hooks` | `assurance.isolation-security` | S08-007 |
| S08-010 | Implement supported Codex CLI instrumentation | `telemetry.codex-cli` | `assurance.isolation-security` | S08-007 |
| S08-011 | Qualify Desktop reporting and publisher integration | `telemetry.codex-desktop` | `assurance.recovery-integration` | S08-007 |
| S08-012 | Unify source coverage and investigation UX | `experience.evidence-views` | `assurance.recovery-integration` | S08-006, S08-008, S08-009, S08-010, S08-011 |
| S08-013 | Qualify chosen transport and remote modes | `core.transport-runtime` | `assurance.isolation-security` | S08-005, S08-008 |
| S08-014 | Optimize measured bottlenecks and implement bounded retention | `core.journal-query` | `assurance.performance` | S08-003, S08-013 |
| S08-015 | Prepare and qualify approved adoption pilot | `delivery.migration-pilot` | `assurance.recovery-integration` | S08-012, S08-014 |
| S08-016 | Maintain DocsMax parity at every accepted checkpoint | `delivery.contracts-docs` | `assurance.recovery-integration` | S08-001 |
| S08-017 | Qualify 0.8.5a0 artifacts and chosen publication step | `delivery.packaging-release` | `assurance.recovery-integration` | S08-015, S08-016 |

The documentation mission is continuous across checkpoints, not deferred until the release wave. R&D and independent QA review coherent working increments for accessibility, security, cohesion, operator benefit and competitive fit. Findings receive bounded backlog entries and explicit disposition. GTM specialists join when product evidence supports claims; research does not silently redefine the pilot.

## Proposed version checkpoints

| Version | Deliverable | Exit evidence |
| --- | --- | --- |
| 0.8.0a0 | Stable identity/registration contract and two-namespace server/UI slice | Fixture namespace isolation, baseline parity, independent contract review and rollback design |
| 0.8.1a0 | Project/harness onboarding | Detect → plan → apply → verify → remove; existing-hook preservation and idempotency |
| 0.8.2a0 | Selected integrations and cohesive evidence presentation | Actual supported source paths, explicit limits, mobile/keyboard checks and late-response isolation |
| 0.8.3a0 | Chosen transport, supported OpenRig integration and remote-mode qualification | Principal/namespace permissions, reconnect/revocation, source versions and bounded resources |
| 0.8.4a0 | Measured performance, retention and focused refactoring | Fixed concurrent workload, declared budgets and replay/retention correctness |
| 0.8.5a0 | Complete pilot and release candidate | Independent acceptance, installed package matrix, adoption/rollback evidence and documentation parity |

Publish every validated alpha checkpoint in this sequence. Each release still needs its implementation, independent acceptance, installed-package qualification, provenance and GitHub/PyPI readback. Repair a failed checkpoint before proceeding; a version bump cannot substitute for acceptance.

## Recovery integration boundary

The coordinated runtime-continuity requirement reuses UNH's service registry/control contract and OpenRig's session continuity. UNH owns reviewed run/debug/task commands, service dependencies, restart eligibility and bounded restoration. Sentinel owns observation, freshness and recovery evidence; it does not become a second service manager.

The shared contract must distinguish registration intent, restart attempt/outcome, process existence, listener ownership, startup/liveness/readiness, structured progress and verified task outcomes. Exact versioned receipt fields and compatibility tests are pending joint review. This planning entry does not activate recovery or restart an existing project. Preserve one pinned exporter and its existing checkpoints.

## Open decision gates

- Telemetry remains metadata-only under the existing scope; expanded signal details and cadence need qualification. **Seven days of hot retention followed by an accessible colder archive is selected.** Archiving must preserve identity, replay and authorization; it is not deletion. No automatic archive expiration is selected.
- Fix latency and resource budgets before optimization; record the host and workload so measurements are reproducible.
- **Adoption order is selected: Sentinel → Lily AI → Formuoli → VSAD.** Each step requires isolated tests, a project-specific migration/rollback plan and preservation of its runtime controls. Remote host/principal placement still needs qualification.
- Resolve exact provider/model/effort, initial active-seat cap, required startup writes and billing implications before fleet launch.
- Database, cache and archive implementation will follow a DRTW comparison, including Redis; selecting a cache does not make it the durable event store.

## Documentation and delivery traceability

![Traceability: requirement, actual PM key and mission, implementation PR/commit, verification evidence and separate publication/adoption receipts. Missing identifiers remain pending.](../../site/assets/wiki/traceability-chain.svg)

The [documentation reuse record](../research/DRTW-planning-wiki.md) explains the established authoring and diagram patterns. The repository wiki is canonical public documentation and is published by the existing GitHub Pages build. There is no separate GitHub Wiki repository. Private execution drafts may contain workstation/account details; their substantive product decisions, acceptance criteria, teams, missions, roadmap and capability limitations are represented here without publishing private operational data.

| Requirement or decision | Canonical specification | PM key | Delivery evidence | Verification |
| --- | --- | --- | --- | --- |
| Shipped baseline | [0.7.0a0 release guide](../guides/release-0.7.0a0.md) | No PM key recorded | [Release v0.7.0a0](https://github.com/OOOffsite/sentinel/releases/tag/v0.7.0a0), commit `ea62f1e2e51403549050890115fd6adb4debde98` | [Installed artifact workflow](https://github.com/OOOffsite/sentinel/actions/runs/46400216388) |
| SA-01…SA-16 | This acceptance plan and linked contract/design references | Pending; no external PM project configured for this work | No 0.8 implementation PR/commit/release | Proposed; no 0.8 passes |
| Recovery observation | Joint UNH/Sentinel contract review | Pending | No recovery implementation claimed | Fields and failure tests pending |
| Wiki parity | [Wiki index](index.md), repository docs and existing Pages workflow | Not applicable | Documentation publication tracked separately from feature delivery | Site build/link checks plus published-page readback |

Update canonical specifications, README, guides, wiki, schema/API references, ADRs and release status at every accepted milestone. Preserve draft, implemented, tested, published and adopted as separate states. Public product imagery must use actual app components or clearly labeled design proposals. Unknown IDs and publication gaps stay explicit.

## Standards and reuse references

Reviewed for planning relevance on 2026-11-30. These references establish design vocabulary and protocol behavior; they are not Sentinel validation results or a completed selection of the 0.8 transport.

- [WHATWG Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): EventSource behavior and reconnect semantics.
- [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455): WebSocket protocol when bidirectional requirements justify it.
- [JSON Schema 2020-12](https://json-schema.org/draft/2020-12): strict, versioned document validation.
- [SQLite WAL](https://www.sqlite.org/wal.html): durability/concurrency tradeoffs; not evidence that a particular journal design meets the workload.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): focus, keyboard operation, contrast and accessible interaction criteria.
- [OpenRig pinned AgentSpec reference](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/docs/reference/agent-spec.md): existing role/model/resource composition.
- [Diátaxis](https://diataxis.fr/) and [MADR](https://adr.github.io/madr/): reuse established documentation and decision-record patterns.

The [storage comparison](../research/DRTW-tiered-storage.md) records seven candidates, provisional weighted rankings with an explicitly unassessed security component, and the cache/archive contract. Exact-version audits and measured compatibility remain required before installation; the transport comparison is still open.
