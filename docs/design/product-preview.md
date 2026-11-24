# Product preview provenance

The website uses the same native `sentinel-constellation` element as the observed and simulation applications. Its static fixture adapter supplies data; it contains no independent canvas renderer and never loads either runtime adapter.

## Shared implementation

`web/assets/sentinel-elements.js` is mirrored byte-for-byte to `site/assets/product-preview-elements.js`. It registers the shared custom elements and exposes the mesh through its `.data` property, `.draw()` method, and bubbling `seat-select` event. The preview imports that module directly. Canvas layout, drawing, hit testing, pan/zoom, keyboard controls and trace selection remain owned by the shared component.

The mesh sits inside a shadow root so the application stylesheet cannot change the marketing page. `web/assets/sentinel.css` is mirrored to `product-preview-elements.css`, with its single `:root` selector changed to `:host` to scope the same tokens. Small wrapper rules size the embedded panel and hide the application timeline and expand control; the website's labeled frozen-moment control stays outside the shadow root. The module itself is never rewritten.

No inline JavaScript function extraction remains. The generator reads only the named `atlas-data` JSON block from `web/simulation.html`, independently of executable script order. The shared module and stylesheet are expected to remain self-contained; new imports or asset references require corresponding explicit static-source handling.

## Recorded simulation

The preview uses the first included scenario, `steady` / “Steady-state delivery”, seed 19, and frozen moments at 45, 90 and 150 seconds. All 128 declared seats and four teams remain present.

Regeneration imports the pure `web/assets/simulation-model.js` module and calls `createModel`, `advanceModel`, and `eventKind`. It compares every exported agent state, event, incident, counter, mission summary and cursor with the generator's independent deterministic projection. A mismatch fails generation. This does not import the simulation runtime adapter or execute application startup.

The fixture adapter maps these recorded states into the shared mesh model. Simulation-only structural links follow the declared roster's lead relationships; message highlights come only from recorded simulated `message.sent` events within the existing 2.2-second display window. Motion is disabled, so highlights stay frozen. Simulation labels remain visible.

## Synthetic observed examples

The two observation fixtures are authored examples, not exported runtime data or complete API responses. Sixteen fictional fixture nodes map to four declared seats per team; the other 112 seats remain unobserved. The preview asserts no real identity bindings.

Fresh fixtures show five-second-old working/idle observations. Stale fixtures show 120-second-old unknown activity and presence against a 90-second TTL. When every presence value is unknown, the running KPI shows an em dash. The inspector omits simulation-only missions and message counters.

The observed mesh model supplies empty link and message arrays, no incidents, `linksAvailable:false`, and `motion:false`. It cannot acquire simulated transport effects by falling back to the simulation model. Native selection events map back to fixture identities, and a native dropdown provides equivalent keyboard access. No website fixture is a production data source.

## Build and consistency checks

```bash
python3 tools/build_product_preview.py          # Regenerate; Node checks reducer equality and JS syntax
python3 tools/build_product_preview.py --check  # Python-only data and source consistency check
node --check site/assets/product-preview.js
node --input-type=module --check < site/assets/product-preview-elements.js
python3 tools/build_site.py --check
```

The builder produces three artifacts: frozen data, the unchanged shared module, and the scoped shared stylesheet. `--check` compares all three byte-for-byte against the current sources and projection. Provenance records hashes of both application HTML files, the canonical recording, shared component, stylesheet and pure reducer. No runtime timestamps, workstation paths or credentials enter the generated data.

The normal site build copies these JavaScript and CSS files through its existing asset rules. No backend route, package version or production installation is changed by this website integration. After any shared UI, reducer, stylesheet or application HTML change, regenerate and check before committing or packaging.

## Verification on 2026-11-24

- Pure shared reducer output matched all three frozen snapshots.
- Mirrored JavaScript matched the shared component source exactly; the stylesheet matched the single declared selector adaptation.
- JavaScript syntax and the Python-only generated-source check passed.
- A Node harness instantiated the actual registered mesh class and ran 42 renders at 760 × 460 and 360 × 350: simulated snapshots/team filters plus observed fresh, stale and empty fixtures in orbital and grid layouts. Coordinates were finite, all 128 planned positions remained present, stale glyphs were unknown, empty fixtures had no observed glyphs, hit testing resolved the selected seat, and observed link status remained unavailable. Network/timer/animation sentinels recorded zero calls.
- Integrated documentation build/link checks passed. Module tests are a separate package-integration check.

The earlier extracted-renderer adapter received desktop/mobile browser inspection. That evidence does not verify this subsequent custom-element integration. The in-app browser timed out during navigation before the new preview scripts were requested; modular-preview browser review remains outstanding. Source checks and mocked canvas execution do not establish visual or accessibility conformance.

## Limits

This static preview is not a screenshot of a verified fleet, an exporter interoperability check, a workload benchmark, or evidence of sustained 128-seat operation. Full runtime controls and unsupported analytics states are verified by the application/package integration task. The public wrapper intentionally presents a smaller, frozen demonstration.
