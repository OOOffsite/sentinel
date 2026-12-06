# CLI reference

Use this page to look up a command after following [guided setup](../guides/guided-setup.md) or [getting started](../guides/getting-started.md). The sticky section menu links to each command family and development workflow.

## Choose a command family

| Entry point | Purpose | Source equivalent | Availability |
| --- | --- | --- | --- |
| `sentinel-openrig` | Configure and serve the local observation receiver | `python tools/sentinel.py` | Core; `--hook-dir` and `config-migration` added in 0.8.0a0 |
| `sentinel-project` | Project setup and isolated fleet preparation | `python tools/bootstrap.py` | Guided commands added in 0.8.0a0; validation requires `project` extra |
| `sentinel-gateway` | Explicit HTTPS/OIDC gateway | `python -m atlas_sentinel.tools.remote_gateway` | Candidate0.8.1a0; `remote` extra |
| `sentinel-remote-mcp` | OAuth HTTP MCP resource server | `python -m atlas_sentinel.tools.remote_mcp` | Candidate0.8.1a0; `remote,mcp` extras |
| `sentinel-archive` | Explicit offline archive operations | `python -m atlas_sentinel.tools.archive_cli` | Candidate0.8.1a0; `archive` extra |
| `sentinel-mcp` | Read an existing local receiver over MCP stdio | `python tools/mcp_server.py` | Since 0.8.0a0, optional `mcp` extra |

Guided commands, binding migration, MCP and independent hooks require 0.8.0a0. See its [release record](../guides/release-0.8.0a0.md) for publication state. `COMMAND --help` describes the version in your active environment. Examples below do not execute until you run them.

## sentinel-openrig

| Command | Required arguments | Optional arguments | Effects |
| --- | --- | --- | --- |
| `init` | `--config`, `--namespace`, `--project-id`, `--title`, `--roster` | `--ttl` (90 seconds) | Creates a new config; no overwrite. |
| `bind` | `--config`, `--node`, `--seat` | None | Adds a unique verified identity binding. |
| `serve` | `--config`, `--db` | `--port` (8766), `--unh-overlay`, `--public-origin`, `--web-entry`, `--evidence-config`, `--hook-dir` (since 0.8.0a0) | Starts the foreground loopback receiver and read UI; optional source collection requires explicit configuration. |
| `materialize-entry` | `--output` | None | Creates a new project-owned HTML entry; no overwrite or runtime start. |

### Create a receiver configuration: init

```bash
sentinel-openrig init --config runtime/config.json --project-id orbit \
  --title 'Orbit' --namespace orbit-local --roster roster.json --ttl 90
```

Creates a new file with empty identity bindings. Supply an existing roster that
matches the [roster contract](../../contracts/roster.schema.json). This low-level
command differs from `sentinel-project init`, which prepares a project workflow.

### Bind a verified node: bind

```bash
sentinel-openrig bind --config runtime/config.json \
  --node VERIFIED_EXPORTED_NODE_ID --seat project.observer
```

Only use an immutable exported node ID verified through OpenRig. The roster seat
must already exist. Duplicate/reassigned bindings are refused.
Use this file-only command before creating a journal. For an existing journal,
use the reviewed offline migration below; editing the config alone cannot evolve
its persisted interpretation.

### Migrate existing bindings: config-migration

**Since 0.8.0a0.** Unchanged bindings do not require migration.
`preview` takes a complete replacement mapping, not a patch. For example, save
this synthetic mapping as `desired-bindings.json`, replacing the placeholder
with an independently verified exported ID and an existing roster seat:

```json
{"VERIFIED_EXPORTED_NODE_ID": "project.observer"}
```

```bash
sentinel-openrig config-migration preview \
  --db runtime/journal.sqlite3 --config runtime/config.json \
  --bindings desired-bindings.json --operation-dir runtime/binding-upgrade \
  > binding-plan.json
```

Preview reads the existing journal and configuration without creating the
operation directory. Review the full mapping, source/target digests, journal
revision and paths. Stop every journal reader/writer and the exporter through
their established owner before the separate commit:

```bash
sentinel-openrig config-migration commit --plan binding-plan.json --offline
```

`--offline` is an explicit caller attestation, not a stop command or proof of
process shutdown. Commit creates a separate operational config and recovery
artifacts, then records an atomic journal transition. It never overwrites the
source config. Preserve the opaque `operation_id` returned in the plan:

```bash
sentinel-openrig config-migration reconcile --db runtime/journal.sqlite3 \
  --operation-id OPERATION_ID --operation-dir runtime/binding-upgrade
```

Reconcile is read-only. The optional directory locates preparation that has no
committed journal operation yet. Retry commit with the **same exact plan** to
recover interrupted preparation or receipt publication. Do not select a merely
prepared config for startup. After reconciliation establishes a committed
operation and valid artifacts, explicitly select
`runtime/binding-upgrade/config.json` for the reviewed receiver restart. A
namespace registry must also be reviewed separately; the command does not edit it.

To reverse the current operation, preview a new inverse epoch and commit that
plan through the same offline gate:

```bash
sentinel-openrig config-migration rollback --db runtime/journal.sqlite3 \
  --operation-id OPERATION_ID --config runtime/binding-upgrade/config.json \
  --operation-dir runtime/binding-rollback > rollback-plan.json
sentinel-openrig config-migration commit --plan rollback-plan.json --offline
```

Rollback preserves later observations; it does not restore the old database.
Superseded operations, stale plans, changed identity/roster/TTL and foreign
artifacts are refused. See [configuration epochs](../design/configuration-epochs.md)
for exact replay semantics, compatibility and recovery limits.

### Run the local receiver: serve

```bash
sentinel-openrig serve --config runtime/config.json \
  --db runtime/journal.sqlite3 --port 8766
```

Runs in the foreground on IPv4 loopback. Ctrl-C stops this receiver; it does not
stop OpenRig. Configuration, journal and exporter checkpoint must stay together
when continuing the same history. Optional source flags have separate effects:

| Flag | Meaning |
| --- | --- |
| `--evidence-config FILE` | Explicit GitHub/desktop source collection; see configuration below |
| `--hook-dir DIR` | Since 0.8.0a0: read-only hook journal endpoint; no capture thread or SSE invalidation |
| `--web-entry FILE` | Select a validated project-owned HTML entry |
| `--public-origin URL` | Explicit loopback HTTP origin for forwarding; no trusted forwarded headers |
| `--unh-overlay` | Opt in to the documented local overlay |

### Create an HTML entry: materialize-entry

```bash
sentinel-openrig materialize-entry --output project-monitor.html
```

Writes one new project-owned entry and starts nothing. It refuses overwrite.

TTL must be 10–600 seconds. Unmigrated journals bind the complete configuration.
Since 0.8.0a0, explicit offline binding epochs are supported; broader identity
changes remain outside that interface. `bind` refuses reused nodes or seats.

`--web-entry` selects one bounded, regular UTF-8 HTML file created with `materialize-entry`. Assets remain packaged; no directory is exposed. The default is the installed entry. See [project-owned web entry](../guides/project-web-entry.md) for the exact inert integration hook, source/response hashes and adoption boundaries.

### Optional evidence sources — available since 0.7.0a0

`--evidence-config FILE` selects a separate strict JSON configuration; it does not
replace `--config`. Its `project_id` must exactly match the receiver's existing
project. Without the option, no source coordinator starts and no GitHub request or
desktop file read occurs. `/api/v3/evidence` and `/api/v3/events` return a guarded
404, while `/api/v3/coverage` remains available. Coverage and event routes accept
no query parameters. See the [v3 API](api.md#optional-evidence-and-coverage--available-since-070a0).

GitHub intervals and TTLs satisfy `180 <= interval_seconds <= ttl_seconds <= 86400`.
Desktop intervals and TTLs satisfy `5 <= interval_seconds <= ttl_seconds <= 600`,
and desktop TTL is at least 10 seconds. An empty `sources` object explicitly
selects no providers; it differs from omitting the evidence configuration, which
disables the evidence/event routes entirely.

#### Synthetic configuration validation without activation

Save this **synthetic** object as a new `evidence-config.json` in a scratch
directory. Its numeric IDs, zero commit and example names are format-valid
placeholders, not a real repository/run binding. The validation below makes no
network request, reads no desktop report and starts no receiver. Replace every
binding with independently verified values before any intentional activation.

```json
{
  "schema_version": "1.0.0",
  "project_id": "sentinel-example",
  "sources": {
    "github": {
      "interval_seconds": 300,
      "ttl_seconds": 900,
      "config": {
        "schema_version": "1.0.0",
        "enabled": true,
        "project_id": "sentinel-example",
        "repository_id": "1",
        "owner": "example-org",
        "repository": "example-repo",
        "commit_sha": "0000000000000000000000000000000000000000",
        "workflow_id": "2",
        "workflow_path": ".github/workflows/example.yml",
        "event": "workflow_dispatch",
        "run_id": "3",
        "required_jobs": ["build"]
      }
    }
  }
}
```

With the reviewed candidate installed in the active environment, validate that
separate file using its existing Python function:

```bash
python - <<'PY'
import json
from pathlib import Path
from atlas_sentinel.tools.evidence_sources import validate_config
from atlas_sentinel.tools.native_evidence import strict_object

value = json.loads(Path("evidence-config.json").read_text(),
                   object_pairs_hook=strict_object)
validate_config(value, "sentinel-example")
print("Configuration shape and project binding validated; no source activated.")
PY
```

For an intentionally activated consumer, the reviewed invocation adds
`--evidence-config evidence-config.json` to its existing `sentinel-openrig serve`
command. That action starts configured collection; validation alone does not.
The [GitHub binding design](../design/github-build-evidence.md) explains exact
repository/commit/workflow/run/job selection and distinguishes selected jobs from
workflow or release success. The receiver does not look up credentials or accept
credential fields in this file.

#### Desktop file and publisher boundary

A desktop source entry supplies `interval_seconds`, `ttl_seconds` and a `config`
object with exactly `project_id`, `host_id`, `epoch_id`, `policy_sha256`,
`thread_ids` and `snapshot_path`. The project must match the receiver, one or two
thread UUIDs are explicitly selected, and the local path must be an absolute
regular-file path accepted by the secure reader. Configure real private paths
locally; do not publish them with this guide or put them in the public JSON example.

The source file is a trusted publisher's `sentinel.desktop-evidence-source/1`
wrapper containing project/host/epoch/policy binding, `observations` and
`observations_sha256`. The SHA-256 digest covers the observations array serialized
with Python's `json.dumps(observations, sort_keys=True, separators=(",", ":"),
allow_nan=False)` and UTF-8 encoding, including its default ASCII escaping.
Its bounded observations use
the supported versioned desktop publisher format, source `codex.wait_threads`, an explicit collector
capture time/precision, and the selected thread/latest-turn metadata. This is the
input file contract; [desktop-evidence.schema.json](../../contracts/desktop-evidence.schema.json)
describes the normalized output, not an arbitrary file the reader will accept.

The publisher must already supply that bounded, identity-bound report. Sentinel
does not call the desktop API, gather screen or terminal content, launch a
publisher, or verify worker-process liveness. Integrity hashes detect mismatched
content; they do not authenticate an untrusted publisher or create a security
boundary between local users. Filesystem/binding validation and stale/future
capture handling preserve this narrower trust model. See the
[prerelease guide](../guides/release-0.7.0a0.md) for remaining acceptance work.

## sentinel-project

### Preview or apply local initialization: init

**Since 0.8.0a0.** One engine powers this command, the terminal interface and the
setup skill. Omit `--apply` to inspect the plan without writes.

```bash
sentinel-project init --repo /path/to/project --project-id orbit \
  --namespace orbit-local --port 8766 --harness claude-code
sentinel-project init --repo /path/to/project --project-id orbit \
  --namespace orbit-local --port 8766 --harness claude-code --apply
```

| Argument | Required / default | Meaning |
| --- | --- | --- |
| `--repo DIR` | Current directory | Existing project directory; generated paths are project-local |
| `--project-id ID` | Required | Lowercase letter first, then letters/digits/hyphens, at most 63 characters |
| `--namespace NAME` | Required | Stable observation namespace; changing retained identity is refused |
| `--title TEXT` | Project ID | Display title for a newly generated receiver configuration |
| `--port PORT` | `8766` | Integer 1024–65535; setup does not reserve/check a listener |
| `--harness MODE` | `none` | `none` or `claude-code`; optional independent hook metadata |
| `--suite LEVEL` | Preserve saved choice; new project `core` | `core` keeps monitor/setup; `full` installs the complete specialist resource suite |
| `--mcp-command PATH` | Preserve saved choice; new project off | Absolute executable path for an inert project-owned MCP review fragment; requires the full suite |
| `--mcp-mode MODE` | Preserve saved choice; new MCP selection `legacy` | `legacy` or `shared`; exact startup project/namespace and numeric loopback URL |
| `--no-mcp` | Off | Explicitly remove the unchanged owned review fragment; does not unregister a client |
| `--apply` | Off | Apply reviewed local files/hooks; no service or agent launch |

Verified bindings and operator configuration are preserved on repeat setup.
Edited owned integration files cause refusal. See the [full file and hook
lifecycle](../guides/guided-setup.md) before applying.

The [complete suite installation guide](../guides/specialist-suite.md#install-the-complete-suite-in-a-project)
lists every destination, link projection, update/removal rule and MCP limitation.
Plan output includes `suite_inventory` independently of whether any file changes.

### Install instruction resources only: resources

**Since 0.8.0a0.** For an existing custom integration, preview the full suite with
independent skill targets and no receiver or hook initialization:

```bash
sentinel-project resources --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 \
  --skill-target agents --skill-target claude
sentinel-project resources --repo /path/to/project --verify
sentinel-project resources --repo /path/to/project --remove
```

| Argument | Required / default | Meaning |
| --- | --- | --- |
| `--repo DIR` | Current directory | Existing project directory |
| `--project-id ID` | Required first use; then saved value | Declared resource context using the existing project ID grammar |
| `--namespace NAME` | Required first use; then saved value | Declared namespace; no receiver is inferred or verified |
| `--port PORT` | Required first use; then saved value | Integer 1024–65535; numeric loopback resource/MCP URL |
| `--skill-target TARGET` | At least one first use; then saved selection | Repeatable `agents` or `claude`; explicit values replace the target set independently of hooks |
| `--mcp-command PATH`, `--mcp-mode MODE` | Saved choice; initially off | Inert fragment with an explicitly supplied absolute executable path; mode `legacy` or `shared` |
| `--no-mcp` | Off | Remove the unchanged owned fragment; conflicts with MCP selection flags |
| `--verify` | Off | Read-only resource verification; exclusive with removal/apply |
| `--remove` | Off | Preview removal of unchanged owned payloads; retain profile metadata |
| `--apply` | Off | Apply the resource or removal plan; no runtime or client registration |

An omitted action previews installation/update. There are no `--harness`,
`--suite` or `--title` flags. Verify/remove use the recorded profile. Fresh
adoption refuses any installation ledger or occupied intended destination;
repeats require an exact owned resources profile. Legacy-init, mixed and orphan
ownership are refused before writes. See the [resources lifecycle and retained
metadata](../guides/specialist-suite.md#existing-custom-integrations).

### Open the terminal workflow: tui

```bash
sentinel-project tui --repo /path/to/project
```

**Since 0.8.0a0, `tui` extra.** Configure → Preview → Apply plan → Verify. Keyboard:
Tab/Shift-Tab moves focus, Enter activates controls, Ctrl+P previews, Ctrl+Q exits.
The Review tab keeps the exact plan readable in a small terminal. Field changes
invalidate a preview. No action is applied merely by opening the TUI.

### Inspect configuration: doctor

```bash
sentinel-project doctor --repo /path/to/project
```

Reports installation state, owned-file drift, configuration validity, dependency
command discovery and bounded hook evidence. It does not start a process or
claim native exporter activity. `runtime_verified` remains false.
For a resources profile, it performs resource verification without requiring
receiver setup or reading hooks.

### Read independent hook metadata: hooks

```bash
sentinel-project hooks --repo /path/to/project --limit 20
```

**Since 0.8.0a0.** Limit defaults to 100, range 1–250. Reads the local independent
hook contract, not OpenRig seat activity. No journal is created/pruned during read.
See [hook schema](../../contracts/hook-evidence.schema.json) and
[HTTP equivalent](api.md#independent-hook-evidence--since-080a0).

### Preview or apply removal: remove

```bash
sentinel-project remove --repo /path/to/project
sentinel-project remove --repo /path/to/project --apply
```

Removes unchanged owned integration files and exact owned hook fragments.
Retains journals, setup data, configuration/bindings and unrelated hook settings.
Does not stop a service. Edited owned files require reconciliation first.
Resources profiles require `resources --remove`; this legacy command refuses
them rather than removing their profile metadata.

### Validate an existing fleet manifest: validate

```bash
sentinel-project validate project.json
```

Since 0.8.0a0, this CLI requires the optional `project` extra: install
`python -m pip install 'sentinel-openrig[project]==0.8.0a0'`. It validates all three canonical
JSON Schemas before checking resource references, roster membership, policy and
mission ordering. Missing dependencies, unknown keys and fractional integer
settings fail before preparation writes. The historical `0.7.0a0` command has older
shape checks and no `project` extra. Preparation validity remains separate from
runtime adoption.

### Prepare isolated fleet resources: prepare

```bash
sentinel-project prepare project.json --repo /path/to/clean/repository \
  --output /path/to/new/fleet-directory --namespace orbit-local --fleet pilot
```

The `project` extra is required as for `validate`. `--fleet` is
`pilot` (default) or `full`; `--port` overrides the manifest.
Output must be new and separate from a clean Git checkout. Add `--apply` to create
reviewed worktrees, AgentSpecs and configuration. Preparation never launches
agents and does not share `init`'s in-place ownership/undo model. Read
[project preparation](../guides/project-setup.md) for the full contract.

## sentinel-mcp

`--url`, `--project` and `--namespace` bind the process to one expected receiver.
`--mode legacy` is the default; use explicit `--mode shared` for versioned
namespace routes. The binding is immutable for that process. Prompts/resources
need no receiver read; read tools verify coverage identity and epoch. See the
[MCP mode matrix](mcp.md#receiver-modes) for the five supported shared projections
and unavailable shared intake/evidence.

**Since 0.8.0a0, `mcp` extra.** The stdio server exposes seven bounded read tools
and static contract resources. It does not initialize projects, install hooks,
launch agents or forward SSE. Follow the [MCP installation guide](../guides/mcp.md)
and [tool reference](mcp.md) for exact receiver/project/namespace arguments.

## Skill projection

`python tools/project_skill.py --rig-dir PATH` plans resource projection. `--apply` copies the shared read-only monitor skill into generated agent resources. Do not run projection during live launches; preserve generated resources before changes.

Use `--help` on the installed version for exact syntax. See [getting started](../guides/getting-started.md), [project setup](../guides/project-setup.md), and [operations](../guides/operations.md).


The [candidate operations guide](../guides/openrig-gap-operations.md) documents `serve --task-config`, `--fleet-config`, `--metric-details`, `--recovery-config`, `--recovery-interval`, `--archive-directory` and `--archive-interval`. All are explicit selections. The archive factory requires a separately migrated store and matching `--db`; it never converts a journal automatically.
