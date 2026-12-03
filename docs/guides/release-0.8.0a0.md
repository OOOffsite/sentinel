# 0.8.0a0 alpha upgrade guide

**Release candidate; publication pending.** This guide describes the source
prepared for `0.8.0a0`. It is not yet an installable published pin. The latest
published prerelease is [0.7.0a0](release-0.7.0a0.md); GitHub's latest
non-prerelease remains 0.6.0. Final source, CI, package hashes and registry links
will be recorded in the [publication record](releasing.md#080a0-release-preparation).

This increment brings the existing dashboard to explicit local namespaces,
adds guided project setup and read-only agent integrations, and supplies the
identity and journal operations needed to review binding changes. It remains
alpha software. Package publication does not establish project adoption,
source completeness, production capacity or a running monitor.

## What changes from 0.7.0a0

| Area | Candidate capability | Boundary |
| --- | --- | --- |
| Shared local receiver | Two through eight explicitly registered namespaces, separate journals, strict scoped routes and the existing rich dashboard behind a keyboard-accessible selector | Loopback only; no discovery, remote authentication or automatic conversion of an existing deployment |
| Exporter routing | `/namespaces/<id>/v1/logs` and `/namespaces/<id>/v1/metrics` preserve the pinned exporter's required suffix | One owned exporter/checkpoint per namespace; changing an existing endpoint changes checkpoint identity |
| Guided setup | Plan, apply, doctor and removal commands; optional Textual setup TUI; schema-driven project generator and manifest validation | Reviewed local writes; no agent, receiver or exporter activation |
| Independent hooks | Optional Claude Code lifecycle/tool-category metadata in a bounded project-local buffer | No prompt, transcript, tool body or native Codex hook collection; receipts are not fleet activity |
| MCP and specialist resources | Optional stdio read adapter, seven tools, static prompts/schema resources and an installable specialist suite | Explicit project/namespace and legacy/shared routing; no agent control or remote MCP listener |
| Identity receipts | Private receipt 1.1 with a separate exact-rig mapping sample and complete-response support through 64 nodes | Requires owned producer custody and receiver-history corroboration; no automatic binding or delivery claim |
| Binding migrations | Read-only preview, recoverable offline commit, reconciliation and inverse-epoch rollback | Only bindings change; source identity, roster, title, TTL and namespace stay fixed |
| UNH recovery evidence | Explicit one-shot inspection of selected manager state and recovery receipts | No polling, server/UI registration, journal ingestion or recovery control |

The shared page clears the prior namespace's replay cursor, comparison marks,
filters and pending responses when selection changes. It polls committed
snapshots every five seconds and coverage every ten seconds. Its bounded event
endpoint is not a continuous or lossless stream. Legacy receiver notification
and source behavior remain separate.

Follow [guided setup](guided-setup.md), [project preparation](project-setup.md),
[MCP](mcp.md), [the specialist suite](specialist-suite.md) and
[configuration epochs](../design/configuration-epochs.md) for complete workflows.

## Compatibility contract

| Component | Required or preserved contract |
| --- | --- |
| Python | 3.11 or later; the core receiver has no third-party Python runtime dependency |
| Optional Python extras | `mcp`: MCP 2.3.0 and JSON Schema validation; `tui`: Textual 8.2.8; `project`: JSON Schema validation for full project/fleet/mission preparation |
| OpenRig | Reviewed native source 0.7.21, commit `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`; qualify the actual owned installation |
| Exporter | Commit `1beecce96befec880a93f60b11d83b44d7347620`; Node.js 22/24; supplied separately from the Python package |
| Exporter module SHA-256 | `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7` |
| Observation and receiver configuration | 1.1.0, unchanged |
| Native evidence and combined snapshot | Native 1.0.0; snapshot v2 envelope 2.0.0, unchanged |
| Independent evidence and simulation | Evidence v3 and its separate source configuration retained; simulation 1.0.0 remains separate from observations |
| Namespace registry | 1.0.0; two through eight explicit, unique project/namespace bindings |
| Private identity receipt | New writer emits 1.1.0; historical 1.0.0 keeps its original interpretation |
| Journal migration operation | 1.0.0; additive configuration epochs with a marker that makes older receivers refuse migrated journals |

OpenRig is a required external source for native telemetry, not a Python package
dependency that Sentinel installs or upgrades. The [source coverage reference](../reference/source-coverage.md)
describes the exact pin: `--rig` scopes seat/native inventory, while queue
transitions can remain daemon-wide. A namespace does not establish queue-to-project
attribution. The [integration decision](../INTEGRATION.md) preserves exporter
checkpoint/retry ownership and rejects private-database scraping or a second
agent controller.

The optional [OpenRig web/TUI companions](openrig-companion.md) are separately
reviewed patches for the exact OpenRig base. Installing this wheel does not
patch `rig`, activate a daemon extension or qualify a live companion pair.

## Install the candidate or published artifact

During preparation, use a reviewed source checkout or the exact checked wheel
in a separate environment. From the checkout root:

```bash
python3 -m venv .venv-sentinel
. .venv-sentinel/bin/activate
python -m pip install '.[mcp,tui,project]'
python -m pip check
sentinel-openrig --help
sentinel-project --help
sentinel-mcp --help
```

Use `python -m pip install .` for the core and guided CLI only. Select extras
independently: full manifest validation needs `project`, the setup terminal
interface needs `tui`, and MCP needs `mcp`. None installs OpenRig or starts a
service. Keep the chosen environment available when its interpreter is recorded
in project-local hook commands.

**After publication and hash verification**, the equivalent pinned index install
will be:

```bash
python -m pip install 'sentinel-openrig[mcp,tui,project]==0.8.0a0'
```

That command is conditional on the publication record; a candidate version in a
source file is not proof that PyPI has the artifact. A reviewed core-only wheel
can instead be installed without resolving extras:

```bash
python -m pip install --no-index --no-deps \
  /path/to/sentinel_openrig-0.8.0a0-py3-none-any.whl
```

## Choose the upgrade path

### Existing receiver, unchanged bindings

Keep the current configuration, journal, namespace, exporter checkpoint and
checkpoint-bound flags. **A package upgrade alone does not require a binding
migration.** Prepare and verify the new environment first; the project/service
owner then handles its normal controlled switch and rollback. An already running
receiver continues using its loaded code and pinned assets until that switch.
Preserve explicitly stopped services. See [coordinated upgrades](operations.md).

Do not run `init` over a custom installation, reset a journal, edit `meta.config`,
or delete a checkpoint to make the upgrade succeed. A released version and a
working status route do not prove coherent UI delivery or new observations.

#### Direct upgrade from 0.6.0

The normal 0.6.0-to-0.8.0a0 path keeps the original 1.1.0 configuration and
journal. No intermediate 0.7 installation or binding migration is required by
the journal contract. The [0.6.0 baseline](release-0.6.0.md) already uses the
version-1 projection/admission tables and whole-configuration digest guard.
The candidate recognizes that unmigrated format and retains raw observations,
cursors, replay, native anchors and the existing future-clock admission rule.
The [epoch compatibility checks](../design/configuration-epochs.md#recovery-and-compatibility)
cover retained history and legacy-format guards; they do not establish adoption
by any particular running 0.6.0 deployment. Exact final-artifact qualification
and a consumer's consistent-journal-copy comparison remain release/rollout checks.

Separate the changes that an existing installation may need:

| Change | Owner and effect |
| --- | --- |
| Portable skills, prompts or MCP fragment | Resource/profile owner reviews local instruction files; does not upgrade a receiver, exporter or journal |
| Installed package and Sentinel exporter wrapper, if used | Service owner selects the checked environment and module paths; the external upstream exporter stays at its exact pin |
| Materialized config and runtime declaration | Existing owner preserves custom configuration, service dependencies and checkpoint-bound arguments; no initializer takeover |
| Changed exported-ID bindings | Separate offline epoch plan; original generated config remains unchanged and the committed operational config is selected explicitly |

For a receiver/exporter pair whose exporter depends on the receiver, prepare
the new environment and consistent backup before the owned maintenance window.
Stop the exporter before its receiver; verify that all journal users have
stopped. Start the reviewed receiver first and verify its intended identity,
version, assets and snapshot behavior before resuming its original exporter.
Preserve source endpoint, rig, namespace, instance, checkpoint and effective
pseudonymization. Do not run two exporters against one checkpoint. A registered
service declaration describes intended ownership/dependencies, not process
liveness or successful telemetry.

Without a binding epoch, retain the prior environment and original invocation
as the package rollback path and verify the preserved journal on a consistent
copy before switching. After an epoch commit, the 0.6.0 digest guard deliberately
refuses the new marker: restoring the 0.6.0 package alone cannot roll it back.
Use the [inverse-epoch procedure](#rollback-and-recovery), retaining later data.
Do not restore an older backup over observations received since the upgrade.

Fresh installations with no existing journal take the simpler guided setup
path below. Empty bindings are an honest initial state; they are not a reason
to replace an existing materialized configuration or erase its history.

### Project-local setup and resources

For a new project with no existing Sentinel ownership, preview guided setup:

```bash
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 --suite full
```

Review the plan, then repeat with `--apply`. Optional `--harness claude-code`
adds only the owned independent hook fragments alongside existing hooks. Use
`sentinel-project tui --repo /path/to/project` for the same planning engine, or
`sentinel-project doctor --repo /path/to/project` for bounded verification.
The generated receiver config starts with `bindings: {}` and an illustrative
roster. Neither creates a discovered or running agent.

For an existing custom integration without a legacy installer ledger, preview
only portable suite resources:

```bash
sentinel-project resources --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 \
  --skill-target agents --skill-target claude
```

Repeat with `--apply` after reviewing the selected destinations, then run
`sentinel-project resources --repo /path/to/project --verify`. This profile
does not create or take ownership of a receiver config, roster, hooks, journal,
service declaration or custom files. Optional MCP fragments remain inert until
the client owner registers them.

Legacy `init` and resources-only profiles have separate lifecycles. Mixed,
orphan, edited or foreign ownership is refused; the commands do not convert one
profile into the other. Existing owned installs should preview updates through
their original profile. [Removal](specialist-suite.md#existing-custom-integrations)
preserves foreign files and receiver data.

### A new shared local deployment

Review a [closed namespace registry](../../contracts/namespace-registry.schema.json)
with actual project identities and a dedicated data directory before selecting:

```bash
sentinel-openrig serve-namespaces --registry /path/to/registry.json \
  --data-dir /path/to/shared-state --port 8766
```

This is a foreground service command, not a registration or migration command.
Its paths select the journals it will own. Existing project journals and
exporters do not move automatically. Keep existing single-project deployments
in legacy mode unless their owner has reviewed the complete transition.

Shared reads name their namespace explicitly:
`/api/v1/namespaces/<id>/status`, `roster`, `snapshot` and `history`;
`/api/v2/namespaces/<id>/snapshot`; and `/api/v3/namespaces/<id>/coverage`.
The pinned exporter's logs endpoint is
`http://127.0.0.1:PORT/namespaces/NAMESPACE/v1/logs`; it derives the matching
metrics route. The older `/v1/namespaces/<id>/<signal>` aliases remain accepted
by the receiver but do not satisfy the exporter's endpoint parser.

Changing an existing endpoint changes checkpoint identity. That transition is
outside binding-only migration. For a separately owned MCP reader, select
`--mode shared` explicitly; legacy remains the default. See
[namespace design](../design/namespace-vertical-slice.md) and [MCP modes](../reference/mcp.md#receiver-modes).

### Existing journal, changed bindings

Verify exported IDs under producer custody and match receiver history by
exported ID, exporter instance and namespace. Private receipt 1.1 is a separate
mapping sample, expires as fresh evidence after 30 seconds, and does not prove
delivery of that sample. Imported JSON is unverified. Receipt 1.0 remains limited
to 63 available mappings, with exactly 64 partial; 1.1's complete 64-node response
requires its pinned inventory contract. Missing nodes do not authorize removal.
See [identity receipt rules](../design/exporter-identity-receipts.md).

Preserve the generated/source configuration unchanged, including an original
empty mapping. Save the complete reviewed replacement map separately and use
the [offline migration CLI](../reference/cli.md#migrate-existing-bindings-config-migration).
Stop every journal reader/writer and the exporter through their existing owner
before commit. `--offline` attests to that prerequisite; it stops nothing.

Preview binds the exact old/new configs and logical journal revision. Commit
creates a separate operational `config.json`, a consistent pre-transition
SQLite backup, the plan and a receipt in its dedicated directory. Reconcile the
operation and artifact validity before explicitly selecting that operational
config at restart. A merely prepared file is not an active configuration, and
namespace registries are not rewritten automatically.

The initial epoch starts at cursor zero; transitions start at
`MAX(records.seq) + 1`. Explicit replay preserves its original mapping, while
the live view selects the active epoch even before another observation arrives.
Raw rows, native anchors and independent evidence revisions remain intact.
Changing a label does not refresh telemetry or prove a historical role.

## Rollback and recovery

Keep the prior environment, invocation and consistent data backup. Unmigrated
journals retain their previous configuration guard. Once a binding epoch is
committed, older binaries deliberately refuse that journal; an ordinary package
downgrade is not a rollback procedure for it.

Retry an interrupted migration using the exact original plan and opaque
operation ID. Reconciliation distinguishes prepared, committed, superseded and
uncommitted operations; artifact presence alone is insufficient. The migration
receipt reports the reviewed pre-transition revision and `runtime_verified: false`.

Rollback of the active operation creates a new inverse epoch. Review and commit
that plan through the same offline boundary. It preserves later observations;
it never replaces the journal with an older backup. Superseded operations cannot
undo a later binding decision. Source, endpoint, instance, namespace, roster or
TTL changes require separate review rather than expanding this interface.

## Unsupported modes and independent evidence

- Remote or multi-user deployment, LAN/tailnet authentication, TLS termination,
  trusted proxies and automatic project registration are not provided by this
  release. Namespace selection is routing, not tenant authorization.
- Shared mode does not expose intake diagnostics, independent evidence-v3
  detail/collection or hook reads. Its SSE snapshot is not a sustained update
  stream. These legacy-mode capabilities must not be assumed from similar URLs.
- Native Codex hooks, automatic desktop-to-seat ownership, accepted mission
  outcomes, immutable communication edges and complete task attribution remain
  unavailable without their own authoritative evidence contracts.
- Redis, a remote database, bounded journal retention and cold archival storage
  are not implemented. The Claude hook buffer's seven-day/2,000-receipt bound
  is a lossy local buffer, not the planned archive tier.
- The optional [UNH overlay](unh-overlay.md) reuses a separately owned local
  service; it installs or controls nothing. The [recovery observer](recovery-evidence.md)
  reads explicitly configured compatible manager evidence once. No published
  UNH release pin or live recovery is certified here; exact consumer contracts
  and ownership still need verification. There is no polling/UI registration,
  cross-invocation continuity or recovery controller.

The [status page](../STATUS.md) and [release process](releasing.md) distinguish
source checks, packaged-artifact checks, publication, consumer installation,
migration and live verification. Preserve those distinctions in rollout reports.

## Acceptance and publication record

| Evidence | Candidate status |
| --- | --- |
| Exact release commit and tag | Pending final release receipt |
| Complete source and installed-wheel qualification | Pending release-specific CI and artifact record; earlier feature fixtures are scoped evidence |
| Checked wheel and source archive hashes | Pending |
| GitHub prerelease and matching assets | Pending |
| PyPI distribution and matching hashes | Pending |
| Fresh index installation | Pending |
| Public documentation deployment | Pending release-specific deployment record |
| Consumer installation, migration and live telemetry | Separately owned verification; not established by publication |
