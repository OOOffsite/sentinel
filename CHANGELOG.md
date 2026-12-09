# Changelog

Release notes distinguish pending candidates from published behavior. See GitHub
release assets and PyPI metadata for publication records.

## Unreleased

- Bind browser and remote MCP grants to the exact provider alias, issuer and
  subject. Policy `/2` persists the trusted issuer map and refuses a changed
  binding at startup, reload and authorization before protected results.
- Preserve the closed `/1` schema and require explicit offline migration using
  prior approved issuer evidence, exact input hashes and new private policy and
  receipt files. See [qualification and rollback](docs/guides/identity-qualification.md).
  Published 0.8.1a0 still uses `/1`; this source change is not yet a package release.

## 0.8.1a0 — 2026-12-05 (alpha prerelease)

Published on GitHub at **2026-12-06 04:52:08 UTC**, then PyPI at
**04:52:11–12 UTC** (December 5 in America/New_York). Both package downloads and
all five initial GitHub release assets match the checked artifacts. A fresh
official-index, no-cache core installation passed all six CLI help commands and
`pip check`; all **305 packaged files** match the wheel. See the
[release guide](docs/guides/release-0.8.1a0.md) and
[gap delivery ledger](docs/planning/openrig-gap-delivery-ledger.md).

- Add scoped source/destination credential transport around the unchanged
  byte-pinned exporter, recoverable offline checkpoint transitions, and explicit
  source-target diagnostics. Credentials are private references and never enter
  endpoint URLs or telemetry.
- Add an optional HTTPS/OIDC observation gateway with admitted provider/subject
  identities, direct/team namespace grants, filtered discovery, separate producer
  tokens, CSRF/session protections and revocation. Add a separate official-SDK
  OAuth MCP resource server using an approved external introspection endpoint.
  Project-only projections exclude raw daemon-wide evidence; real provider/TLS
  and client qualification remain separate.
- Add registry 1.1 opt-in source configuration, shared intake/hooks/evidence
  parity and bounded sustained v2/v3 invalidation streams. Preserve registry 1.0
  and the legacy one-shot event contract. Readers and UI disposal retain exact
  namespace identity across switching and delayed responses.
- Add explicit task roots and source-proven handoff successors, bounded finite
  events/tenures, independent revisions and atomically ingested task projections.
  Add optional histogram/failure detail retention without changing old rows.
  Finite rig data and aggregate metrics do not become project-exclusive.
- Add passive fleet hierarchy, declared edges, context summary and admitted
  skill/plugin catalogs, with private fields excluded. Current verified graph
  identity enables fixed native navigation; replay/stale targets are disabled.
  Catalog presence does not establish installation/use or effective configuration.
- Integrate task/fleet/recovery reads, history, local MCP and scoped UI views.
  Retain recovery receipts under independent revisions and original receipt
  clocks through the existing coordinator; provide no recovery controls or
  inferred process liveness.
- Add the optional DuckDB/Parquet archive and explicit offline CLI. Migrate to a
  new store, verify full row/query parity and durable manifests before ordinary
  hot-row eviction, preserve dedupe, and fail explicitly when bounded cold reads
  are unavailable. An optional maintenance interval uses the existing coordinator;
  no cold deletion, automatic adoption or service activation is introduced.

- Add a current-only HTTP binding-state read for single-project and explicit
  shared-namespace receivers. Join the applied configuration generation/digest
  and bounded mapping with original per-field observation support in one read
  transaction. Preserve unknown, stale, ambiguous and clock-blocked evidence.
- Preserve existing observation, configuration, snapshot and MCP contracts.
  Declaration/source-map/owner lineage remains unavailable; a mapping change
  cannot create telemetry or authorize a native identity. See the
  [source contract](docs/design/receiver-binding-state.md).
- Add optional pure witness-content comparisons over exact supplied bytes and
  known configuration, receipt, migration and observation joins. Single-use
  pending contexts enforce selection, cancellation and time limits. Results
  stay unqualified with explicit unresolved owner/native checks; no acquisition
  provider or runtime endpoint is added. See the
  [validation boundary](docs/design/owner-witness-validation.md).

Existing observation/configuration **1.1.0**, native evidence **1.0.0**,
snapshot v2 **2.0.0**, simulation **1.0.0** and the exact exporter pin remain
preserved. Additive task/fleet/recovery/archive contracts have independent
versions and cursors. Release source/tag is
`1a303810af2bf379afb586fe4fd0e48e778a742d`.
[Final source CI](https://github.com/OOOffsite/sentinel/actions/runs/47609587795)
and the [release build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/47609595571)
passed:
**609 Python and 194 Node tests**, with zero skips, on each Python 3.11–3.14
installed-wheel job. [Pages delivery](docs/STATUS.md) is tracked separately.
The later 0.8.2–0.8.5 qualification gates, native owner/proof contracts, live
provider/client deployment, full production capacity and real consumer adoption
are not declared complete by this release.

## 0.8.0a0 — 2026-12-03 (alpha prerelease)

Published on GitHub at **21:22:35 UTC**, then PyPI at **21:23:08–09 UTC**;
all five GitHub asset hashes and both actual PyPI package downloads match the
checked artifacts. Fresh official-index installation passed at **21:24:43 UTC**.
GitHub's latest non-prerelease remains 0.6.0. This release consolidates the
following previously unreleased work without creating intermediate registry
releases. See the
[upgrade guide](docs/guides/release-0.8.0a0.md) and
[release preparation](docs/guides/releasing.md#080a0-release-preparation).

- Add an explicit local registry for two through eight namespaces, separate
  durable journals and strict scoped routes. Mount the existing rich dashboard
  behind an accessible namespace selector; switching resets replay, comparison
  and pending-response state. Shared snapshots and coverage use bounded polling;
  the event endpoint is not a sustained stream. Shared UI policy permits the
  components' style attributes so activity proportions and roster colors render
  correctly, while inline scripts and style blocks remain blocked.
- Add `/namespaces/<id>/v1/logs` and `/namespaces/<id>/v1/metrics` for the exact
  pinned exporter's URL derivation. Preserve older receiver aliases. Changing
  an existing endpoint remains a checkpoint-identity change requiring review.
- Add guided project-local setup, preview/apply, doctor and owned removal, with
  an optional Textual terminal interface over the same planning engine. Preserve
  foreign files and existing hooks; start no agent or service.
- Validate project, fleet and mission documents against their canonical schemas
  through the optional `project` extra. Expand the setup guide and add a
  browser-local JSON generator with copy/download output; declarations do not
  establish discovered topology or live adoption.
- Add optional independent Claude Code lifecycle/tool-category hooks and bounded
  CLI/HTTP inspection. Discard prompts, transcripts, tool bodies and raw session
  identity. Keep receipts separate from native fleet telemetry and task acceptance.
- Add the optional read-only stdio MCP adapter with seven tools, bounded reads,
  explicit project/namespace binding and receiver-epoch checks. Shared mode
  supports status, roster, history, native-aware snapshots and coverage; legacy
  routing remains the default. No controller or remote listener is added.
- Package five specialist skills, four command prompts and four evidence patterns
  with static MCP retrieval and a source/hash inventory. Support full-suite setup
  and separate resources-only planning, apply, verification and removal. Refuse
  legacy/mixed ownership and preserve custom receiver/service files. Optional
  MCP fragments remain inert until separately registered.
- Add private identity receipt 1.1 in the existing native exporter wrapper. Map a
  separately sampled exact-rig inventory through the pinned identity helper;
  require invocation custody and receiver-history corroboration. Explicit native
  inventory provenance permits complete responses through 64 nodes; preserve
  historical 1.0 semantics and refuse oversized/unproven responses without
  slicing. The receipt applies no binding and proves no original-sample delivery.
- Add offline, bindings-only journal migration with read-only preview,
  recoverable commit, reconciliation and compensating-epoch rollback. Preserve
  generated configs, raw history and original replay interpretation; create a
  separate operational config and consistent backup. Stale readers/writers and
  older receiver startups refuse migrated journals. Unchanged mappings require
  no migration.
- Add one-shot `inspect-recovery` for explicitly configured compatible UNH
  manager state and recovery receipts. Bind exact projects/services/declarations,
  retain source clocks and qualify incomplete or conflicting evidence. No
  polling, receiver/UI registration, persistence or recovery control is added;
  no published UNH pin or live recovery is certified.
- Bundle a Swagger UI reference with canonical schemas and labeled local
  fixtures, expand editable architecture diagrams, and add offline specialist
  behavior cases and a structured-response scorer.

Observation/configuration **1.1.0**, native evidence **1.0.0**, snapshot v2
**2.0.0**, evidence-v3, simulation **1.0.0** and the exporter pin remain preserved.
Shared intake diagnostics, shared independent source/hook collection, remote
authentication, automatic registration and cold archival storage remain outside
this release. Final source `ec4994b57e029694dcae4b89d01e0ba115764332` passed
Python 3.11–3.14 source CI; the hosted release build and all four installed-wheel
jobs passed. Each wheel job ran 366 Python and 139 Node tests with zero skips,
matching local installed-wheel qualification. Independent browser checks passed
19/19 with no CSP violations
or console errors. Five isolated actual-0.6.0 compatibility phases passed, with
exact equivalence for their 110 exercised runtime/schema resources. The
[release preparation record](docs/guides/releasing.md#080a0-release-preparation)
contains the checked artifact hashes and publication evidence. A fresh no-cache,
core-only PyPI install passed both core CLI help commands and `pip check`; all
235 installed package files match the final wheel. Extras remain separately
covered by the hosted matrix. The [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json) tracks documentation delivery. Consumer upgrades and live
verification remain separately owned.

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
