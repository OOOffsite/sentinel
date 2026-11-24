# Shared UI package candidate verification

Initial shared-component candidate: **0.4.1.dev1**, 2026-11-24. The subsequent local layout candidate is **0.4.1.dev2**. Integration base: `d27cc87`. The candidate is prepared locally; no PyPI upload, GitHub release or website publication is part of this change. The published 0.4.0 artifacts remain intact.

## Ownership and scope

The frontend owner modularized the existing simulation presentation and retained its recordings. The Sentinel package lead owns the loopback routes, distribution resources, release checks and integration. The library peer owns the website's fixture adapter and preview provenance. An independent UI reviewer inspected asynchronous state, evidence semantics and accessible interaction behavior. Atlas runtime adoption and real exporter observations are recorded separately by the Atlas initialization lead.

Both applications share native custom elements and styles, with separate data adapters. The website mirrors the renderer unchanged and supplies visibly synthetic frozen fixtures. No additional monitor, telemetry exporter, queue, orchestration service, harness integration or Python runtime dependency is introduced. Observation contract 1.1.0, simulation contract 1.0.0 and initialization contracts remain unchanged.

## Checks and corrections

- Six Python module fixtures pass against source and an isolated installed wheel on Python 3.11.15. They cover schemas, ingestion, replay, source freshness, instance/configuration boundaries, HTTP guards and native skill projection.
- HTTP checks load both HTML entrypoints and their packaged assets, require correct JavaScript/CSS media types and `nosniff`, reject unsupported paths and traversal, preserve Host/Origin/Fetch Metadata guards, and limit mock WebSocket policy to the simulation page. Inline executable JavaScript is not allowed.
- Twelve Node tests execute the actual adapter/component source through deterministic boundary stubs. They cover bounded fetch and response-body deadlines, unavailable/retry behavior, intentional cancellation, late-response races, replay detail reconciliation, refreshed keyboard focus, explicit simulation accessibility labels and reserved constellation caption space. They pass on Node 24 and 26; they are not browser rendering tests.
- The shared simulation data is byte-identical to the integration base: 128 roster seats, 38 missions and four scenarios. The extracted reducer matches the original at 28 sampled positions and sequential replays. See the [frontend parity record](live-observed-parity.md).
- Static preview generation verifies shared reducer projections and component/style provenance. Site checks build 23 documentation pages and validate local links, anchors, asset paths and duplicate IDs across 26 HTML pages. See [preview provenance](product-preview.md).
- Wheel/source checks verify required resource bytes, archive safety, release markers, metadata, RECORD hashes, CLI entrypoints and zero runtime dependencies. A disposable environment installs the local wheel with `--no-index --no-deps`; `pip check` and both CLI help commands pass. Final artifact hashes and the candidate source commit belong to the local handoff receipt, avoiding a self-referential packaged hash.

Independent review corrected a stalled-fetch state that could retain a live label indefinitely, future log details retained after a backward replay seek, keyboard focus lost during periodic refresh, and an observed-only canvas accessibility label reused in simulation. Request deadlines cover response bodies as well as initial headers. Details are cleared when their record is absent from the accepted snapshot or beyond its cursor. A newest-sample age does not imply that every projected field is fresh.

## Rendered evidence and limits

The Atlas lead inspected the first modular source build in the in-app browser: 17 custom elements, an empty journal with 128 declared seats and eight configured bindings, unavailable mission/build/traffic evidence, seat search, grid layout, expanded dialog, Escape/focus return and motion toggle. No console errors or horizontal overflow were observed at actual CSS viewports 819 × 842, 745 × 1020 and 355 × 767. Browser scaling made the latter two differ from the requested dimensions.

That review found overlapping mesh captions and a team heading. The layout now reserves top and bottom caption zones, with a regression check. Browser automation also intermittently timed out; final installed-runtime fidelity and the corrected layout require the Atlas adoption check. No claim of comprehensive accessibility, screen-reader compatibility, contrast compliance, sustained performance or 128-seat capacity follows from these checks. Synthetic test data and static previews do not establish live fleet activity.

## Viewport layout follow-up: 0.4.1.dev2

The layout follow-up keeps the shared components, adapters and API contracts. At desktop sizes it reserves an in-flow 36px footer for observed controls and status, compacts header and analytics spacing, and lets the constellation use the remaining height. All 13 observed modules remain present. Below the desktop breakpoint the document scrolls normally. No body clipping, dependency or data projection is introduced. Layout rules are scoped to the application shell, leaving the website's embedded constellation sizing independent.

The Atlas lead measured the source preview at an actual CSS viewport of 1250 × 900: document dimensions matched the viewport, all 13 modules were inside its bounds and above the footer at y=864, height 36. The visible composition was assessed as coherent and snug. Two small primary-content overflows were found (traffic 145px content in 132px; matrix 129px in 125px). The final patch removes 16px of observed empty-chart whitespace and reduces matrix cell vertical padding without shrinking its text. Final package/adoption measurements, artifact hashes and exact source commit are recorded in the separate Atlas initialization evidence; this source measurement does not establish those later results.

Independent source review covers icon accessible names, active state, modal focus behavior, visible essential status and shell-scoped CSS. Fifteen Node regressions pass for the follow-up, including three new tests of visible simulation connection feedback and in-dialog endpoint validation; full simulation status remains visible and invalid local endpoints are reported inside the active dialog. Source regression and isolated installed-package checks must accompany this candidate. These checks are not a comprehensive screen-reader, contrast, touch or dense-data usability audit. The intended desktop checks include 1250 × 900, 1440 × 900 and 1595 × 1122; unmeasured viewports must not be reported as passed.

## Reproduce

```bash
python tests/test_module.py
node --test tests/test_live_adapter.mjs
python tools/build_product_preview.py
python tools/build_site.py --check
python -m build --no-isolation --outdir release-dist/dev2
python -m twine check --strict release-dist/dev2/*
python tools/check_release.py release-dist/dev2
```

Use the documented development and release dependencies in an isolated environment. Rendering remains a separate manual gate. No command above publishes a package or starts model sessions.
