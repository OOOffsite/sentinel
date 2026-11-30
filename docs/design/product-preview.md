# Public product preview

The website uses Sentinel's actual shared `sentinel-constellation` component with an explicitly fictional software-team dataset. It has no fleet connection, runtime adapter, background collector, or independent canvas renderer. The simulation and synthetic observation modes remain visibly labeled throughout.

## Public fixture boundary

`site/fixtures/software-team-demo.json` is the canonical authored input. It declares four fictional teams—Platform, Experience, Delivery, and Quality—with 32 seats each and eight generic software milestones. Roles are lead, engineer, reviewer, tester, and writer. Assignments are described as fictional workstreams, not filesystem locations or ownership claims about an actual project.

The generator expands that compact declaration into deterministic simulated events at three frozen moments: 45, 90, and 150 seconds. Its timestamps use a fixed example epoch; they are not capture timestamps or live observations. The final sample has six of eight fictional milestones accepted. These counts illustrate the interface and do not describe product acceptance or measured fleet capacity.

The website generator does not read application HTML recordings, project rosters, session files, runtime telemetry, or private consumer data. Publishing a fixture requires an explicit edit to the public fixture declaration. Source isolation is checked by the preview tests.

The internal event names, extension keys, and group identifiers follow the unchanged simulation contract `1.0.0`. They remain compatible with its existing validator and reducer. The public wrapper maps internal grouping identifiers to the fictional team labels; they do not identify monitored projects. No external wire schema is renamed or reinterpreted for this preview.

## Shared implementation

`web/assets/sentinel-elements.js` is mirrored byte-for-byte to `site/assets/product-preview-elements.js`. The preview imports this shared module directly and supplies the mesh's `.data` model. Canvas layout, drawing, hit testing, pan/zoom, keyboard controls, and selection remain owned by the shared component.

The mesh sits inside a shadow root so the application stylesheet cannot change the marketing page. `web/assets/sentinel.css` is mirrored to `product-preview-elements.css`, with its single `:root` selector changed to `:host`. Wrapper rules size the embedded panel and hide full-application timeline and expand controls. The website supplies its own labeled frozen-moment control. The shared module is not rewritten.

Regeneration imports the pure `web/assets/simulation-model.js` reducer and compares every frozen agent state, event, incident, counter, mission summary, and cursor with the generator's independent deterministic projection. A mismatch fails generation. Neither runtime adapter is loaded and no application startup is executed.

Simulation structural links follow the authored lead relationships. Message highlights come only from authored `message.sent` events within the component's existing 2.2-second display window. Motion is disabled, so the examples stay frozen. Simulation phases and message effects are not presented as observed telemetry features.

## Synthetic observation examples

The observed-view examples are authored fixture models, not exported runtime data or complete API responses. Sixteen fictional nodes map to four declared seats per team; the other 112 seats remain unobserved. The preview establishes no real identity bindings.

Fresh examples show five-second-old working/idle samples. Stale examples show 120-second-old unknown activity and presence against a 90-second TTL. When every presence value is unknown, the running KPI is an em dash. The inspector omits simulation-only missions and message counters, while `needs_input` and historical completeness remain unknown.

Observed models have empty link and message arrays, no incidents, `linksAvailable:false`, and `motion:false`. They cannot obtain simulated transport effects through fallback data. The agent dropdown and native selection events refer only to these fictional identities. No website fixture is a production data source.

## Generation and verification

```sh
python tools/build_product_preview.py
python tools/build_product_preview.py --check
python tests/test_product_preview.py
node --check site/assets/product-preview.js
python tools/build_site.py --check
```

Regeneration requires Node to compare the shared reducer and check JavaScript syntax. The `--check` mode is Python-only and compares the expected artifacts byte-for-byte. The focused tests use the project's development test dependencies, including `jsonschema`.

The builder produces three artifacts: `product-preview-data.js`, the unchanged shared component module, and the scoped shared stylesheet. Provenance includes hashes of the public fixture declaration, expanded recording, shared component, stylesheet, and pure reducer. It does not include workstation paths, session identities, credentials, or runtime timestamps.

The preview tests verify:

- Input isolation: only the authored public fixture and shared implementation files are read.
- Fictional roster content, unique seats, neutral team labels, and exact milestone provenance.
- Every generated event against the unchanged simulation-event schema.
- Agreement with the actual shared reducer at all three frozen moments.
- Fresh/stale unknown semantics and absence of message evidence in observed fixtures.
- Generated artifact consistency and absence of network/timer collection in the static wrapper.

After changing the fixture, generator, shared UI, reducer, or stylesheet, regenerate and check before publication. Editing generated JavaScript alone is not a durable update. The site build checks generated-source consistency before copying public assets.

## Verification limits

The fixture and consistency tests do not establish visual accessibility conformance, a real fleet connection, exporter interoperability, or sustained 128-seat capacity. Browser rendering and interaction review is a separate publication check. Earlier screenshots or browser reviews of a different dataset do not verify this replacement fixture. The public wrapper intentionally presents a frozen demonstration, with full application controls and runtime verification documented separately.
