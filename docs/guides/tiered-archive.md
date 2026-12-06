# Opt-in local tiered observation archive — 0.8.1a0 candidate

The local archive adapter moves normalized observation rows older than seven
receipt days from a newly migrated SQLite journal to compressed Parquet. It
verifies every exported row and representative replay queries, publishes a
durable manifest/catalog, and then deletes those raw rows from the new hot
journal. History remains readable across both tiers. This is implemented source
with fixture qualification in the **unpublished 0.8.1a0 candidate**; no consumer
journal has been migrated or archive schedule activated. See the
[candidate release record](release-0.8.1a0.md) for combined verification.

This bounded local slice follows the
[tiered-storage DRTW](../research/DRTW-tiered-storage.md). PostgreSQL and Valkey
remain separate, unqualified backend work. No database/cache service, bucket,
cloud storage, background worker or second exporter is started here.

## What stays compatible

`ArchiveStore` subclasses the existing `Store`; it keeps its snapshot, native
evidence, roster, status, coverage and binding-state calculations. A read pins a
SQLite transaction and catalog generation, verifies the needed cold objects,
then recreates the original raw-row query context in bounded memory. Existing
queries and receipt-clock admission run against that context. Cold rows retain
their original sequence, identity, receipt, source timestamp and normalized JSON.
There is no record renumbering, clock reinterpretation or rollup replacement.

Configuration epochs, replay winner/receipt anchors, compact dedupe identities,
native samples, independent source revisions, task evidence, metric details and recovery observations
stay in SQLite. **Only normalized observation raw rows are archived.** There is
no seven-day policy for those other domains. Full backup/restore requires the
journal and its whole archive directory; Parquet objects alone do not contain
the receiver configuration history.

The migrated journal has internal projection version `1001`. A legacy `Store`
refuses to open it, avoiding an apparently complete view that omits cold rows.
The original journal is never converted in place and remains the rollback source.
Rollback after new writes requires a separate reconciliation plan; copying the
old database over the new one would discard acknowledged writes.

Existing configuration epochs replay unchanged. New binding changes require an
archive-aware migration planner: the legacy planner derives its boundary from
hot raw rows and is unsuitable after eviction. Durable database triggers refuse
those legacy configuration commits, including on an already epoch-migrated
source. This helper does not implement a new binding transition workflow.

## Explicit use and integration seam

This module requires the optional, exactly qualified `duckdb==2.0.1` library when
exporting or reading Parquet. It uses DuckDB's Zstandard Parquet writer and reader;
PyArrow is unnecessary. The base SQLite installation does not import DuckDB.
Install the `archive` extra only in the reviewed environment. The
`sentinel-archive` CLI provides explicit offline `migrate`, `status`,
`archive-once` and `history` operations. Every invocation requires `--offline`
and the exact receiver/domain selections. The flag acknowledges stopped
writers; it does not stop a process. See the
[command examples](openrig-gap-operations.md#archive-selection).

Only after the source receiver/exporter are stopped under their reviewed custody,
an operator can call the helper against a **new, nonexistent destination**:

```python
from pathlib import Path
from atlas_sentinel.tools.sentinel import load_config
from atlas_sentinel.tools.tiered_archive import migrate, ArchiveStore, HistoryQuery

config = load_config(Path("/reviewed/project/config.json"))
store = migrate(
    Path("/reviewed/project/journal.sqlite3"),
    Path("/reviewed/project/archive-store"),
    config,
    offline=True,
)

# The explicitly selected receiver factory opens this directory.
store = ArchiveStore(Path("/reviewed/project/archive-store"), config)
page = store.query_history(HistoryQuery(
    project_id=config["project_id"], namespace=config["namespace"], limit=100,
))
next_page = store.query_history(HistoryQuery(
    project_id=config["project_id"], namespace=config["namespace"],
    after=page["next_cursor"], through=page["high_watermark"], limit=100,
))
```

`offline=True` records the caller's explicit custody assertion; it does not stop
a process or establish that a service declaration permits a transition. The
migration holds an empty SQLite writer-lock transaction, copies through a second
read-only connection, and checks source main/WAL hashes before publishing the
destination. The writer-lock transaction always rolls back; no source data is
committed. SQLite may
create its ordinary empty WAL/shared-memory sidecars during a read. Original
data and configuration remain unchanged.

`migrate` and `ArchiveStore` accept `evidence_config`, `task_config`,
`fleet_config`, `metric_details`, `recovery_config` and `recovery_interval` selections for the
corresponding existing Store interfaces. Construction does not start observers.
Ingestion is inherited, including its `tasks`, `fleet` and `details` keyword arguments.
Native/task/fleet/detail writes remain in the original transaction; the archive dedupe
trigger applies only to ordinary observations.

The receiver selects this factory with `serve --archive-directory DIRECTORY`
and a matching `--db DIRECTORY/journal.sqlite3`. Registry 1.1 entries may select
an explicit `archive_directory`. Both require an already migrated store;
startup does not run conversion. Current status is available at
`/api/v4/archive` or its shared namespace route. Optional
`--archive-interval`/registry `archive_interval`, an integer from 5 to 600 seconds,
registers maintenance on the existing coordinator. Omitting it leaves
maintenance disabled. Keep project/namespace authorization and the other domain
selections unchanged.
An exporter namespace can still contain daemon-wide upstream rows; a scoped
query does not turn those rows into exclusively project-owned evidence.
`archive_once()` is an explicit, bounded maintenance operation. The CLI executes
it once while offline; the receiver invokes it only if the maintenance interval
is explicitly selected.
It moves at most 10,000 eligible rows per call. `archive_status()` reports the
remaining eligible hot rows; a backlog must be reported as archive lag.

## Publication, eviction and recovery

```mermaid
flowchart LR
  A[Committed hot rows] --> B[ZSTD Parquet]
  B --> C[Full row and replay checks]
  C --> D[Durable object and manifest]
  D --> E[Committed catalog generation]
  E --> F[Verified eviction transaction]
  E --> G[Scoped hot and cold reads]
  F --> G
```

The cutoff is the maintenance receipt clock minus seven days. A row exactly at
the cutoff stays hot. Delayed source timestamps do not accelerate archival.
After a successful archival clock is recorded, an earlier clock cannot publish
a new batch. A previously published batch can finish its original verified
eviction after interruption.

Each object is content addressed with SHA-256. Its closed, versioned
[manifest](../../contracts/archive-manifest.schema.json) binds dataset, project,
namespace, catalog generation, cursor range, numeric receipt-time bounds,
checksum, byte count, row count and full canonical content digest. Verification
compares every row before and after Parquet export and replays cursor zero,
the first and last exported cursor, and the committed high watermark. Tests also
compare every cursor of the fixture, current/native snapshots and binding state.

Publication syncs object and manifest before the SQLite catalog commit. Eviction
is a separate transaction which re-verifies the published objects, records
dedupe identities, and removes only exact matching raw rows. A crash before
catalog publication leaves hot rows intact. A crash after publication permits
reads to deduplicate exact hot/cold overlap; the next operation resumes eviction.
Interrupted staging can be resumed by the same migration invocation when its
ownership/source/configuration checks match. A partial staging directory without
a valid ownership record fails closed and requires operator inspection. Existing
destinations are never overwritten. Uncataloged cold objects are retained; there
is no automatic cold purge or expiration.

SQLite reuses freed pages. Logical hot-row eviction reduces active table/index
contents; it does not promise an immediate smaller database file, cheaper media
or a measured compression ratio. No automatic `VACUUM` is run. Protect both
the hot journal and cold files using the same project-owned directory permissions.

## Bounded reads and explicit limitations

`HistoryQuery` accepts only the fixed project and namespace, integer `after`,
optional integer `through`, limit 1–500, optional `metric`/`log` kind and an exact
node token. There is no SQL, path or URL argument. The
[archive history response](../../contracts/archive-history.schema.json) includes
catalog generation, a pinned high watermark, per-page tier counts and retained
range coverage. Reusing `high_watermark` as `through` prevents later appends from
changing that page series. Upstream historical completeness remains `unknown`.

Default bounds are two readers per adapter instance, a five-second cooperative
query budget, one DuckDB thread with a 128 MiB engine memory limit, no spill,
64 MiB compressed and decompressed scan data, 100,000 reconstruction rows,
128 MiB reconstructed SQLite pages, 256 catalog objects, 64 KiB per normalized
record and 2 MiB per history response. DuckDB extension auto-install/autoload
and external access are disabled; only private, verified object copies are
allowlisted. Object symlinks, changed files, checksum/manifest/scope mismatches,
missing files, resource saturation and timeouts fail explicitly. No successful
empty or partial history is substituted for unavailable cold data.

These conservative bounds are a correctness checkpoint, **not the shared-fleet
capacity qualification**. Large journals or growing archives can exceed them;
reconstruction then refuses instead of silently dropping history. Raising a
limit requires measured memory/latency qualification. Snapshot reconstruction
reads cold history and is intentionally more expensive than the legacy indexed
hot-only path. A scalable PostgreSQL hot planner with narrower cold replay
selection remains separate work. The
[status contract](../../contracts/archive-status.schema.json) is catalog metadata,
not a fresh object-health check or proof that maintenance is scheduled.

`tests/test_tiered_archive.py` uses real pinned DuckDB/Parquet and synthetic local
journals. It verifies physical raw-row eviction, original-file preservation,
latest/replay/native/binding parity, binding epochs, noncontiguous hot/cold paging,
dedupe after archival and restart, source changes, exact cutoff and regressing
clocks, interruption before/after publication and eviction, corruption, missing
objects, scope/symlink refusals and query bounds. No live storage adoption is
claimed by these tests.
