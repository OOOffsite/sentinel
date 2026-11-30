# Shared simulation and observed UI

The original `web/simulation.html` was the approved visual reference. Its compact header and toolbar, six-cell metrics strip, four-pod rail, interactive constellation, inspector, event stream, incident radar, time machine and five analytics surfaces now come from native Web Components shared with the actual monitor.

## Architecture and ownership

- `web/assets/sentinel.css` starts with the original simulation CSS and adds custom-element layout, accessible focus, empty-state and responsive rules.
- `web/assets/sentinel-elements.js` defines the shell, KPI strip, pod rail, signal dictionary, scope filter, constellation, inspector, event stream, incident radar, time machine, traffic chart, activity mix, comparison, cross-pod matrix, mission chart and observation coverage.
- Components own their rendering and interaction. The constellation owns canvas layout, pointer selection/panning, keyboard navigation, zoom, fit, focus-managed expansion, trace state and resize handling. The inspector provides the equivalent native keyboard selector. Other components own control events, charts, metadata details and accessible empty states.
- `web/assets/live-adapter.js` reads the existing status/roster APIs and the additive v2 snapshot API, with v1 snapshot fallback only when the v2 route returns HTTP 404. It projects received metadata into component models and exports both observation and independent native evidence. It does not import simulation code or fixtures.
- `web/assets/simulation-adapter.js` drives the original recordings, scenarios, playback, density, filters, bookmarks/comparison, export and optional strictly local mock WebSocket integration.
- `web/assets/simulation-model.js` exports DOM-independent `createModel(roster, backlog)`, `applyEvent(model, event)`, `advanceModel(model, time, recording)` and `eventKind(event)`. Only simulation consumers import it.
- Both HTML entrypoints compose the same `sentinel-shell`. The simulation retains its complete original embedded `atlas-data` block. Native ES modules require serving these pages over HTTP; use Sentinel's `/simulation.html` route rather than opening a file URL.

Frontend ownership: `/root/sentinel_live_ui`, branch `codex/atlas-live-ui`, base `d27cc87`. Package routes, packaging, backend contract checks and candidate release integration belong to `/root/sentinel_package_lead`. The product-preview peer owns its generator and site assets. The frontend introduces no monitor, collector, queue, scheduler or harness adapter. The package lead owns the additive native evidence contract and integration into the existing exporter process.

## Shared component API

Importing `sentinel-elements.js` registers native custom elements. Their `.data` property accepts explicit view models; they emit bubbling CustomEvents. `components(root)` returns the mounted parts of a shell. Direct use of individual elements is supported for static previews.

The constellation accepts:

```js
mesh.data = {
  origin: "observed", label, summary, centerTitle, centerSubtitle,
  teams: [{ id, name, color }],
  roster: [{ id, team, label, lead }],
  agents: new Map([[id, { state, observed, needsInput, lastPulse }]]),
  visible: new Set(ids), selected, tones, glyphs,
  linksAvailable: false, links: [], messages: [], time: 0,
  motion: false, incidents: new Set()
};
mesh.addEventListener("seat-select", event => select(event.detail.id));
mesh.draw();
```

A supplied link has `{from, to, alpha?}`; a supplied dispatch has `{from, to, at}`. Only adapter-provided records may produce message streaks. The component has no polling, source inference or synthetic fallback, and it owns no animation loop. Static previews set motion false and invoke draw after assigning data.

Other component events include `sentinel-control`, `scope-change`, `team-select`, `trace-change`, `event-filter`, `event-select`, `time-control` and `comparison-control`. Adapters own their meanings and source transitions.

## Evidence boundaries

The live interface uses configured project title, namespace, roster, runtime and team membership. Declared seats stay visible even with an empty journal, with hollow marks and explicit unobserved labels. Unknown observed activity stays distinct from idle and from unobserved. Unmapped node IDs remain neutral. A lead hexagon reflects the declared roster name, never inferred authority or communication.

The v1 observation API does not supply transport, health or mission evidence. The additive v2 projection supplies independently sampled native transport rows, scoped health episodes and mission indexing. Native addresses do not establish immutable seat joins, so the constellation and cross-pod matrix continue to show no communication links or inferred counts. Mission acceptance, build outcomes and coding/review/testing subphases remain unavailable. Working activity does not establish a task result.

The existing server remains responsible for TTL freshness and replay reduction. A failed fetch retains the last view with an explicit unavailable banner. Polling is generation-guarded, abortable and bounded by an eight-second deadline covering both fetch and JSON body resolution. A timeout marks the retained view unavailable and releases the polling guard for retry; intentional cancellation does not report a connection failure. Each request owns its timer, so an older completion cannot cancel a newer deadline. Pausing and scrubbing cannot be overwritten by an older response. Selected event details are reconciled against every accepted snapshot and cleared when absent or newer than its cursor. The inspector labels the shared source timestamp as newest sample age, without implying identical freshness across all projected fields. Cursor regression or namespace change resets comparison evidence. Running and needs-input counts describe known samples only; where no state is known they display an em dash.

Simulation origin remains explicit in its source badge, footer, exports and page link. Optional mock WebSocket connections permit only explicit localhost/127.0.0.1 ports, validate contract 1.0.0 manifest and event references/sequences, and retain only the received prefix after a gap. A compatible external local mock server is optional and not included in the repository or package; the page does not start one. Loopback WebSocket CSP allowance belongs only to the simulation route.

## Verification

- All four JavaScript modules parse with `node --check`.
- Original embedded simulation data equals base `d27cc87` byte for byte: 7,308,151 bytes, SHA-256 `813cb3a96eb0f6c08a553f56bfdb07cab2c98b48154312704e28ba5701f774c6`.
- Preserved 128 roster seats, 38 backlog missions and all four recorded scenarios.
- Extracted pure reducer equals the original inline reducer at 28 sampled timestamps across the four scenarios; sequential replay matches direct seek at those same 28 points.
- `node --test tests/test_live_adapter.mjs`: 27 deterministic tests pass. The real adapter runs in a Node VM with stub components, fetch and timers, covering hung fetch/body deadlines, retry, intentional cancellation, generation races, event-detail replay reconciliation and newest-sample labeling. Shared-component method tests cover focus restoration for refreshed incident/timeline/unmapped controls and origin-specific canvas accessibility labels and reserved top/bottom mesh caption space in orbital and grid layouts. These are source-level regression tests, not browser verification.
- Refreshing incident, timeline jump and unmapped identity controls preserves focus by stable keys. Long configured project titles and namespace labels may wrap without imposing a fixed minimum width.
- `git diff --check` passed.
- Package lead owns final HTTP, wheel/sdist and rendered browser verification; those outcomes must be recorded with the release evidence rather than inferred from source checks.

The interface is observation-only. It has no model launch, mission mutation, production deployment or live-trading controls.


## Desktop viewport composition (development candidate)

The observed dashboard moves Follow live, Pause/inspect, seat visibility, motion, snapshot export and the separate simulation link into a full-width, 36px footer row. Icon buttons retain accessible names, titles and pressed/disabled state; a short status summary keeps essential unavailable/unknown/simulation state fully visible without hover, with detailed context available by tooltip. The footer occupies layout space rather than covering analytics. Simulation retains its scenario/playback toolbar.

At a minimum 1200 CSS pixels wide and 760 pixels high, the shell uses the viewport height with compact header/metrics, a scope-and-legend utility row, a flexible main row, one weighted analytics strip and the footer. Matrix and coverage receive additional width; compact visible labels keep their primary values available without scrolling. The main row contains pods, the constellation, and inspector/event panels side by side. Incident radar and observation coverage move into the analytics strip. Long event, inspection and metadata details scroll inside their visible panels; no body overflow clipping is used. At narrower sizes the modules return to vertical document flow. Viewport sizing is scoped under `sentinel-shell` so an embedded website constellation does not inherit application layout.

Target viewports are 1250×900, 1440×900 and 1595×1122 CSS pixels. Root browser measurement at actual 1250×900 confirmed document bounds of 1250×900, all 13 module cards inside the viewport and above the footer at y=864 with height 36, with a coherent and snug visual assessment. That review found two internal overflows: traffic detail client height 132 versus scroll height 145, and matrix client height 125 versus scroll height 129. The final CSS adjustment reduces the observed empty traffic chart by 16px and matrix cell vertical padding by 2px per row; packaged adoption/recheck remains the final verification step. Source tests alone do not establish fit. The viewport follow-up suite originally totaled 15 Node regressions, including visible simulation connection feedback and an inline dialog validation error that clears on edit, retry and reopen.

## Native evidence candidate (0.4.1.dev3)

The live adapter accepts the v2 wrapper's unchanged observation snapshot and separate native projection. It falls back to v1 only on HTTP 404; malformed v2 responses and other HTTP failures retain an explicitly unavailable last view. Native domain state, partial coverage, stale samples and unsupported sources remain visible. Native evidence can arrive independently of v1 log rows.

Transport uses retained native outbox metadata. The Recorded series uses `recorded_ns` (outbox creation), never a claimed dispatch time; Delivered uses an actual non-null delivery receipt timestamp. Twelve five-minute bins cover the hour ending at the native sample's source time. Undated, future and out-of-window records do not acquire invented timestamps. Counts and chart bins are retained observations/lower bounds, not traffic rates, lifetime totals, reads or acceptance. The event filter exposes retained delivery states and allows inspection of sanitized row metadata. Address-only records never generate seat joins, mesh streaks or cross-pod matrix values.

Health panels display native canonical episodes, their status and their own freshness. An empty response shows no assessed/returned episodes with limited coverage, never a healthy fleet or a zero-success claim. Sample receipt freshness does not substitute for assessment freshness: the detail record distinguishes null rig assessment from source-global coverage/evaluation and includes explicit scope labels. Mission coverage reports project binding unavailable and the declared count; global generic mission IDs do not establish Atlas indexing or acceptance. The build verdict remains unsupported.

Native event details use stable domain-prefixed IDs and resolve to the native row, rather than coercing native IDs into v1 log sequence numbers. Every accepted snapshot reconciles the selection. Missing rows, cursor-zero replay and source boot/configuration changes clear incompatible details. The server owns native receipt cutoff and observation-sequence anchoring for replay; the frontend does not invent a shared cursor for the two streams. Native provenance exposes sample ID, admission classification, received/source timestamps, source boot/version and configuration digest. Clock/boot admission anomalies appear in the provenance row and full metadata inspector.

Source verification adds ten regressions to the existing fifteen: actual v2 model projections and one-hour bins; null/old/future assessment timestamps; empty and authored-complete mission indexing; stale/partial native episode detail; replay and boot reconciliation; absent domains; independent provenance/admission; 404-only fallback with identical replay cursor; failed-v2 last-view handling; and shared component rendering with simulation defaults preserved. These 27 Node tests use controlled source-boundary fixtures and are not runtime telemetry or browser evidence. The native populated chart has a 48px desktop plot and compact visible receipt/coverage notes; actual populated layout at the three desktop targets and narrow screens remains the package lead's browser verification gate.

Final source regressions additionally prove source-global health evaluation cannot become project assessment, preserve scope/evaluation fields in both detail paths, and show unbound mission indexing without a zero project count. Pseudonym fixtures use the pinned exporter's 32-character output.

Populated installed dev3 review found and fixed cramped freshness tags and small traffic/health/matrix overflows. Observed desktop analytics now reserve 204px with full-line status tags; all 13 module bounds fit above the footer at1250×900,1440×900,1595×1122. Only the event feed scrolls internally. A390×844 view has no horizontal overflow and uses normal verticalflow. Screenshots were reviewed separately from these source tests.


## Availability clarification (0.4.1.dev5 candidate)

The reported 8766 origin now belongs to Portfolio Scan, whose native projection is waiting with no samples. Atlas remains on 8772. At the diagnosis checkpoint Atlas returned a fresh native sample, 28 retained transport rows, partial rig health with zero rows and source-global coverage, and unsupported mission indexing with `mission_scope_unverified`. This is an origin mismatch plus genuine source limits, not a loss of available Atlas transport. Runtime origin assignments are documented in local adoption evidence, never hard-coded into the shared UI.

Empty native filters now include the configured project ID and explain the selected domain's actual state. Source read failure, invalid response, size bound, unsupported version, rig mismatch and boot change have distinct visible explanations. No-sample replay gaps are labeled at the selected journal cursor rather than described as a current collection failure. The known mission declaration count remains visible even when indexing is unsupported; Indexed is an em dash, so the source's placeholder zero cannot imply a verified empty project index. The cross-pod note says addresses are not verified seats. Rig health distinguishes source failure from an empty, limited assessment.

The existing available transport model, timestamp bins, data contracts, exporter, APIs, seat roster, native identity checks and replay selection are unchanged. Simulation defaults remain unchanged. Thirty-two deterministic frontend regressions pass, including five new checks for project/replay feedback, exact failure reasons, declared-versus-indexed mission rendering, provenance replay/v1 support consistency and unknown history completeness for an empty retained transport window. A browser attempt from this child was blocked by the existing local-request guard; no security setting was weakened. Package and rendered verification are recorded separately in `build/evidence-clarity-dev5/` and the parent initialization evidence. A final runtime check found Portfolio Scan PID 30939 serves assets directly from this development checkout; these source edits therefore become visible on new Portfolio page loads without a restart, while its in-memory backend still reports dev3. Atlas assets remain the separately installed dev4 candidate until coordinated adoption. This coupling was reported and the parent explicitly authorized finishing the bounded patch in place; no process, configuration, exporter or data backend was changed.
