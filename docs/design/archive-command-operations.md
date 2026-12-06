# Explicit offline archive commands — unreleased

`sentinel-archive` provides four bounded operations over the existing
[local tiered archive](../guides/tiered-archive.md): `migrate`, `status`,
`archive-once`, and `history`. Its Python entry point is
`atlas_sentinel.tools.archive_cli:main`; a source checkout can use
`python tools/archive_cli.py`. Package mapping and release publication are
integration steps. This implementation does not establish consumer adoption.

Every command requires an explicit receiver `--config`, source/destination or
archive directory, and `--offline`. The acknowledgment means the operator has
stopped the selected receiver, exporter, and any archive coordinator under the
project's existing custody. The command neither verifies process ownership nor
stops or starts anything. Even `status` and `history` use this offline interface:
opening the configured store can initialize retained-domain metadata. No service
registration, installation, network listener, polling, or restart occurs.

## Configuration continuity

Use the exact active receiver configuration and repeat every optional selection
from that receiver: `--evidence-config`, `--task-config`, `--recovery-config`,
`--recovery-interval`, `--fleet-config`, and `--metric-details`, as applicable.
The commands validate project bindings and task/fleet namespace bindings before
opening a store. Recovery intervals must be 5–600 seconds and require a recovery
configuration; the existing default is 30 seconds. Preserving an interval here
does not schedule collection. No archive scheduling option is accepted.

Configuration is never guessed from a project directory, environment, live
process, or nearby journal. These flags preserve explicit selections; the CLI
does not reconstruct missing optional configuration files. It cannot prove that
an operator supplied all historical source selections. Changing those selections
may produce their existing domain-specific configuration transitions, so this is
not a binding migration command. Use the reviewed receiver invocation as the
configuration record. The archive engine continues to enforce its active receiver
configuration digest and blocks unsupported binding changes.

Configuration files must be regular JSON files of at most 512 KiB, with unique
keys and finite JSON constants. Symlink files, symlink parent directories,
parent-traversal paths, and special files are refused. This prevents config
reads from hanging on a named pipe or silently following another location.

## Migration and maintenance

After the project-owned processes are stopped, select a **new, nonexistent**
destination. For a receiver with no optional evidence selections:

```sh
sentinel-archive migrate --offline \
  --config /reviewed/project/sentinel.json \
  --source /reviewed/project/journal.sqlite3 \
  --destination /reviewed/project/archive-store

sentinel-archive status --offline \
  --config /reviewed/project/sentinel.json \
  --directory /reviewed/project/archive-store

sentinel-archive archive-once --offline \
  --config /reviewed/project/sentinel.json \
  --directory /reviewed/project/archive-store
```

For a configured receiver, append its corresponding selections to **each**
command, for example:

```sh
--evidence-config /reviewed/project/evidence.json \
--task-config /reviewed/project/tasks.json \
--recovery-config /reviewed/project/recovery.json --recovery-interval 45 \
--fleet-config /reviewed/project/fleet.json --metric-details
```

Migration delegates copy, verification, publication, source locking, and staging
recovery to `tiered_archive.migrate`. The original SQLite journal is retained;
the command never converts it in place or overwrites an existing destination.
Repeating an interrupted migration uses the engine's exact source/configuration
ownership checks. A successful migration prints the destination's archive status.
The receiver is not switched to it automatically. Keep both the new journal and
the complete archive directory in backups. Once new writes have been accepted,
rollback to the old journal requires reconciliation.

`archive-once` runs one bounded engine batch, currently at most 10,000 eligible
raw observation rows. Receipt age uses the actual local clock and the engine's
seven-day retention rule. There is no `--now`, retention override, force-delete,
purge, vacuum, arbitrary SQL, URL, or custom resource-limit option. Backlog remains
visible as `eligible_hot_rows`. Other evidence domains stay in the hot journal;
this command does not apply seven-day deletion to task, recovery, fleet, metric
detail, independent source, or configuration records.

## History and exit behavior

```sh
sentinel-archive history --offline \
  --config /reviewed/project/sentinel.json \
  --directory /reviewed/project/archive-store \
  --after 0 --limit 100
```

For the next page, use the prior `next_cursor` as `--after` and the first page's
`high_watermark` as `--through`. Limits are 1–500. Optional `--kind metric`,
`--kind log`, and exact `--node` filters use the engine's typed query. Project and
namespace come exclusively from the validated receiver configuration. This scope
does not establish exclusive project ownership of upstream daemon-wide rows.

Successful stdout is exactly one JSON object in the existing
[archive status](../../contracts/archive-status.schema.json) or
[archive history](../../contracts/archive-history.schema.json) format.
Status is catalog metadata, not fresh cold-object health verification. History
verifies the selected cold objects and fails rather than emitting partial or
empty success when they are unavailable.

| Exit | Meaning |
| --- | --- |
| 0 | Command completed; inspect status for remaining backlog. |
| 2 | Usage, configuration, query, or archive request was rejected. |
| 3 | Required support or archive data is unavailable; no successful data is printed. |
| 4 | A maintenance clock regression requires attention; status is printed and no new archival batch advances. |

Operational failures print a fixed JSON reason to stderr without underlying file
paths, configuration values, or exception contents. Usage errors use argparse's
standard help diagnostics. After a failed operation, preserve the original and
engine-owned staging for inspection or exact retry; a nonzero exit does not mean
all intermediate destination work was undone.

## Qualification

`tests/test_archive_cli.py` verifies required acknowledgment/configuration,
bounded and typed queries, optional selection forwarding, cross-project refusal,
configuration links/FIFOs, clock-regression reporting, and failure output. Real
DuckDB/Parquet tests migrate synthetic journals, compare the unchanged original,
read pages spanning hot and cold data, archive a later eligible batch, refuse
overwrite, and reject a corrupted object without partial output. Integrated
qualification also compares every optional domain's retained metadata before and
after all four commands; those tests require the corresponding domains to be
integrated. No consumer journal,
live source, service declaration, or deployment is used by these tests.
