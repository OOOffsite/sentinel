# DRTW: durable storage, caching and accessible archives

**Date:** 2026-11-30. **Consumer:** Sentinel 0.8 / DocsMax. **Status:** architecture recommendation; no database or cache was installed, started, migrated or performance-qualified by this research. [Pilot acceptance](../wiki/namespace-pilot-acceptance.md) remains the delivery gate.

## Recommendation and roles

Use a **transactional relational database for the shared server**, with **PostgreSQL as the recommended durable hot store**, **a Redis-compatible cache for derived reads**, and **compressed Parquet archives queried by DuckDB**. Prefer Valkey for the public self-hosted cache recipe because its BSD license is straightforward; qualify the existing Redis route using the same deliberately small command subset. Keep SQLite for compatibility, local development and migration fixtures rather than silently converting existing journals.

These components serve different purposes. A cache miss or outage must not lose acknowledged observations; authoritative writes commit to the database first. Cold history remains accessible through Sentinel's authorized history interface, with tier/coverage and retrieval state visible. No second telemetry exporter, orchestration layer, message broker, custom database engine or archive microservice is proposed.

Seven days is the selected hot-retention target. Older eligible records move to a verified archive; they are not deleted as a retention policy. No automatic archive expiration was selected. Metadata-only collection remains the current content boundary. Initial adoption order is Sentinel, Lily AI, Formuoli, then VSAD; every independently validated alpha checkpoint is to be published.

## Six discovery layers

| Layer | What was inspected | Finding |
| --- | --- | --- |
| 1 · Installed packages | Sentinel package metadata, journal/source code and local binary/formula inventory | Shipped Python runtime has no third-party dependencies and uses SQLite. Redis 8.4.0 and PostgreSQL 18.3/16.10/14.20 binaries are installed on the development host; installation is not a running-service or patch-readiness claim. No DuckDB, Valkey or selected Python clients were found in the inspected interpreter. |
| 2 · Platform / standard library | Python sqlite3 and existing journal transactions; OS files and atomic publication | Preserve SQLite migration/readback and existing cursor semantics. Filesystem primitives can publish bounded immutable artifacts, but do not invent a columnar format. |
| 3 · Installed skills | Existing DRTW and DRTW-implement entries; project archive/performance guidance | No installed local Redis/PostgreSQL skill supplied a Sentinel-ready storage backend. Reuse this project's existing contracts, benchmarks and deployment ownership. |
| 4 · Community registries | PyPI metadata for psycopg, redis, valkey, duckdb and pyarrow; official repository metadata | Maintained clients and a Parquet engine exist. No custom wire client or encoder is justified. Registry presence and stars do not prove security or compatibility. |
| 5 · Established patterns | PostgreSQL partitioning/RLS; cache-aside with versioned keys; Parquet predicate pruning; verified archive publication | Adapt existing components and standard patterns, with Sentinel-specific identity/replay/freshness guards. |
| 6 · Custom code | Only domain glue after the above | A narrow storage interface, archive manifest/catalog, scoped query planner and verification receipts are application responsibilities. Do not invent storage, compression, distributed locks or arbitrary plugin frameworks. |

Installed versions are dated inventory, not recommended security pins. The initial PostgreSQL compatibility branch should be 18; select its reviewed supported patch and dependency lock before launch. Do not reuse an unrelated running database or cache merely because a binary exists.

## Candidate comparison

All seven candidates below are compared **as the primary durable shared-server store**. That is why DuckDB and Redis rank below their fit for archive querying and caching respectively.

| Candidate | Benefits | Costs / limits | Disposition |
| --- | --- | --- | --- |
| PostgreSQL | Transactions, durable registries and history, relational constraints, namespace-scoped access, partition lifecycle | Additional service/driver and operational backup; partition keys constrain uniqueness design | Recommended shared-server primary |
| SQLite WAL | Existing implementation, tiny footprint, simple local backup and migration | Single-writer behavior; WAL requires same-host shared memory; remote access boundary belongs to the server | Retain local/legacy path and benchmark baseline |
| TimescaleDB | PostgreSQL ecosystem plus time-series chunk/columnstore lifecycle | Extension/version/license surface; documented transparent object tier is a Tiger Cloud feature, not a free self-hosted assumption | Defer until measured time-series maintenance cost justifies it |
| ClickHouse | Columnar telemetry analytics and TTL movement between storage volumes | Another transaction/identity model and heavier operational surface for this initial workload | Reconsider for sustained analytical scale, not the registry baseline |
| DuckDB | Embedded analytical scans and direct compressed Parquet access | In-process writer model is not the intended multi-client transactional authority | Use as bounded cold-query engine, not primary registry |
| Redis | Installed cache option, TTL/eviction and broad client ecosystem | In-memory primary dataset and persistence tradeoffs do not meet the proposed archive/query role by themselves | Qualified cache option; reject as sole history authority |
| Valkey | BSD-licensed in-memory cache with eviction/persistence options | Separate cache service/client qualification; also not a complete archival database | Preferred distributable cache recipe; reject as sole history authority |

### DRTW weights and provisional top three

Weights are security 0.30, adoption 0.25, compatibility 0.25, maintenance 0.15 and bundle 0.05. **No candidate has undergone an exact-version advisory/dependency audit in this review. Security stays unknown; it is neither a zero nor a clean-audit score.** Each interval below adds the unassessed 0.30 to the evidence-backed partial subtotal. Intervals overlap, so the provisional order is not a security-certified final ranking.

Adoption proxy = `min(1, log10(repository stars + 1) / 5)` from official repository metadata on the review date. It measures public interest, not production adoption; mirror popularity understates some projects. Maintenance proxy = 1 for unarchived repositories with observed same-day pushes, not a claim about issue responsiveness. Compatibility and footprint scores are explicit reviewer judgments for the shared transactional role, not benchmark results. C and B range from 0 to 1.

| Candidate | Stars | Adoption proxy | Compatibility judgment | Maintenance proxy | Footprint fit | Weighted subtotal | Total interval; security unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [postgres/postgres](https://github.com/postgres/postgres) | 23,009 | 0.872 | 0.98 | 1 | 0.40 | 0.633 | 0.633–0.933 |
| [sqlite/sqlite](https://github.com/sqlite/sqlite) | 11,197 | 0.810 | 0.82 | 1 | 1.00 | 0.607 | 0.607–0.907 |
| [timescale/timescaledb](https://github.com/timescale/timescaledb) | 23,911 | 0.876 | 0.85 | 1 | 0.25 | 0.594 | 0.594–0.894 |
| [ClickHouse/ClickHouse](https://github.com/ClickHouse/ClickHouse) | 51,253 | 0.942 | 0.48 | 1 | 0.20 | 0.515 | 0.515–0.815 |
| [duckdb/duckdb](https://github.com/duckdb/duckdb) | 43,511 | 0.928 | 0.35 | 1 | 0.60 | 0.499 | 0.499–0.799 |
| [redis/redis](https://github.com/redis/redis) | 77,808 | 0.978 | 0.20 | 1 | 0.60 | 0.475 | 0.475–0.775 |
| [valkey-io/valkey](https://github.com/valkey-io/valkey) | 27,933 | 0.889 | 0.20 | 1 | 0.60 | 0.452 | 0.452–0.752 |

Provisional top three: **PostgreSQL**, **SQLite**, **TimescaleDB**. PostgreSQL's compatibility judgment is highest for the requested shared/multi-user direction; SQLite minimizes footprint but needs more application-level concurrency/isolation work; TimescaleDB adds useful time-series machinery with an extension and licensing burden. This recommendation remains conditional on exact-version audit, migration correctness and the fixed workload.

## Database and cache contract

Use typed identity, epoch, committed cursor, source time, receipt time, admission and schema fields. Keep variable allowlisted domain details separate from indexed columns; avoid an unbounded JSON blob as the entire data model. Start from the existing Store/query contract, extract only the interface needed by SQLite and PostgreSQL, and preserve legacy APIs. A migration must not renumber records or reinterpret prior clock-admission evidence.

Evaluate time partitions for retention management and namespace/cursor indexes for investigation. PostgreSQL requires partition columns in partitioned unique constraints. Therefore cross-partition deduplication needs an explicit durable identity strategy, including retransmission after archival; adding a date to a key must not quietly weaken existing dedupe. A cursor published to readers must represent committed data, not merely the largest sequence allocated by a still-uncommitted transaction. Keep registry, binding epochs, archive catalog and latest-state/checkpoint anchors available independently of hot raw-row retention.

Use an application role without owner/superuser/BYPASSRLS powers; assess row security as defense in depth alongside application authorization. Transaction-local namespace context must be reset correctly in pooled connections. Apply equivalent permissions to archives; PostgreSQL policies cannot automatically protect external Parquet files.

Cache only derived snapshots, bounded query results and immutable archive metadata. Keys include schema, namespace, binding/config epoch, committed revision, filter/page identity and authorization scope where output differs. Check current authorization before every hit. Facts and original source timestamps may be cached; recompute freshness at read time. A cache hit must never refresh an old capture or turn missing evidence into current evidence.

Use a bounded memory policy and short cache TTL as a fallback, with revision-based invalidation after commit. Cache TTL is unrelated to the seven-day hot window. Isolate Sentinel keys/credentials and use a deliberately small common command subset; qualify both selected clients and cache versions. Redis 8.4 cannot be assumed to support features introduced by later docs. Cache failure bypasses to bounded database reads, never to invented data or lost writes. Avoid a new Redis queue/pubsub dependency for authoritative delivery.

## Archive contract: still accessible after seven days

1. Select a **committed, namespace-bound range** older than the seven-day receipt-time cutoff. Source event time stays separate so delayed events do not disappear immediately on arrival. Record the cutoff and clock policy; wall-clock regression cannot accelerate eviction.
2. Export immutable compressed Parquet using existing tooling. Preserve full normalized records, cursor/epoch/identity, original timestamps and admission. Co-locate bounded replay anchors/config epochs needed to interpret the range. Do not replace detailed evidence with rollups.
3. Verify row counts, exact IDs/ranges, schema, content checksum and representative/full deterministic query parity before publishing a manifest. Store a versioned catalog entry with object checksum, size, namespace, receipt/time/cursor bounds and verification status.
4. Atomically publish the durable manifest/catalog. Only then evict verified hot rows in bounded transactions or detach an eligible verified partition. A crash before/after publication must be resumable and idempotent; no delete-first transfer.
5. Merge hot/cold reads through one scoped planner with a pinned catalog generation and committed high-water mark. Page across the boundary without skips or duplicate results. Missing/corrupt/unavailable archive objects produce explicit incomplete/unavailable coverage, never an apparently complete empty history.

Seven days is the eligibility boundary, not permission to discard records when archival fails. Record archive lag and disk pressure. Partition batching may retain eligible data longer until verified transfer; expose that lag rather than claim an exact eviction instant. No cold purge is selected. Capacity alerts and an explicit operator policy are required as archives grow.

Initial cold storage can be a project-owned local archive directory with compressed, less-indexed files and bounded DuckDB readers. That reduces hot database/index pressure but is not a claim of cheaper physical media. An existing approved object store can later hold those same objects. Select a storage class supporting the required direct query/range reads; deep archival classes requiring a restore job do not meet transparent access without an explicit restore UX and SLA. No new cloud account, bucket purchase, credentials or storage charge is authorized by this recommendation.

Archive access accepts bounded typed filters, never browser-supplied SQL, arbitrary paths or object URLs. Pin allowed catalog roots/objects, enforce namespace authorization, bound memory/threads/scan bytes/results/time, and disable unnecessary external access and extension auto-install. Follow DuckDB's security guidance; its SQL/file interface is not an authorization boundary.

## Workload and qualification

The agreed roster is 256 declared agents, 64 active agents and eight viewers across eight projects. At an **illustrative, not yet accepted** five-second sample cadence, 64 agents produce 12.8 agent-samples/second, 1,105,920/day and 7,741,440/week. These are samples, not stored rows: the current normalizer can emit several rows per sample. If nine rows/sample applied, that alone would be 69,672,960 rows/week before hook/source events, idle agents, indexes or protocol overhead. Measure actual normalized row and byte amplification; do not estimate storage from agent count alone.

Fix the workload before tuning: current/replay reads, rapid namespace switching, eight viewers, steady and burst intake, repeated IDs, late/future/regressing timestamps, cold-only and mixed-tier ranges, interrupted archive publication, Redis outage, cache stampede, privilege revocation and PostgreSQL recovery. Record p50/p95 latency, normalized writes, accepted/lost/rejected records, CPU/RSS, disk/WAL growth, cache hits/misses, archive compression/lag, scanned bytes and result parity. Set budgets from the pilot hardware and operator journey before calling an improvement accepted. No throughput, compression ratio or cost saving has been measured here.

The existing fixed-metric autoresearch workflow is an option once a concrete numeric target and evaluation fixture are selected; it has not been invoked or launched by this design review.

## Dependencies, licensing and rollout

PyPI metadata on the review date: psycopg 3.3.9 (Python ≥3.10), redis 8.2.0, valkey 6.2.0, DuckDB 2.0.1 and PyArrow 26.0.1 (the latter four require Python ≥3.11). These are discovery candidates, not install pins. Psycopg's Python wheel is about 219 KB, redis's about 733 KB and valkey's about 261 KB; DuckDB/PyArrow wheels are platform-dependent tens of MB. Transitive/native library and server costs are additional. Prefer DuckDB's Parquet support before adding both DuckDB and PyArrow without a demonstrated need.

Redis 8 offers a choice of RSALv2, SSPLv1 or AGPLv3; it is not the historical BSD licensing assumption. Valkey is BSD. Keep the library's Apache-2.0 license distinct from the service/client licenses, and review distribution obligations for exact selected components. This is a dependency-design check, not legal advice or an audited bill of materials.

Proposed packaging keeps the current SQLite installation usable and adds an explicit shared-server dependency extra with locked qualified versions. The shared profile must state its database/cache/archive prerequisites plainly; it cannot retain an unconditional zero-runtime-dependency claim for that profile. Preserve one exporter per source namespace and existing checkpoints. Back up and validate the original SQLite journal before a reviewed migration; compare IDs, counts, snapshots, history and source epochs; rollback reads the preserved original until new writes have a reviewed reconciliation plan.

Implement the storage abstraction and identities in 0.8.0a0; introduce the selected shared backend/cache within the shared-server increments; qualify archival and measured resource behavior by 0.8.4a0; complete adopted-pilot and installed-artifact checks for 0.8.5a0. Do not defer identity/dedupe/archive design until deleting hot data. Publish only when each checkpoint passes.

## Primary references

- [PostgreSQL 18 partitioning](https://www.postgresql.org/docs/18/ddl-partitioning.html): pruning, lifecycle and uniqueness constraints.
- [PostgreSQL 18 row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html): policy behavior and bypass limits.
- [SQLite WAL](https://www.sqlite.org/wal.html) and [appropriate uses](https://www.sqlite.org/whentouse.html): local concurrency and deployment boundaries.
- [Redis eviction](https://redis.io/docs/latest/develop/reference/eviction/) and [persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): bounded cache and durability distinctions.
- [Redis licenses](https://redis.io/legal/licenses/), [Valkey introduction](https://valkey.io/topics/introduction/) and [Valkey eviction](https://valkey.io/topics/lru-cache/): cache capability and licensing basis.
- [DuckDB Parquet](https://duckdb.org/docs/2.0/data/parquet/overview), [concurrency](https://duckdb.org/docs/stable/connect/concurrency) and [security](https://duckdb.org/docs/2.0/operations_manual/securing_duckdb/overview): bounded embedded archive reads, supported formats and access restrictions.
- [Tiger Data tiered storage](https://www.tigerdata.com/docs/learn/data-lifecycle/storage/about-storage-tiers) and [edition comparison](https://www.tigerdata.com/docs/get-started/choose-your-path/timescaledb-editions): distinguish self-hosted features from cloud tiering.
- [ClickHouse TTL](https://clickhouse.com/docs/guides/developer/ttl): movement/expiry behavior and asynchronous merge timing.
- [Psycopg](https://pypi.org/project/psycopg/), [redis](https://pypi.org/project/redis/), [valkey](https://pypi.org/project/valkey/), [DuckDB](https://pypi.org/project/duckdb/) and [PyArrow](https://pypi.org/project/pyarrow/): current package metadata.

Exact-version advisory review, provider costs, representative performance, archive corruption/recovery and cross-version installed-package acceptance remain open. The repository/wiki is the canonical project research location; no shared user-skill files were changed.
