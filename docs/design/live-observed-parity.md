# Shared simulation and observed UI

The dashboard, simulation and website preview reuse the same native Web Components and visual tokens. Their data adapters remain separate. The shared UI shipped in **0.5.0**; browser recovery and notifications shipped in **0.6.0**, with independent source panels added in **0.7.0a0**.

## Component boundary

`web/assets/sentinel-elements.js` owns rendering, accessible controls and component events. `sentinel.css` supplies layout, typography, color and focus states. The observed adapter reads validated status, roster, snapshot, intake and optional source APIs. The simulation adapter supplies authored scenarios. Neither adapter can substitute simulation for missing observations.

The constellation supports pointer and keyboard selection, pan, zoom, fit and an expanded view. The inspector offers a native selector for equivalent access. Native custom-element events keep interaction separate from collection and storage.

## Evidence and feedback

| Surface | Interpretation |
| --- | --- |
| Fleet seats | Declared membership plus explicitly bound sampled activity |
| Transport/health | Bounded retained receipts and scoped health episodes |
| Selected GitHub jobs | Explicitly configured run/job metadata; not overall release success |
| Desktop turns | Reported turn state and original capture freshness; not worker liveness |
| Mission and directed traffic panels | Unavailable until an authoritative supported producer exists |
| Pause/replay | Selected legacy history; current independent sources remain explicitly labeled |

The browser uses coalesced invalidation, periodic age refresh and bounded polling fallback. Failed reads retain an explicitly unavailable last view. A stream heartbeat never freshens source evidence. Shared components do not own source polling or invent graph links.

## Layout and accessibility

Desktop composition keeps controls, metrics, fleet view and evidence panels in a compact layout. Narrow screens use document flow. Controls retain labels, keyboard focus, pressed/disabled states and reduced-motion behavior. Synthetic fixtures test layout and interaction; they do not certify every browser or assistive technology.

## Verification and compatibility

See [release acceptance](../guides/release-0.8.0a0.md) for current installed/browser checks, [historical UI verification](package-ui-verification.md) for the original 0.5.0 implementation, and [preview provenance](product-preview.md) for fictional website data and shared-renderer integrity.

Project-owned HTML must be reviewed when component interfaces change. Package installation and a passing static preview do not upgrade a running receiver. Follow [operations](../guides/operations.md) for coordinated adoption and rollback.
