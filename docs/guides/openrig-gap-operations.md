# Operating the optional OpenRig gap integrations

This guide describes the **published 0.8.1a0 alpha**. The commands are
templates for a reviewed checkout and project-owned configuration; no example
activates a service during package installation. Preserve the existing lifecycle
owner, exact source identity, checkpoints and journals when adopting a domain.
The [release guide](release-0.8.1a0.md) records package verification and publication;
consumer configuration and live qualification remain separate.

## Select evidence explicitly

Start with the existing receiver configuration, native evidence configuration
and exact exporter checkpoint. They remain separate documents. Optional
receiver `--evidence-config` selects independent GitHub/desktop sources; exporter
`--evidence-config` selects native rig evidence. Do not interchange them.

| Optional selection | Meaning and source contract |
| --- | --- |
| `--task-config` | Exact project/namespace/exporter instance/rig plus approved queue roots; [task design](../design/task-evidence.md) |
| `--fleet-config` | Exact project/namespace/instance/rig, bounded graph and admitted catalog IDs; [fleet design](../design/fleet-evidence.md) |
| `--metric-details` | Preserve histogram sum/buckets and failure dimensions as source-global metadata |
| `--recovery-config` and `--recovery-interval` | Exact UNH project, source files, services/declaration hashes and TTL; [retention design](../design/recovery-retention.md); interval 5–600 seconds, default 30 |
| `--evidence-config` / `--hook-dir` on the receiver | Independent source selection and an already initialized hook directory; neither creates a publisher |

For a single-project receiver, an owned lifecycle declaration can select these
features with the existing `serve` command. Remove flags for unconfigured domains:

```bash
sentinel-openrig serve \
  --config /reviewed/project/config.json \
  --db /reviewed/project/journal.sqlite3 \
  --task-config /reviewed/project/tasks.json \
  --fleet-config /reviewed/project/fleet.json \
  --metric-details \
  --recovery-config /reviewed/project/recovery.json \
  --recovery-interval 30
```

The receiver stays on loopback. Config validation does not discover a rig or
establish native ownership. Recovery collection is a bounded job on the existing
source coordinator, not another scheduler or a manager-control connection.
Changing an optional domain's binding on a retained journal is refused.

For shared mode, use registry **1.1.0** and keep two through eight explicit
entries. Each entry retains `id`, `display_name` and inline `config`, and may
include inline `evidence_config`, `task_config`, `fleet_config`, `recovery_config`,
`metric_details`, `hook_directory`, `recovery_interval`, `archive_directory` and
`archive_interval`. These are explicit selections, not file discovery. The
[closed schema](../../contracts/namespace-registry-v1.1.schema.json) defines them;
registry 1.0 remains supported without these additions.

```bash
sentinel-openrig serve-namespaces \
  --registry /reviewed/shared/registry.json \
  --data-dir /reviewed/shared/journals
```

## Keep one exporter and its existing cadence

The task and fleet passes run in the existing native wrapper's seat-sampling
cadence, after the original exporter transaction and pending replay. They require
matching single-rig logs configuration and an established checkpoint. Task
collection also requires a private cursor sidecar; `--task-config` and
`--task-state` must be supplied together. Its cursor advances only after an
accepted delivery receipt.

From the reviewed source checkout, the credential entry point can carry the
optional domain flags through to that wrapper:

```bash
node exporter/credential-transport.mjs \
  --credentials /reviewed/private/credentials.json -- \
  --upstream /reviewed/exporter/telemetry-otlp.mjs \
  --evidence-config /reviewed/project/native.json \
  --task-config /reviewed/project/tasks.json \
  --task-state /reviewed/private/task-cursors.json \
  --fleet-config /reviewed/project/fleet.json \
  --source "$REVIEWED_SOURCE_ORIGIN" --rig "$REVIEWED_RIG_ID" \
  --endpoint "$REVIEWED_LOGS_URL" --namespace "$REVIEWED_NAMESPACE" \
  --checkpoint /reviewed/private/exporter.json \
  --signals logs,metrics --pseudonymize-seats --seat-poll-ms 5000
```

The `REVIEWED_*` variables must be set to the actual approved source/scope and
matching exporter-compatible destination. Use Node.js 22/24. The credential
configuration holds environment/file references, not secret values. Private
files require the documented ownership/mode checks. Source credentials are
restricted to the exact source API origin and destination credentials to exact
derived OTLP URLs. No header setting makes daemon-wide queue data confidential
to a project.

With no credentials needed, the existing packaged
`python -m atlas_sentinel.tools.native_exporter --node /reviewed/node`
entry point accepts the same wrapper/domain flags. Do not start a second
exporter to collect optional domains. Domain failures preserve upstream
checkpoint custody and remain unavailable; they do not create successful work.

For a changed endpoint or source scope, follow the explicit
[checkpoint prepare/commit procedure](exporter-transitions.md#recoverable-offline-checkpoint-changes)
with stopped writers and matching receiver-history custody. The helper preserves
the original and writes a new checkpoint path. Exact-target diagnosis uses:

```bash
python -m atlas_sentinel.tools.openrig_diagnostics \
  --source "$REVIEWED_SOURCE_ORIGIN" --token-env OPENRIG_COLLECTOR_TOKEN
```

Omit `--token-env` only when the reviewed source requires no bearer. WARN/SKIP
remains incomplete evidence. This does not modify or rely on the native
`doctor` target-selection path.

## Read, replay and access scope

Single-project reads use `/api/v4/RESOURCE`; shared reads use
`/api/v4/namespaces/ID/RESOURCE`:

| Resource | Read/replay behavior |
| --- | --- |
| `tasks`, `fleet`, `recovery` | Current snapshot; optional `at` uses that domain's independent revision |
| `task-history`, `fleet-history`, `recovery-history` | Bounded `after`/`limit` pages; limit 1–100 |
| `metric-details` | Optional source-global detail history with `after`/`limit` |
| `archive` | Current archive status when the explicit archive store is selected |

Shared v2 intake and v3 evidence/hooks now match their configured source scope;
v2/v3 streams are bounded sustained invalidations. The legacy v1 event snapshot
is unchanged. The UI and local stdio MCP expose configured task/fleet/recovery
views, with replay and unavailable states kept separate. These domain revisions
are not ordinary journal sequence numbers.

The optional [gateway](authenticated-gateway.md) requires the `remote` extra.
The [remote MCP server](remote-mcp.md) requires `remote,mcp`. Configure exact
provider/subject admission, direct/team namespace grants and reviewed TLS binds
before invoking `sentinel-gateway` or `sentinel-remote-mcp` through their service
owner. Browser sessions, producer tokens and OAuth access tokens are distinct.
OpenRig operator credentials do not become Sentinel reader credentials.

Project-only remote views remove unbound queue/native/global data. Raw fleet,
finite rig history, ordinary metrics/logs and histogram details need a separate
daemon-wide grant through the gateway; remote MCP stays on its restricted tool
set even for daemon-granted subjects. Native links are current-identity
navigation, not execution or acceptance readback.

## Archive selection

Install the optional `archive` extra in the reviewed environment. The archive
CLI requires `--offline` for every command: stop the selected receiver,
exporter and maintenance writer using their existing owner controls first.
The flag records that precondition; it does not stop anything.

Preserve the exact optional domain flags used by the source receiver on every
archive invocation, including `--fleet-config`, `--task-config`,
`--evidence-config`, `--recovery-config`, its interval and `--metric-details`.
The concise example below shows an ordinary-observation-only journal:

```bash
sentinel-archive migrate --offline \
  --config /reviewed/project/config.json \
  --source /reviewed/project/journal.sqlite3 \
  --destination /reviewed/project/archive-store
sentinel-archive status --offline \
  --config /reviewed/project/config.json \
  --directory /reviewed/project/archive-store
sentinel-archive archive-once --offline \
  --config /reviewed/project/config.json \
  --directory /reviewed/project/archive-store
sentinel-archive history --offline \
  --config /reviewed/project/config.json \
  --directory /reviewed/project/archive-store --after 0 --limit 100
```

The destination must be new; migration keeps the original source. The new hot
journal is `archive-store/journal.sqlite3`. History returns a high watermark;
reuse it with `--through` and the returned cursor for stable subsequent pages.
Archive objects are verified before eviction, and missing/corrupt/over-budget
cold data fails explicitly instead of appearing as empty history.

After verifying the new store and changing its owned lifecycle declaration,
select it explicitly:

```bash
sentinel-openrig serve \
  --config /reviewed/project/config.json \
  --db /reviewed/project/archive-store/journal.sqlite3 \
  --archive-directory /reviewed/project/archive-store \
  --archive-interval 60
```

`--db` must match the archive directory's `journal.sqlite3`. The optional
`--archive-interval` is 5–600 seconds and registers maintenance on the existing
coordinator; omitting it starts no archive maintenance. Shared registry entries
select `archive_directory` and optionally `archive_interval` under the same
rules. Preserve the other domain selections when resuming either mode.

Only ordinary observation rows older than seven receipt days move tiers.
Task/fleet/recovery/native/independent evidence and configuration anchors remain
hot. There is no automatic cold deletion. Backups need the entire archive store,
and rollback after new writes requires reconciliation. See the
[archive contract and limits](tiered-archive.md) before adoption.

## Verify an adopted monitor at each material checkpoint

When a project already operates a live implementation monitor, refresh its
authoritative inputs after material implementation, topology, integration,
verification or documentation changes. Regenerate and validate its model,
compare the actually served output with that result, then check that topology,
ownership and state labels match the current source evidence. Record input
identities/freshness, validation, served comparison, stale/unavailable sources
and remaining blockers before publishing the corresponding project update.

Identical generated and served bytes establish transport parity only. They do
not show that the inputs are current or that a declared/prepared/materialized
seat is running, identity-verified or working. Deployment and a verified live
journey need their own evidence. An isolated synthetic browser fixture validates
that fixture; it does not establish a live monitor adoption or authorize a
service launch.
