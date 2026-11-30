# DRTW: shared UNH overlay

Date:2026-11-30 UTC. Consumer: Sentinel live UI. The user specified the existing local UNH overlay; no library search or replacement implementation was needed.

| Reviewed foundation | Layer | Decision and limit |
| --- | --- | --- |
| Shared `/overlay.js`, UHarness APIv1 | Installed local service | Reuse unchanged. Pass configured project before its automatic mount. Record observed hash; do not vendor or claim ownership. |
| Native module/classic-script loading | Browser platform | Small optional loader only; no framework/dependency added. Bound waiting and clean up late automatic mount. |
| Shared dialog, focus and iframe controls | Existing UNH implementation | Reuse mount/open/close/destroy lifecycle. Do not implement a parallel control surface. |
| Existing Sentinel CLI/CSP/Host guard | Existing package | Add explicit flags; allow exact loopback resources, retain default policy and exporter guards. |
| Existing Sentinel footer/grid | Existing UI | Reserve the complete external launcher footprint after mount; do not restyle the shared shadow UI or cover primary modules. |

A second monitor/proxy, exported private credentials, hardcoded consumer scope, runtime config/schema changes, and per-harness adapters were rejected as unnecessary or incompatible with the request. The shared service owns its controlled actions; opening it does not authorize or execute an action. Sentinel's telemetry and readiness claims remain independent.

The observed external script SHA256 was `6ff3b5d2faa6f67b11a5814179cb46256116e82cadd4cc90519847dc26a0040f`. Its UHarnessv1 contract was inspected alongside the current UNH contract/definition-of-done/verification. This is point-in-time compatibility evidence, not a vendored/SRI pin or a guarantee about later service changes.
