# Changelog

Release notes describe shipped behavior and its limits. See GitHub release assets and PyPI metadata for publication records.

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
- This development candidate is for local Atlas verification. No release publication is implied.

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
