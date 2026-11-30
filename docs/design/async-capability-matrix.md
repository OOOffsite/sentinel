# Source-to-interface capability matrix

Reviewed against **0.7.0a0**, published 2026-11-30. This matrix describes implemented interfaces and bounded release evidence. It does not establish deployment, real publisher adoption or production capacity.

| Capability | Release state | Evidence and limit |
| --- | --- | --- |
| Legacy roster/activity/history | Shipped | Explicit identity binding, TTL and receipt-order replay; no exact work phase |
| Native transport and rig health | Since 0.5.0 | Retained address-level receipts and scoped episodes; no immutable seat edges or complete traffic history |
| Shared dashboard and static preview | Since 0.5.0 | Shared components; public preview uses visibly fictional fixtures |
| Source clock recovery | Since 0.6.0 | Later admissible samples recover blocked fields; retained raw rows unchanged |
| Browser refresh and recovery | Since 0.6.0 | SSE invalidation, periodic aging, bounded fallback, pause/replay and safe failure states |
| Intake diagnostics | Since 0.6.0 | Current process-local POST response counts, not producer delivery proof |
| GitHub selected jobs | Since 0.7.0a0 | Exact configured repository/commit/run/attempt/jobs; independent source history |
| Desktop reported turns | Since 0.7.0a0 | Trusted, explicitly bound publisher file; no process liveness or execution claim |
| Source coverage API | Since 0.7.0a0 | Bounded current summary; available when optional collection is disabled |
| OpenRig coverage card | Separately distributed patch | Isolated patch validation passed; a live paired deployment remains unqualified |
| Project proof and declared relationships | Proposed | Separate source binding and contracts required |
| Directed communication and mission acceptance | Unsupported where evidence is absent | Never infer endpoints, custody or acceptance from addresses, recency or queue status |
| Shared namespaces and tiered retention | Planned for 0.8 | Not implemented in released 0.7.0a0 |

## Verification and operational limits

The [release record](../guides/release-0.7.0a0.md) documents source and installed checks, bounded browser acceptance and remaining limitations. Historical test counts do not certify a newly deployed environment. Real desktop publishers, a live companion pair, cross-browser behavior and sustained source load remain separate qualification work.

The [observation model](../wiki/observation-model.md) explains freshness, independent clocks and replay. The [v3 contract](evidence-sources-v3.md) defines source revisions; these are not interchangeable with the legacy journal cursor. The [performance follow-up](../reference/async-performance.md) records measured migration and ingest costs without claiming supported capacity.

See the [compatibility roadmap](openrig-compatibility-refactor-plan.md) for remaining implementation, and the [asynchronous reporting decision](../research/DRTW-async-reporting.md) for the original tradeoffs.
