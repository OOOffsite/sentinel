# Changelog

Release notes describe shipped behavior and its limits. See GitHub release assets and PyPI metadata for publication records.

## 0.8.0a0 — unreleased shared-namespace candidate

- Add an offline, bindings-only journal migration interface with read-only
  preview, recoverable commit, reconciliation and compensating-epoch rollback.
  Preserve generated declaration configs, raw observations and historical
  cursor interpretation; create a separate operational config and consistent
  backup. Guard stale receiver and independent-evidence generations. Migrated
  journals reject older receiver startups; unmigrated compatibility remains unchanged.
  Installation, consumer migration and live telemetry require separate checks.
- Add private identity receipt 1.1 with explicit reviewed native inventory
  provenance and complete-response support through 64 nodes. Preserve historical
  1.0 interpretation; refuse oversized or unproven responses without slicing.
  Consumer version adoption, invocation custody and journal binding migration
  remain separate requirements.
- Add resources-only suite planning, apply, verification and removal for custom
  integrations. Select agents/Claude skill destinations independently of hooks;
  preserve receiver and service files. Reuse the existing transaction and ledger,
  refuse legacy or mixed ownership, and retain explicit profile metadata for
  reinstall. Optional MCP remains an inert review fragment.
- Extend project setup with an explicit full-suite installation using the existing
  collision-safe plan, ownership ledger and removal workflow. Include all five
  skills, command/pattern resources, a source/hash inventory and optional inert
  MCP review fragment. Repeated calls preserve selections; client registration
  and live adoption remain separate.
- Add an opt-in private identity receipt in the existing native exporter wrapper.
  It maps a separately sampled exact-rig inventory through the pinned identity
  helper, preserves checkpoint ownership and requires independent custody and
  receiver-history corroboration. It does not apply roster bindings or claim
  delivery of the original upstream seat sample.
- Add an explicit local registry for two to eight namespaces, with immutable
  configuration bindings and separate durable journals per namespace.
- Add strict namespace-scoped routes, fixture SSE snapshots and a keyboard
  accessible namespace selector. Remote access, authentication, real-project
  registration and service activation remain out of scope.
- Add explicit shared-mode MCP routing for status, roster, history, native-aware
  snapshots and coverage while preserving legacy defaults. Shared intake and
  independent source evidence remain unavailable.
- Package five specialist skills, four reusable command prompts and four
  evidence patterns behind a bounded catalog. MCP prompt/resource retrieval is
  static and grants no execution authority.
- Add eight offline behavioral cases and a strict structured-response scorer,
  plus isolated namespace examples in the existing API reference.

## 0.7.1a0 — unreleased recovery-observer candidate

- Add an explicit `inspect-recovery` command that reads only configured UNH state-v2 and recovery-receipt files once through bounded no-follow descriptors, then emits a separate `sentinel.recovery-evidence/1` projection to stdout.
- Bind every requested service to an exact project ID and reviewed declaration digest. Preserve source timestamps and qualify incomplete history, stale/future observations, manager restart, state advancement, ownership conflicts, rotation, and unsupported source forms without inferring health, progress, task completion, or verification.
- Keep the observer outside the receiver, evidence-v3 coordinator, journal, dashboard, exporter, and service lifecycle. It has no polling, registration, persistence, control, or migration behavior.

This is a local candidate only. No tag, package upload, GitHub release, Pages publication, or consumer installation has occurred.

## Unreleased — MCP and visual API documentation

- Add an optional read-only stdio MCP adapter with seven tools, static schema resources, explicit project/namespace binding, stable receiver-epoch checks and bounded HTTP reads. Existing receiver contracts remain unchanged; no collector, agent control or remote MCP listener is added.
- Add a locally bundled Swagger UI explorer with canonical schemas and labeled fresh, stale, unavailable, replay and rejected request fixtures. Public request testing stays in memory and preserves receiver guards.
- Refresh architecture documentation with eight editable UML/component diagrams, source references, installation guidance and [verification evidence](docs/reference/mcp-verification.md).

This is additive minor-version development intended for the parent 0.8 workstream.
Package version files remain unchanged until its complete milestone is qualified;
the already-published 0.7.0a0 artifacts do not contain these changes.

## 0.7.0a0 — 2026-11-30 (alpha prerelease)

Published on GitHub, then PyPI, for default-off evidence sources and OpenRig coverage integration. Both registries match the checked artifact hashes; 0.6.0 remains GitHub's latest non-prerelease. See the [publication record](docs/guides/releasing.md#070a0-publication-record) and [bounded acceptance guide](docs/guides/release-0.7.0a0.md).

- Add opt-in GitHub Actions metadata for one exact repository, commit, workflow, run and selected job set. Bound requests and attempt-specific enumeration; reject changed bindings and ambiguous or incomplete evidence. Selected-job success is distinct from workflow, release and mission success.
- Add an explicit local desktop metadata source with host, thread, epoch and policy bindings. Read bounded files through verified directory descriptors, retain allowlisted turn metadata, and keep capture time separate from receipt time. Reported turns do not establish process liveness, task acceptance or OpenRig seat identity.
- Persist source selections and samples under independent revisions and binding epochs. Preserve replay, reject future or regressing clocks, and require a new valid capture after quarantined future desktop evidence. No source POST endpoint or implicit credential lookup is introduced.
- Add guarded `/api/v3/evidence`, source-aware `/api/v3/events`, and an always-available bounded `/api/v3/coverage` summary. Optional collection runs outside HTTP requests; v2 and v3 streams share the existing four-connection limit.
- Reuse the build card and event feed for selected GitHub jobs and reported desktop turns. Validate closed contracts, qualify stale or inconsistent evidence, and label current sources separately during legacy observation replay. Fleet topology and node ownership remain unchanged.
- Add a separate patch against OpenRig 0.7.21 for an explicitly configured, host/rig-scoped coverage card. Its isolated validation passed 104 tests, production builds, typecheck and wide/narrow fixture renders. It does not install or modify OpenRig as a Python package side effect; a live Sentinel/OpenRig pair remains unqualified.

Source and final installed-package validation pass 153 Python and 117 Node tests with no skips; the release build and Python 3.11–3.14 wheel matrix passed. Independent runtime checks cover HTTP/SSE, restart, source clocks, selections, replay and default-off behavior. A separate executable headless browser run passed 18/18 checks for source updates, Pause/Follow, age/clock/error states and failed-read recovery, with nonoverlapping 1440/390-pixel layouts. Earlier hook-affected native browser calls remain unverified; real publishers, live consumer pairs, cross-browser behavior and load are outside this acceptance.

Observation/configuration **1.1.0**, native evidence **1.0.0**, snapshot v2 **2.0.0**, simulation **1.0.0**, exporter pin and checkpoint identity remain preserved. See the [performance comparison](docs/reference/async-performance.md) for measured startup and ingest costs.

## 0.6.0 — 2026-11-30

Minor alpha release for asynchronous reporting and recovery. Consumer adoption remains separately verified; see the upgrade guide and publication record.

- Pin the receiver's allowlisted UI files at startup so file replacement cannot mix asset generations within a running receiver. Missing startup assets remain unavailable until a coordinated restart.
- Add fixed code, stage, status and retry classification fields to intake error responses, preserving existing HTTP status/error text, accepted input, success bodies and the upstream exporter's retry/checkpoint behavior.
- Add bounded `/api/v2/events` server-sent notifications with receiver epochs, committed legacy/native counters, five-second pings, a four-stream limit and a 300-second connection rotation target. The browser coalesces snapshot reads, refreshes ages periodically, reconnects with backoff and falls back to polling; no event replay or complete-history guarantee is added.
- Add `/api/v2/intake` with bounded process-lifetime request counts and 17 fixed outcomes. The dashboard shows independent current request/rejection/empty counts, including during replay, with stale/unavailable states and safe saturation. Counts include every local client and duplicates; they do not prove client receipt, producer delivery or newly inserted rows.
- Permit user-activated top-level navigation to the two HTML documents from another page under the existing Host/Origin boundary, with `Cross-Origin-Opener-Policy: same-origin`. API, asset, stream and exporter-only POST guards remain in force.
- Recover legacy metric fields after future-dated input: permanently exclude rows ahead of their own receipt, keep a field unknown while its latest inserted row is excluded, and clear it on a later newly inserted valid row. Preserve accepted raw history and v1/v2 shapes through additive indexed projections; duplicate retries do not clear a block. Independent wire, migration and replay checks cover the new rule; scale measurements are recorded separately from production-capacity claims.
- Bound dashboard reads, show safe failure details and retain an explicitly unavailable last view after read/render failure. Retry transient replay errors at the selected cursor, handle Pause before the first snapshot, and re-probe an absent v2 route on Follow while preserving valid comparison marks.
- Correct the native API documentation to reflect its 0.5.0 availability and document coherent consumer upgrades and runtime verification separately from package publication.

Observation/configuration **1.1.0**, native evidence/configuration **1.0.0**, snapshot v2 **2.0.0**, simulation **1.0.0**, journal identity and the exact exporter pin remain unchanged. Proposed project-proof and declared-relationship projections are research, not features in this release preparation.

## 0.5.0 — 2026-11-30

Minor alpha release consolidating the previously unpublished dev1–dev6 candidates and the canonical journal-performance work. The full commit ancestry is retained; these development checkpoints are not backdated public releases.

- Ship shared dashboard components for live observation, simulation and the site preview, with compact desktop composition and responsive document flow.
- Add opt-in retained native transport and rig-scoped health projections through `/api/v2/snapshot`; unavailable identity, mission, outcome and coverage evidence remains explicit.
- Add optional shared UNH overlay, explicit loopback publication origin and a project-owned HTML entry with source/response hashes. Defaults remain standalone and package-owned.
- Index status, current series and replay winners so reads avoid ranking accumulated observation history. First open adds transactional projections; back up large journals and allow startup time and storage headroom.
- Preserve v1 observation/configuration **1.1.0**, simulation **1.0.0**, immutable row history and explicit exporter scope. No automatic consumer upgrade, agent launch or service restart.
- Expand release checks to every Python/Node suite and installed package resources, using the exact exporter pin.

See [upgrade notes and commit provenance](docs/guides/release-0.5.0.md). This remains alpha software; publication does not establish production capacity or complete telemetry.

## 0.4.1.dev6 — local candidate

- Materialize a project-owned HTML entry and select it explicitly with `serve --web-entry`, reusing the installed UI assets and default page.
- Expose source and rendered HTML hashes while keeping UNH opt-in, loopback guards, exact asset routes and data contracts intact.
- Bound entry reads, reject special files, and preserve existing files during materialization. No consumer adoption or public publication is implied.

## 0.4.1.dev5 — local candidate, 2026-11-30 UTC

- Clarify project-specific waiting and native evidence limitations in the live dashboard, preserving declared mission coverage when an index is unavailable.
- Distinguish rig health evidence from source-global coverage; do not infer health, mission acceptance or communication links from missing data.
- Preserve telemetry/configuration contracts, the compact layout and optional shared UNH integration. No runtime adoption or publication is implied.

## 0.4.1.dev4 — local candidate, 2026-11-30 UTC

- Add explicit `serve --unh-overlay` reuse of the shared loopback UHarnessv1 UI for the configured project. Preserve standalone behavior when disabled or absent and reserve the launcher footprint without replacing its UI.
- Add strict `--public-origin` support for reviewed loopback port mappings, preserving local Host/Origin and exporter-only guards.
- Preserve all existing data/configuration contracts and truthful native-evidence limits. No UNH service startup, runtime adoption or publication is implied.

## 0.4.1.dev3 — local candidate, 2026-11-24

- Add opt-in, bounded native metadata collection in the existing pinned exporter process and an additive v2 snapshot API with replay-safe native storage.
- Display retained recorded/delivered receipts and rig-scoped native health episodes with explicit source-global coverage and freshness. Preserve address-only limits: no seat graph or cross-pod joins.
- Keep unbound mission indexing, accepted mission convergence and build verdict unavailable. Preserve all v1/config/checkpoint contracts and the compact viewport UI.
- No publication or production readiness is implied. See the native evidence reference for activation, migration and rollback limits.

## 0.4.1.dev2 — local candidate, 2026-11-24

- Fit the complete desktop dashboard into a bounded viewport grid, with the constellation using remaining space and all module panels retained.
- Move observed-view controls and status into a compact full-width footer with accessible icon controls. Keep narrow layouts readable with normal document flow.
- Preserve telemetry semantics, native interactions, observation contract 1.1.0, simulation contract 1.0.0, the 128-seat roster and 38-mission backlog. No public release is implied.

## 0.4.1.dev1 — local candidate, 2026-11-24

- Bring the live observation viewer into the simulation's visual system: compact fleet summary, pod rail, interactive constellation, identity inspector, retained log feed, cursor replay and comparisons.
- Package shared native UI elements, styles and separate live/simulation adapters in both the wheel and source distribution. Serve only explicit asset routes through the existing loopback request guards.
- Keep declared seats, explicit bindings, received observations and unavailable evidence distinct. No synthetic activity, message traffic, build or mission outcomes enter the live view.
- Preserve observation contract 1.1.0, simulation contract 1.0.0, and existing record/config formats. Package/API release markers identify this candidate; the published 0.4.0 artifacts remain unchanged.
- This development candidate is for isolated consumer verification. No release publication is implied.

## 0.4.0 — 2026-11-24

Initial public alpha release of the local observability companion.

### Public documentation and distribution

- Added a public README, marketing site, and shared documentation/wiki structure.
- Declared Apache-2.0 licensing and the designated `OOOffsite/sentinel` repository.
- Added PyPI-oriented package metadata and a README with absolute documentation links.
- Excluded local agent instructions and runtime state from new distribution builds.
- Added artifact checks and an explicitly dispatched build/TestPyPI/PyPI workflow using Trusted Publishing.

The release preserves observation contract **1.1.0** and simulation contract **1.0.0**. Release assets are rebuilt from reviewed source; the original development wheel is not a release asset.

### Observation and preparation

- Project-independent rosters, explicit identity bindings, and local observation views.
- OTLP HTTP JSON logs/metrics subset, allowlisted normalized records, and SQLite history.
- Read-only status, roster, snapshot, and history API.
- Declarative project validation and plan-first preparation of isolated resources.
- Optional read-only monitor skill projection for supported agent harnesses.

### Validation and limits

The receiver/module fixtures cover schema validation, ingestion/replay, freshness, instance/configuration boundaries, loopback HTTP behavior, and skill projection. Real upstream exporter interoperability, installed OpenRig materialization, live model sessions, remote security, and sustained capacity require separate evidence before production. This alpha release does not make a production-readiness claim.
