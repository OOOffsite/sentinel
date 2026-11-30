# Historical shared-UI verification

This page records **0.4.1.dev1–dev2**, the shared-component and compact-layout development candidates incorporated into **0.5.0**. The candidate labels were never separate public releases. Use [current status](../STATUS.md) for published artifacts and later verification.

The implementation separates shared native custom elements from observed and simulation adapters. The static preview reuses the same renderer with fictional fixtures. No additional collector or harness connection is introduced by the UI.

Original checks covered packaged routes and resources, component composition, selection/filtering, expanded views, Escape/focus return, reduced motion and responsive overflow. Review findings led to reserved caption space and more compact empty-state panels. Those checks describe the original implementation, not every current browser, screen reader or workload.

Subsequent release evidence supersedes the original acceptance status: [0.5.0 provenance](../guides/release-0.5.0.md), [0.6.0 browser recovery](../guides/release-0.6.0.md), and [0.7.0a0 installed/browser acceptance](../guides/release-0.7.0a0.md). Package installation and runtime adoption remain separate.
