# OpenRig operating model: integration constraints

Reviewed 2026-11-30. Public design summary for the OpenRig 0.7.21 compatibility baseline; later upstream documentation is research, not deployed compatibility evidence.

## Findings and implications

OpenRig controls native agent lifecycle and queues. Sentinel observes supported metadata. A saved declaration, materialized node, current occupant, ready harness and working application are distinct states.

Native delivery and permission observations describe their own bounded stages. A recorded request, accepted queue transition or completed permission observation does not prove all prompts are resolved or an assigned task passed review.

Service recovery and successor-session continuity must retain their controlling system's ownership. Sentinel must not create a competing supervisor, queue or exporter. Unknown identity or health remains unknown, even when a process or listener exists.

Current Sentinel projections cover the [capability matrix](../../design/async-capability-matrix.md). Additional lifecycle/permission signals need explicitly supported producer contracts before UI claims are added.

## Delivery status

See the [compatibility roadmap](../../design/openrig-compatibility-refactor-plan.md) for delivered and proposed work, and [release status](../../STATUS.md) for actual qualification.

## Primary references

- [OpenRig architecture](https://openrig.dev/docs/architecture)
- [Seat delivery](https://openrig.dev/docs/seat-delivery)
- [Setup reference](https://openrig.dev/docs/setup-reference)
