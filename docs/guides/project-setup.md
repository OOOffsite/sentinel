# Build a Sentinel project definition

A project definition describes a **planned fleet**: its teams, declared seats,
missions, context and preparation policy. It is the input to
`sentinel-project validate` and `sentinel-project prepare`. This guide takes you
from a complete example to a manifest you can safely review.

If you want to add a monitor and optional hooks to an existing project, start with
[guided setup](guided-setup.md). Its `init` command and terminal workspace create
local `.sentinel` configuration. **Project preparation is a different workflow:**
it uses this manifest to prepare a separate set of Git worktrees and AgentSpecs.
Neither workflow launches agents.

**CLI availability:** full canonical-schema checks require the `project` extra,
introduced in `0.8.0a0`. Install it with
`python -m pip install 'sentinel-openrig[project]==0.8.0a0'`
(or `[project,tui]` for both interfaces). For a source checkout, use `.[project]`.
The historical `0.7.0a0` release does not provide this extra and has older,
incomplete shape checks. The static generator validates its shipped schema
independently. The core receiver and local `init`/`doctor` engine remain free of
third-party Python runtime dependencies; the TUI separately requires Textual.

## 1. Know which JSON document you need

| Document | What it describes | Consumed by |
| --- | --- | --- |
| `project.json` | Teams, file references, limits and preparation settings | `sentinel-project validate` / `prepare` |
| `fleet.json` | Every logical seat's team, runtime, role, scope and cell | Project preparation, through `project.json` |
| `missions.json` | Proposed tasks, independent reviewers and dependency order | Project preparation, through `project.json` |
| `.sentinel/config.json` | A receiver's identity, namespace, roster and verified bindings | `sentinel-openrig serve` |

These shapes are deliberately separate. Do not paste the minimal receiver roster
into `project.json`. A namespace is supplied to **`prepare --namespace`**; it is
not a property of the project manifest. Unknown manifest properties are rejected
by its schema.

## 2. Generate a manifest in your browser

Use the builder below to edit a fictional starter configuration. All validation
runs locally against the shipped project schema. **Copy JSON** and **Download
JSON** become available only when the generated object passes validation. Your
entries are not uploaded, saved to browser storage or used to start a process.
Reloading the page discards edits; save the JSON when you want to keep it.

A valid object is only the first check. The browser cannot establish whether a
referenced file exists, whether a roster matches your teams, whether your checkout
is clean, or whether an OpenRig installation can run the fleet. The command-line
validation and plan steps below check the next boundaries.

{{PROJECT_GENERATOR}}

The starter values are **example choices**, not hidden schema defaults. The
schema has required fields and constants; it does not insert missing values for
you. The same [starter JSON](../../examples/project/project.json) is available
without JavaScript. Continue below for every field and its constraints.

The [generator implementation and reuse record](../research/DRTW-project-generator.md)
documents the pinned schema compiler, local-only behavior and reproducible checks.

## 3. Start with the complete example

Download the following files, keeping their relative layout. They contain only
fictional project content. Change the brief and guidance before preparing real
work.

| Save as | Download | Why it is needed |
| --- | --- | --- |
| `project.json` | [Manifest](../../examples/project/project.json) | The entry point |
| `fleet.json` | [Fleet registry](../../examples/project/fleet.json) | Two declared seats: builder and independent reviewer |
| `missions.json` | [Mission registry](../../examples/project/missions.json) | One proposed mission, assigned to those seats |
| `guidance.md` | [Project guidance](../../examples/project/guidance.md) | Constraints projected into prepared resources |
| `briefs/M01.md` | [Mission brief](../../examples/project/briefs/M01.md) | Detailed scope for mission `M01` |
| `context/README.md` | [Context example](../../examples/project/context/README.md) | A real context directory for validation/copying |

The complete `project.json` is:

```json
{
  "schema_version": "1.0.0",
  "project_id": "orbit",
  "title": "Orbit example project",
  "summary": "A fictional two-seat implementation and review pilot.",
  "teams": [
    {
      "id": "delivery",
      "label": "Delivery",
      "lead": "builder",
      "pilot_seats": [
        "builder",
        "reviewer"
      ]
    }
  ],
  "roster": "fleet.json",
  "missions": "missions.json",
  "briefs": "briefs",
  "guidance": "guidance.md",
  "context_dirs": [
    "context"
  ],
  "source_repositories": [],
  "policy": {
    "max_seats": 2,
    "initial_seats": 2,
    "permission_policy": "builtin:standard",
    "approval_required": true,
    "live_execution_allowed": false,
    "require_clean_repo": true
  },
  "sentinel": {
    "enabled": true,
    "ttl_seconds": 90,
    "default_port": 8766,
    "exporter_commit": "1beecce96befec880a93f60b11d83b44d7347620",
    "start": "latest",
    "poll_ms": 5000,
    "seat_poll_ms": 5000,
    "pseudonymize_seats": true
  }
}
```

In a source checkout, the shipped example can be checked directly without
creating worktrees:

```bash
sentinel-project validate examples/project/project.json
```

Expect `status: valid`, one team, two logical seats, two pilot seats and one
mission. This validates declarations and referenced resources; it does not verify
provider access, resource capacity or live telemetry.

## 4. Understand every manifest field

All top-level fields shown in the example are required, including arrays that can
be empty. Objects are closed: add supported keys only. JSON booleans are `true`
and `false`, numbers have no quotes, and JSON has no comments or trailing commas.

### Identity and purpose

| Field | Constraint | Example and meaning |
| --- | --- | --- |
| `schema_version` | Exactly `"1.0.0"` | This is the project contract version, not the Sentinel package version. |
| `project_id` | 1–63 lowercase letters, digits or hyphens; starts with a letter | `"orbit"`. Stable preparation identity used in generated names and branches. |
| `title` | String, 1–160 characters | `"Orbit example project"`. Human-readable name. |
| `summary` | Nonempty string | Describe the fleet's purpose in one or two sentences. |

`"Orbit"`, `"1-orbit"` and `"orbit/local"` are invalid project IDs.
Use `"orbit-local"` instead. A readable title can contain spaces and capitalization.

### Teams and pilot selection

`teams` contains **1–16 objects**. Each object has exactly these fields:

| Field | Constraint | Example and meaning |
| --- | --- | --- |
| `id` | Same slug format as `project_id`; unique across teams | `"delivery"`. CLI validation also reserves `unmapped`. |
| `label` | Nonempty string | `"Delivery"`. Human-readable team name. |
| `lead` | Seat slug local to this team | `"builder"`, not `"delivery.builder"`. Must be declared and selected as a pilot. |
| `pilot_seats` | Nonempty array of unique seat slugs | `["builder", "reviewer"]`. Every item must exist in this team's fleet registry. |

A team is a declaration; it does not create a native OpenRig rig immediately.
The fully qualified logical seat ID is `team.seat`, so the example creates
`delivery.builder` and `delivery.reviewer` declarations. Native OpenRig IDs are
established later and must be explicitly bound to observations.

### Referenced files and directories

| Field | Expected resource | Example |
| --- | --- | --- |
| `roster` | Fleet registry JSON file | `"fleet.json"` |
| `missions` | Ordered mission registry JSON file | `"missions.json"` |
| `briefs` | Directory containing `<mission-id>.md` for every mission | `"briefs"` |
| `guidance` | Project guidance file | `"guidance.md"` |
| `context_dirs` | Array of context directories; may be empty | `["context"]` |

Paths are relative to **the directory containing `project.json`**, not the shell's
current directory or the `--repo` checkout. Referenced resources must exist.
The CLI resolves them and refuses paths outside the manifest directory or the
directory itself. Use simple relative paths such as `context/architecture`; the
builder also refuses absolute paths, parent traversal, backslashes and controls.
It cannot inspect symlinks or the filesystem, so CLI validation is still required.

### Source repository declarations

`source_repositories` is a required array that can be empty. Each item uses exactly
one shape:

```json
{"id": "source", "kind": "git", "url": "https://example.com/team/repository.git"}
```

```json
{"id": "snapshot", "kind": "snapshot", "path": "context/source-snapshot"}
```

`id` uses the slug format. A Git declaration needs an HTTPS URL; keep credentials,
query tokens and secrets out of it. A snapshot uses a relative existing resource.
Do not combine `url` and `path` in one item. These are provenance declarations:
**preparation does not clone or fetch a Git repository**. Put reviewed content in
`context_dirs` if it should be copied to the prepared context. The example uses
an empty array because it does not claim an external source.

### Preparation policy

| Field | Required value or bound | Example and interpretation |
| --- | --- | --- |
| `max_seats` | Integer, 1–128 | `2`: upper bound for the complete declared roster. |
| `initial_seats` | Integer, 1–128 | `2`: must equal the total selected pilot seats across teams. |
| `permission_policy` | Exactly `"builtin:standard"` | The supported OpenRig preparation policy. |
| `approval_required` | Exactly `true` | Preparation does not remove the approval boundary. |
| `live_execution_allowed` | Exactly `false` | The manifest is not permission to start live work. |
| `require_clean_repo` | Exactly `true` | Applied preparation requires a clean committed source checkout. |

The cross-file relationship is:

```text
number of pilot seats = initial_seats ≤ total roster seats ≤ max_seats ≤ 128
```

Increasing `max_seats` is a declaration limit, not evidence that your provider,
machine, budget or monitor has that capacity. Keep the pilot small enough to
verify. Provider/model/effort choices are not arbitrary extra manifest keys;
resolve them through the applicable OpenRig runtime and AgentSpec workflow.

### Sentinel observation settings

| Field | Required value or bound | Starter choice and effect |
| --- | --- | --- |
| `enabled` | Exactly `true` | Prepare the monitor configuration. |
| `ttl_seconds` | Integer, 10–600 | `90`: observation freshness window, not retention or archive duration. |
| `default_port` | Integer, 1024–65535 | `8766`: proposed local receiver port; availability is not checked by the browser. |
| `exporter_commit` | Exact pinned hash shown in the example | Selects the reviewed upstream exporter contract. Do not replace it with `main`. |
| `start` | `"latest"` or `"retained"` | `"latest"`: generated exporter plan starting mode. `retained` requests the supported retained-source mode; it does not guarantee complete history. |
| `poll_ms` | Integer, 10–60000 | `5000`: native metadata reconciliation interval in milliseconds. |
| `seat_poll_ms` | Integer, 10–600000 | `5000`: seat sampling interval in milliseconds. |
| `pseudonymize_seats` | Boolean | `true`: exporter seat pseudonymization choice. It does not anonymize every field or create identity bindings. |

These settings prepare an exporter plan; they do not start an exporter. A 10 ms
lower schema bound is not a recommended workload or a performance claim. Follow
[operations](operations.md) for the actual pinned exporter and receiver commands.

## 5. Fill in the roster, missions and briefs

### Fleet rows describe seats

Each row in `fleet.json` requires `team`, `seat`, `runtime`, `cell`, `scope` and
`role`. `team` and `seat` are slugs. The fully qualified pair must be unique.
`runtime` is one of `codex`, `claude-code`, `omp`, `pi`, `stub` or `terminal` in the
schema; schema acceptance does not install or verify that runtime.
`cell`, `scope` and `role` are nonempty descriptions of specialization, permitted
work and responsibility. They are not filesystem sandboxes or permission grants.

```json
{
  "team": "delivery",
  "seat": "builder",
  "runtime": "claude-code",
  "cell": "implementation",
  "scope": "src/",
  "role": "Implement only the approved mission and record test evidence."
}
```

The fleet file contains an array of **1–128** such objects. The complete example
also includes `delivery.reviewer`, so its mission has an independent reviewer.
Use the [fleet schema](../../contracts/fleet-registry.schema.json) for exact keys.

### Missions describe proposed work

Each mission needs the following fields:

| Field | Rule |
| --- | --- |
| `id` | Unique, 1–64 letters/digits/underscores/hyphens; identifies its Markdown brief. |
| `owner` | Fully qualified declared seat, such as `delivery.builder`. |
| `reviewer` | A different fully qualified declared seat, such as `delivery.reviewer`. |
| `depends_on` | Array of mission IDs that appear **earlier** in this file; `[]` for an initial task. |
| `title` | Nonempty human-readable description. |
| `acceptance` | Nonempty, independently checkable completion criterion. |
| `write_paths` | Nonempty array of intended write scopes; declarations do not enforce a sandbox. |
| `status` | Exactly `"proposed"`. |

A mission named `M01` needs `briefs/M01.md`. Put a concrete scope, constraints,
validation steps and expected evidence in that brief. An empty mission array is
schema-valid but prepares no proposed tasks. See the [complete mission example](../../examples/project/missions.json)
and [mission schema](../../contracts/mission-registry.schema.json).

## 6. Validate the assembled resources

After saving the manifest and its supporting files:

```bash
sentinel-project validate /path/to/definition/project.json
```

The builder checks object shape and local policy relationships. The 0.8.0a0
CLI requires the `project` extra and validates the manifest, fleet and mission
against their three canonical schemas before semantic checks or preparation
writes. It then checks actual resources and cross-file relationships: unique seats, known teams,
lead/pilot membership, capacity, independent reviewer, mission order and briefs.
Do not change a safety constant merely to silence an error.

| Symptom | Example mistake | How to correct it |
| --- | --- | --- |
| Invalid project ID | `"Orbit / demo"` | Use a stable slug, and keep the readable name in `title`. |
| Project extra missing | `validate`/`prepare` reports an install hint | Install the `project` extra for 0.8.0a0; no preparation writes have occurred. |
| Unknown property | Adding `"namespace"` or `"model"` to the manifest | Use the documented CLI argument or OpenRig configuration surface. |
| Invalid project resource | Missing `fleet.json`, or `"../private"` | Save the right resource beneath the manifest directory and use its relative path. |
| Invalid pilot or lead | Lead is not in `pilot_seats`; pilot is missing from the roster | Align all three declarations using local seat slugs. |
| Invalid capacity | Three selected pilots but `initial_seats` is `2` | Make the count exact and keep the complete roster within `max_seats`. |
| Invalid mission | Owner and reviewer are the same seat | Assign a different declared reviewer. |
| Missions not ordered | `M01` depends on later `M02`, or a cycle exists | Put prerequisites first; remove cycles. |
| Missing brief | `M01` has no `briefs/M01.md` | Add a reviewed brief with that exact ID. |
| Invalid Sentinel policy | Quoted number `"5000"`, wrong exporter hash | Use an integer and the exact pinned contract. |

The following small fragments illustrate common JSON errors; they are not complete
manifests:

```json
{"project_id": "orbit", "policy": {"initial_seats": 2}}
```

The values above have valid types but the fragment lacks required fields. This
next fragment also uses an invalid ID and a string where an integer is required:

```json
{"project_id": "Orbit", "policy": {"initial_seats": "2"}}
```

Use the complete starter or builder instead of attempting preparation from a
partial fragment. Browser schema success does not replace the CLI's resource
checks, and CLI declaration success is not proof of live telemetry.

## 7. Review a preparation plan before writing

Supply the validated manifest, a clean Git checkout with a commit, a **new output
directory outside that checkout**, and a unique namespace:

```bash
sentinel-project prepare /path/to/definition/project.json \
  --repo /path/to/clean-checkout \
  --output /path/to/new-prepared-fleet \
  --namespace orbit-local --port 8766
```

The default is plan-only and selects the pilot fleet. Review the base SHA,
branches, declared seats, paths, port, namespace and ready candidates. After the
plan is approved, repeat the exact command with `--apply`. `--fleet full` prepares
the complete logical roster; it is not a launch instruction. Namespace is a
receiver/exporter scope and does not create a shared multi-project server.

Applied preparation creates isolated Git worktrees, `rig.yaml`, AgentSpecs with
projected skills, mission registry, copied context, Sentinel configuration/roster,
exporter plan and preparation receipts. The complete logical roster remains
unknown as observed activity until verified telemetry is bound.

Do not overwrite an existing output or retry incomplete preparation blindly.
Inspect partial worktrees, branches and the incomplete receipt first. The applied
plan's clean-repository check protects reproducible source identity.

## 8. Materialize deliberately, then verify observation

Confirm your installed OpenRig version and current help before using its
materialization syntax:

```bash
rig --version
rig preflight
rig spec preflight --help
rig import --help
rig launch --help
```

From the prepared output, the documented workflow uses:

```bash
rig spec preflight rig.yaml
rig up rig.yaml --plan
rig import rig.yaml --materialize-only
```

Confirm the returned immutable rig ID and stop on mismatch. Plain `rig up` may
launch seats. Materialization, monitor/exporter connection and approved execution
are separate steps. Launch only the approved pilot under the applicable OpenRig
workflow; queue operations and native permission prompts remain OpenRig-owned.

Continue with [Sentinel and OpenRig](openrig-foundation.md), [operations](operations.md),
[CLI reference](../reference/cli.md) and [the integration decision](../INTEGRATION.md).
