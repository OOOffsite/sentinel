# 0.8.0a0 alpha upgrade guide

**Published on GitHub and PyPI on 2026-12-03 as an alpha prerelease.**
[GitHub 0.8.0a0](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.0a0)
was published at **21:22:35 UTC**, followed by
[PyPI](https://pypi.org/project/sentinel-openrig/0.8.0a0/) at **21:23:08–09 UTC**.
All five GitHub asset hashes and both actual PyPI package downloads match the
checked artifacts. Fresh official-index installation passed at **21:24:43 UTC**.
GitHub's latest non-prerelease remains 0.6.0. Final source, qualification and
package hashes are recorded below and in the
[release record](releasing.md#080a0-release-preparation). The [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json)
tracks the exact documentation source and public readback.

This increment brings the existing dashboard to explicit local namespaces,
adds guided project setup and read-only agent integrations, and supplies the
identity and journal operations needed to review binding changes. It remains
alpha software. Package publication does not establish project adoption,
source completeness, production capacity or a running monitor.

## What changes from 0.7.0a0

| Area | Release capability | Boundary |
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

## Install the published artifact

Install the exact published version in a separate environment:

```bash
python3 -m venv .venv-sentinel
. .venv-sentinel/bin/activate
python -m pip install 'sentinel-openrig[mcp,tui,project]==0.8.0a0'
python -m pip check
sentinel-openrig --help
sentinel-project --help
sentinel-mcp --help
```

Use `python -m pip install 'sentinel-openrig==0.8.0a0'` for the core and guided
CLI only. Select extras
independently: full manifest validation needs `project`, the setup terminal
interface needs `tui`, and MCP needs `mcp`. None installs OpenRig or starts a
service. Keep the chosen environment available when its interpreter is recorded
in project-local hook commands.

A wheel downloaded from the GitHub release or PyPI can instead be installed
without resolving extras after verifying its SHA-256 against the release record:

```bash
python -m pip install --no-index --no-deps \
  /path/to/sentinel_openrig-0.8.0a0-py3-none-any.whl
```

### Replacing a development install with the same version

An unpublished checkout or local wheel may already report `0.8.0a0`. A matching
version string, or pip saying “already satisfied”, does not establish that the
published artifact is installed. Prefer a **new project-owned environment** and
install the exact published version there. Keep the prior environment available
for the service owner's controlled switch and rollback.

If deliberately reusing an owned environment, first download the published
wheel and verify its SHA-256 against this release's checksums. Then replace the
same-version installation explicitly:

```bash
python -m pip install --force-reinstall --no-index --no-deps \
  /path/to/sentinel_openrig-0.8.0a0-py3-none-any.whl
python -m pip check
```

`--no-deps` does not install optional dependencies. Prepare selected extras in
the new environment, or verify the reused environment satisfies their exact
requirements before switching a client or service. Inspect the actual import
location and compare every packaged source/resource byte to the checked wheel:

```bash
python - /path/to/sentinel_openrig-0.8.0a0-py3-none-any.whl <<'PY'
import hashlib
from pathlib import Path
import sys
import zipfile
import atlas_sentinel

root = Path(atlas_sentinel.__file__).resolve().parent
checked = 0
with zipfile.ZipFile(sys.argv[1]) as wheel:
    for name in wheel.namelist():
        if not name.startswith('atlas_sentinel/') or name.endswith('/'):
            continue
        installed = root / name.removeprefix('atlas_sentinel/')
        assert installed.is_file(), f'Missing packaged resource: {name}'
        assert hashlib.sha256(installed.read_bytes()).digest() == hashlib.sha256(wheel.read(name)).digest(), name
        checked += 1
assert checked > 0
print(atlas_sentinel.__version__, root, f'{checked} packaged files verified')
PY
```

Run the check with the same interpreter declared for the intended service or
client. Portable files already projected into a project are a separate copy:
preview/apply the update through their existing `init` or `resources` ownership
profile and verify its inventory. An old resource inventory does not become
current merely because the package was reinstalled. No command above restarts a
service or changes journal bindings.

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
cover retained history and legacy-format guards. Release qualification also
passed five isolated phases using the actual release-verified 0.6.0 package:

1. The old package creates a synthetic six-row journal with a stable namespace,
   exporter instance and observed ID.
2. The candidate opens its unchanged configuration/journal, preserves raw
   history, metadata and current/historical snapshots, and appends three rows.
3. The old package reopens the unmigrated journal, reads those rows with the
   preserved historical interpretation and appends three more.
4. The candidate commits an explicit offline binding epoch. All twelve raw rows
   and exporter identity remain intact; current mapping changes while the old
   cursor retains its original mapping. Reconciliation verifies the operation
   and artifacts.
5. The old package refuses the migrated journal with either old or operational
   configuration, leaving the recorded journal state unchanged.

The **110 runtime/schema resources exercised by this probe** are byte-identical
in the final qualified artifact. This verifies a small unchanged-map journal
upgrade/downgrade and intentional refusal after an epoch. It does not qualify
native collection, independent-evidence schema downgrade, large-journal
performance, a live service switch or any particular consumer. The owner still
compares a consistent copy of its actual journal before rollout.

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

| Evidence | Release status |
| --- | --- |
| Exact source | `ec4994b57e029694dcae4b89d01e0ba115764332`, merged through [PR #2](https://github.com/OOOffsite/sentinel/pull/2); released as `v0.8.0a0` |
| Source CI | [Run 47204639620](https://github.com/OOOffsite/sentinel/actions/runs/47204639620) passed on Python 3.11–3.14 |
| Hosted release qualification | [Run 47204695837](https://github.com/OOOffsite/sentinel/actions/runs/47204695837): build and Python 3.11–3.14 wheel jobs passed; each wheel job ran 366 Python and 139 Node tests with zero skips |
| Checked local installed wheel | 366 Python and 139 Node tests passed |
| Independent installed-wheel browser journey | 19/19 checks; no CSP violations or console errors; correct activity-bar proportions and roster styling |
| Packaged-source equivalence | All 235 packaged source/resource files match the checked local candidate and final source; all 142 non-documentation files match |
| Actual 0.6.0 compatibility | Five phases passed with 110 exercised runtime/schema resources byte-identical; scope described [above](#direct-upgrade-from-060) |
| Checked wheel SHA-256 | `4a558bd2241fbeb1f711567407118932e3d556b1a005c27d762a0fbf00021f9f` |
| Checked source archive SHA-256 | `b0c746710a90bcbd824f5368091f0881db146c21241eb9785476f64097998a5a` |
| GitHub prerelease and matching assets | [v0.8.0a0](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.0a0), published 2026-12-03 21:22:35 UTC; all five initial asset hashes match |
| PyPI distribution and matching hashes | [0.8.0a0](https://pypi.org/project/sentinel-openrig/0.8.0a0/): JSON metadata and actual wheel/source archive downloads match the final hosted artifacts |
| Fresh index installation | Official PyPI, no cache, core only: all 235 package files match the final wheel; both core CLI help commands and `pip check` passed at 21:24:43 UTC; optional extras separately qualified by the hosted matrix |
| Public documentation deployment | See the [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json) for deployed source, workflow and public readback |
| Consumer installation, migration and live telemetry | Separately owned verification; not established by publication |

The artifact names are `sentinel_openrig-0.8.0a0-py3-none-any.whl` and
`sentinel_openrig-0.8.0a0.tar.gz`. GitHub also publishes
[PROVENANCE.json](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PROVENANCE.json),
[VERIFICATION.md](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/VERIFICATION.md)
and [SHA256SUMS](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/SHA256SUMS).
PyPI metadata and actual package downloads match those checksums. The fresh
index smoke check was core-only; it does not repeat the matrix's optional-extra
qualification or establish consumer adoption. Documentation deployment is tracked separately in the [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json).
