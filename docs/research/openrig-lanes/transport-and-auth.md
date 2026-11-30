# OpenRig transport and browser boundaries

Reviewed 2026-11-30. Public design summary for the OpenRig 0.7.21 compatibility baseline; later upstream documentation is research, not deployed compatibility evidence.

## Findings and implications

Retain the pinned finite-metadata/OTLP collector and Sentinel's durable journal as the observation path. “Finite” describes bounded source reads; it does not mean the dashboard has no streaming updates. Sentinel has provided SSE invalidation since 0.6.0.

OpenRig raw events are not a complete derived-state or historical delivery feed. A notification should wake a bounded snapshot read, with periodic reconciliation and explicit gaps. The browser should use Sentinel's same-origin APIs rather than gain direct privileged daemon access.

Host, Origin and Fetch Metadata checks protect the loopback browser boundary; they do not authenticate remote tenants. Diagnose the exact request and endpoint before changing a guard. The optional explicit loopback origin does not trust forwarded headers or change the listening address.

The native wrapper remains pinned to OpenRig 0.7.21. Documentation for 0.7.26 is useful research but does not establish compatible runtime bytes. Broader support needs exact-version fixtures.

## Delivery status

See the [compatibility roadmap](../../design/openrig-compatibility-refactor-plan.md) for delivered and proposed work, and [release status](../../STATUS.md) for actual qualification.

## Primary references

- [OpenRig telemetry](https://openrig.dev/docs/telemetry)
- [Browser boundaries](https://openrig.dev/docs/architecture)
- [Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)
