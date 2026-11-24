# Shared simulation and observed UI

The original `web/simulation.html` was the approved visual reference. Its compact header and toolbar, six-cell metrics strip, four-pod rail, interactive constellation, inspector, event stream, incident radar, time machine and five analytics surfaces now come from native Web Components shared with the actual monitor.

## Architecture and ownership

- `web/assets/sentinel.css` starts with the original simulation CSS and adds custom-element layout, accessible focus, empty-state and responsive rules.
- `web/assets/sentinel-elements.js` defines the shell, KPI strip, pod rail, signal dictionary, scope filter, constellation, inspector, event stream, incident radar, time machine, traffic chart, activity mix, comparison, cross-pod matrix, mission chart and observation coverage.
- Components own their rendering and interaction. The constellation owns canvas layout, pointer selection/panning, keyboard navigation, zoom, fit, focus-managed expansion, trace state and resize handling. The inspector provides the equivalent native keyboard selector. Other components own control events, charts, metadata details and accessible empty states.
- `web/assets/live-adapter.js` reads only the existing status, roster and snapshot APIs. It projects existing observed metadata into component models and exports the received snapshot. It does not import simulation code or fixtures.
- `web/assets/simulation-adapter.js` drives the original recordings, scenarios, playback, density, filters, bookmarks/comparison, export and optional strictly local mock WebSocket integration.
- `web/assets/simulation-model.js` exports DOM-independent `createModel(roster, backlog)`, `applyEvent(model, event)`, `advanceModel(model, time, recording)` and `eventKind(event)`. Only simulation consumers import it.
- Both HTML entrypoints compose the same `sentinel-shell`. The simulation retains its complete original embedded `atlas-data` block. Native ES modules require serving these pages over HTTP; use Sentinel's `/simulation.html` route rather than opening a file URL.

Frontend ownership: `/root/sentinel_live_ui`, branch `codex/atlas-live-ui`, base `d27cc87`. Package routes, packaging, backend contract checks and candidate release integration belong to `/root/sentinel_package_lead`. The product-preview peer owns its generator and site assets. No new monitor, exporter, queue, scheduler, harness adapter or backend contract is introduced.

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

The live API has no sender/recipient pairs, incident lifecycle, mission acceptance, build outcomes or coding/review/testing subphases. Corresponding reference UI surfaces remain present with em dashes and concise reasons. No dispatch streaks, topology communication links, fabricated charts or zero success/incident totals appear. Working activity does not establish a task result.

The existing server remains responsible for TTL freshness and replay reduction. A failed fetch retains the last view with an explicit unavailable banner. Polling is generation-guarded, abortable and bounded by an eight-second deadline covering both fetch and JSON body resolution. A timeout marks the retained view unavailable and releases the polling guard for retry; intentional cancellation does not report a connection failure. Each request owns its timer, so an older completion cannot cancel a newer deadline. Pausing and scrubbing cannot be overwritten by an older response. Selected event details are reconciled against every accepted snapshot and cleared when absent or newer than its cursor. The inspector labels the shared source timestamp as newest sample age, without implying identical freshness across all projected fields. Cursor regression or namespace change resets comparison evidence. Running and needs-input counts describe known samples only; where no state is known they display an em dash.

Simulation origin remains explicit in its source badge, footer, exports and page link. Optional mock WebSocket connections permit only explicit localhost/127.0.0.1 ports, validate contract 1.0.0 manifest and event references/sequences, and retain only the received prefix after a gap. A compatible external local mock server is optional and not included in the repository or package; the page does not start one. Loopback WebSocket CSP allowance belongs only to the simulation route.

## Verification

- All four JavaScript modules parse with `node --check`.
- Original embedded simulation data equals base `d27cc87` byte for byte: 7,308,151 bytes, SHA-256 `813cb3a96eb0f6c08a553f56bfdb07cab2c98b48154312704e28ba5701f774c6`.
- Preserved 128 roster seats, 38 backlog missions and all four recorded scenarios.
- Extracted pure reducer equals the original inline reducer at 28 sampled timestamps across the four scenarios; sequential replay matches direct seek at those same 28 points.
- `node --test tests/test_live_adapter.mjs`: 12 deterministic tests pass. The real adapter runs in a Node VM with stub components, fetch and timers, covering hung fetch/body deadlines, retry, intentional cancellation, generation races, event-detail replay reconciliation and newest-sample labeling. Shared-component method tests cover focus restoration for refreshed incident/timeline/unmapped controls and origin-specific canvas accessibility labels and reserved top/bottom mesh caption space in orbital and grid layouts. These are source-level regression tests, not browser verification.
- Refreshing incident, timeline jump and unmapped identity controls preserves focus by stable keys. Long configured project titles and namespace labels may wrap without imposing a fixed minimum width.
- `git diff --check` passed.
- Package lead owns final HTTP, wheel/sdist and rendered browser verification; those outcomes must be recorded with the release evidence rather than inferred from source checks.

The interface is observation-only. It has no model launch, mission mutation, production deployment or live-trading controls.


## Desktop viewport composition (development candidate)

The observed dashboard moves Follow live, Pause/inspect, seat visibility, motion, snapshot export and the separate simulation link into a full-width, 36px footer row. Icon buttons retain accessible names, titles and pressed/disabled state; a short status summary keeps essential unavailable/unknown/simulation state fully visible without hover, with detailed context available by tooltip. The footer occupies layout space rather than covering analytics. Simulation retains its scenario/playback toolbar.

At a minimum 1200 CSS pixels wide and 760 pixels high, the shell uses the viewport height with compact header/metrics, a scope-and-legend utility row, a flexible main row, one weighted analytics strip and the footer. Matrix and coverage receive additional width; compact visible labels keep their primary values available without scrolling. The main row contains pods, the constellation, and inspector/event panels side by side. Incident radar and observation coverage move into the analytics strip. Long event, inspection and metadata details scroll inside their visible panels; no body overflow clipping is used. At narrower sizes the modules return to vertical document flow. Viewport sizing is scoped under `sentinel-shell` so an embedded website constellation does not inherit application layout.

Target viewports are 1250×900, 1440×900 and 1595×1122 CSS pixels. Root browser measurement at actual 1250×900 confirmed document bounds of 1250×900, all 13 module cards inside the viewport and above the footer at y=864 with height 36, with a coherent and snug visual assessment. That review found two internal overflows: traffic detail client height 132 versus scroll height 145, and matrix client height 125 versus scroll height 129. The final CSS adjustment reduces the observed empty traffic chart by 16px and matrix cell vertical padding by 2px per row; packaged adoption/recheck remains the final verification step. Source tests alone do not establish fit. The follow-up suite totals 15 Node regressions, including visible simulation connection feedback and an inline dialog validation error that clears on edit, retry and reopen.
