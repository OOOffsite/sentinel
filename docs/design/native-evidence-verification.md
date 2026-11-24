# Native evidence candidate verification

Development candidate 0.4.1.dev3 follows baseline `b15be2de3e12a93b3f3a4c8dec756bd79b8d3c39`. It remains unpublished. This is the source/package evidence record; a live runtime adoption receipt is separate.

## Verified boundaries

- Six original module fixtures pass in source and against a fresh installed wheel: schema, receiver/asset guards, normalized ingestion, replay/TTL, identity/configuration, and native skill projection.
- Thirteen native Python tests pass against source and installed package. They cover retry identity, immutable replay anchor under clock rollback/equal receipt/no observation progress, cumulative source-clock high-water, future clocks, null/retired boots, atomic rejection, namespace/instance/config boundaries, HTTP v2/v1 guards, strict payload/schema agreement and populated exact-pinned HMAC projection through the receiver/journal.
- Fourteen exporter Node tests pass with the exact external upstream module supplied; no integration test is skipped. They cover retained pseudonyms/privacy, conflicting receipts, scoped health and source-global provenance, rig/name/boot/version checks, isolated failures, immutable bounded native delivery, hanging-source cancellation, pending upstream transaction priority, unbound mission rejection, disabled seat sampling and matching single-rig/log scope.
- Twenty-seven frontend Node regressions pass against installed assets: prior interaction/focus/timeout tests plus native binning, partial/stale/absent states, independent provenance, replay reconciliation, 404-only fallback, no address-derived mesh links, source-global health assessment separation and unbound mission labeling. Shared simulation component behavior remains covered.
- Independent library review reproduced and resolved the 32-character ID mismatch, wrong-rig health admission and unbound global mission index. It independently tested write-lock/anchor contention, replay, clocks, boots, atomic batches and legacy reader compatibility. Final source review found no remaining actionable blocker in the reviewed scope.
- The original observation/configuration, snapshot/history/roster, simulation and initialization schema bytes remain unchanged. Release version markers and additive schemas/routes are deliberate. The original 128-seat/38-mission/four-scenario simulation recording remains unchanged.

## Actual source and package proof

A read-only projection against installed OpenRig 0.7.21 and the exact pinned exporter returned 23 retained outbox receipts and zero rig-scoped health episodes. Project assessment was unavailable and global mission indexing stayed unsupported. The normalized payload passed the Python validator and JSON schema. One measured sample took 30ms with the checkpoint hash unchanged; these dated probe values are not a claim of continuous or complete observations. No probe sent data into the actual Atlas monitor.

The wheel/sdist passed strict metadata, archive/privacy exclusions, RECORD integrity, required resources and source parity checks. A fresh virtual environment installed the wheel offline with no runtime dependencies, passed pip check and all CLI help checks, then ran the above 60 tests with test-only dependencies added. Installed HTTP serving proved seven exact asset/page byte matches, proper MIME types and six schema-valid API reads, including empty cursor-zero native replay.

The installed preview uses an isolated SQLite online backup of actual Atlas observations and a real bounded native sample with original timestamps. Populated viewport inspection is an explicit final gate; this source record does not infer browser results from unit tests. The actual Atlas monitor, daemon, seats, forwarder and checkpoint remain unchanged by candidate preparation.

See [native evidence](../reference/native-evidence.md) for source limitations, migration and rollback. No mesh/cross-pod identities, project mission acceptance, build verdict, public publication, production readiness or capacity claim is introduced.
