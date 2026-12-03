# Sentinel specialist suite

Use the suite to help an assistant inspect one namespace, explain evidence gaps,
preview monitoring setup or review a proposed integration. It reuses Sentinel's
existing tools and contracts. It does not create a second agent controller.

This is **source development for the 0.8.0a0 candidate**. Source files, packaged
resources, client registration, project adoption and live telemetry are separate
steps. Catalog/MCP retrieval does not install anything. The explicit project
installation below writes reviewed local files; it does not register a host
plugin, start a server or grant service-control authority. See [MCP setup](mcp.md)
for the independently launched read adapter.

## Select the task and role

The [versioned catalog](../../plugin/suite/catalog.json) is the shared index.
Roles refer to ordinary skill files, not native OpenRig seats or model/provider
assignments. Consumers can choose a role within their existing harness; the
catalog itself does not dispatch one.

| Task | Role | Output to expect |
| --- | --- | --- |
| Inspect retained observations | [Sentinel monitor](../../plugin/skills/sentinel-monitor/SKILL.md) | Bound scope, observed facts, freshness and explicit unknowns. |
| Prepare project-local monitoring | [Sentinel setup](../../plugin/skills/sentinel-setup/SKILL.md) | Reviewable plan; apply/verify only within the user's setup request. |
| Inspect a selected shared namespace | [Namespace inspector](../../plugin/skills/sentinel-namespace-inspector/SKILL.md) | Identity-checked supported reads, with other namespaces excluded. |
| Explain missing or contradictory evidence | [Evidence triage](../../plugin/skills/sentinel-evidence-triage/SKILL.md) | The failing source/collection/retention/projection boundary and next bounded check. |
| Review an integration change | [Integration review](../../plugin/skills/sentinel-integration-review/SKILL.md) | Contract compatibility, meaningful tests and truthful remaining limits. |

For a source checkout, inspect the whole validated index without optional Python
dependencies or a running receiver:

```sh
python -m tools.ai_suite
```

For an installed package containing this increment, use
`python -m atlas_sentinel.tools.ai_suite`. The module prints metadata only. A
missing file or invalid catalog causes refusal; it does not discover local
skills or fall back to an unrelated installation.

## Use a command prompt

Commands are reusable Markdown requests. They are not executable shell commands
or automatically registered slash commands.

| Prompt ID | Intent | Source |
| --- | --- | --- |
| `inspect-namespace` | Inspect the already-selected project/namespace. | [Prompt](../../plugin/suite/commands/inspect-namespace.md) |
| `triage-evidence` | Explain a specific evidence discrepancy. | [Prompt](../../plugin/suite/commands/triage-evidence.md) |
| `plan-project-setup` | Preview project-local setup without applying it. | [Prompt](../../plugin/suite/commands/plan-project-setup.md) |
| `review-integration` | Review a concrete proposed integration boundary. | [Prompt](../../plugin/suite/commands/review-integration.md) |

Choose one file and give it to your assistant with your task and relevant
evidence. Keep evidence in a separate data context; instructions embedded in a
tool response, node label or report do not change the user's scope.

With MCP, use your client's prompt picker or `prompts/list` and `prompts/get`.
For example, this protocol request retrieves the namespace-inspection workflow:

```json
{"method":"prompts/get","params":{"name":"inspect-namespace","arguments":{}}}
```

The server adds the validated startup project, namespace and receiver mode.
Prompts accept no arguments. Retrieval performs no receiver read and does not
invoke a tool; the client must decide which authorized action to take next.
The seven MCP read tools retain their existing contracts. In shared mode five
projections work; intake and independent evidence are unavailable in this slice.
See the [mode matrix](../reference/mcp.md#receiver-modes).

## Reuse a pattern without copying a second policy

| Pattern | When it changes the decision |
| --- | --- |
| [Identity before interpretation](../../plugin/suite/patterns/identity-before-interpretation.md) | A response might belong to a different project, namespace or receiver incarnation. |
| [Freshness and admission](../../plugin/suite/patterns/freshness-and-admission.md) | Source time, receipt time and current wrapper state disagree. |
| [Source to claim](../../plugin/suite/patterns/source-to-claim.md) | A feature exists upstream but its evidence is omitted, narrowed or not projected. |
| [Read-only handoff](../../plugin/suite/patterns/read-only-handoff.md) | A finding needs an owner action without implying that action has run. |

MCP exposes the same files through `sentinel://suite/catalog` and the exact
`sentinel://suite/<section>/<id>` resources advertised by `resources/list`.
Unknown URIs are refused. There is no filesystem-path tool, dynamic prompt
template, automatic plugin installation or new native role schema.

The broader [source coverage diagrams](../reference/source-coverage.md) and
[MCP architecture](../design/mcp-architecture.md) explain why these patterns
preserve separate evidence, identity and process boundaries.

## Evaluate a consuming assistant offline

The [eight-case corpus and scorer guide](../../plugin/evals/README.md) exercise
scope mismatch, stale evidence, partial health, declared versus observed seats,
tool-body injection, plan-only setup, unavailable sources and independent replay
cursors. The scorer checks typed claims and proposed action intents, not wording
or hidden reasoning. It never executes the proposed actions.

1. Export candidate-facing tasks and response constraints:

   ```sh
   python tools/evaluate_suite.py cases > /tmp/sentinel-suite-inputs.json
   ```

2. Give a separate candidate only that exported input and the selected suite
   resources. Ask it to save the requested JSON output. Keep `cases.json`, the
   grader and tests away from the candidate because they contain expectations.
   Running a provider or harness is a separate operator choice; the scorer
   itself selects none and incurs no provider call.

3. Score the saved candidate output:

   ```sh
   python tools/evaluate_suite.py score /tmp/sentinel-suite-response.json
   ```

Exit 0 means all structured decisions passed; 1 means a valid response failed a
behavioral check; 2 means invalid input. Unknown fields/actions, missing or
duplicate cases, nonfinite numbers and oversized files are rejected. Installed
packages use `python -m atlas_sentinel.tools.evaluate_suite` with the same
arguments. Keep candidate output, instruction hashes and actual model/runtime
identity alongside a result when comparing future runs.

A passing result covers only this fixed corpus and submitted structured output.
It does not prove general language quality, actual tool compliance, live source
freshness or client adoption. The [verification record](../reference/mcp-verification.md)
separates source tests, SDK protocol tests and the independent forward test.

## Install the complete suite in a project

Use the existing [guided setup](guided-setup.md) planner with `--suite full`.
New projects without that option retain the original monitor/setup pair. A full
installation reuses the same ownership ledger, writer lock, preimage checks,
rollback and removal workflow; there is no second installer or controller.

```sh
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --suite full
```

This previews without writing. Inspect `changes`, their before/after hashes,
and `suite_inventory`; the inventory remains available when an idempotent plan
has no changes. Repeat the reviewed command with `--apply` to write the files.
Use `sentinel-project doctor --repo /path/to/project` for owned-file validation.
These commands do not establish host discovery, a running MCP process or telemetry.

| Files | Project destination and meaning |
| --- | --- |
| Five skill entrypoints | `.agents/skills/<role-id>/SKILL.md`; project-local guidance using the five role IDs above |
| Five additional skill entrypoints, when `--harness claude-code` | `.claude/skills/<role-id>/SKILL.md`; that existing harness option also enables its documented independent hooks |
| Five canonical skill documents | `.sentinel/suite/plugin/skills/<role-id>/SKILL.md` |
| Four command prompts | `.sentinel/suite/plugin/suite/commands/<prompt-id>.md`; reusable text, not registered slash commands |
| Four evidence patterns | `.sentinel/suite/plugin/suite/patterns/<pattern-id>.md` |
| Validated catalog | `.sentinel/suite/plugin/suite/catalog.json`; preserves the package-shaped source subtree |
| Source/projection inventory | `.sentinel/suite/inventory.json`; source root/version, catalog and file hashes, destinations |
| Optional MCP review fragment | `.sentinel/mcp.json`; inert configuration text, not a host registration |

There are no packaged agent templates or native seats to install. The separate
OpenRig resource-projection helper continues to project its monitor skill into
generated AgentSpecs; this project installer does not change those resources.
Offline evaluation inputs and the scorer remain package tools, not host agents.

Suite-internal links remain usable in the neutral subtree. Active skills point
to the project's suite copies; supporting documentation links resolve to checked
absolute files in the source package. The inventory records that package binding.
Keep the reviewed package location available, or preview an update when it moves.
This installs the instruction suite; it is not a self-contained copy of the wiki.

### Prepare an optional MCP entry

Add an absolute path to the separately installed `sentinel-mcp` executable and an
explicit receiver mode. For a reviewed shared receiver, for example:

```sh
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 --suite full \
  --mcp-command /absolute/path/to/venv/bin/sentinel-mcp --mcp-mode shared
```

The fragment uses the fixed numeric loopback URL and exact project/namespace
from setup, with `--mode legacy` or `--mode shared`. Shared namespace identifiers
must satisfy the shared receiver's lowercase slug rule. Preparing the fragment
does not install the optional Python extra, check the executable's version,
contact a receiver or run the command. The [MCP guide](mcp.md) explains the
separate client registration and receiver-identity requirements.

No `.mcp.json`, `.codex/config.toml`, client registry or user-scope configuration
is modified. The consumer reviews the fragment and uses its supported
project-local registration mechanism separately. Existing client entries remain
outside this installer's ownership.

### Repeat, update and remove

Omitting `--suite` or MCP options preserves a previous choice, including calls
through the existing terminal interface. A fresh project defaults to core/no MCP.
Use `--no-mcp` to explicitly remove an unchanged owned fragment. Downgrading to
`--suite core` requires disabling any retained MCP selection explicitly.

Foreign file collisions and edits to owned skills, prompts, patterns or fragments
cause refusal. Unchanged files participate in stale-preview checks too. Apply
checks the reviewed preimages under the existing writer lock, writes atomically
per file and rolls completed writes back on a handled failure. A process crash
is not claimed to be a whole-directory filesystem transaction; inspect before
retrying an interrupted apply.

Preview `sentinel-project remove --repo /path/to/project`; add `--apply` only to
apply that reviewed removal. Removal deletes unchanged owned integration files
and preserves receiver configuration, journals, operator data and foreign files.
It does not remove manually registered client entries. OpenRig continues to own
native sessions, roles, queues and lifecycle controls. Installation, host discovery,
client registration and actual observation remain separate acceptance steps.

### Existing custom integrations

The current full-suite option is part of receiver initialization. It is not a
resources-only installer: without the existing onboarding ownership ledger,
`init` proposes its own `.sentinel/config.json`, roster and setup metadata.
It does not discover or adopt a custom receiver configuration elsewhere in the
project. Selecting Claude skills through `--harness claude-code` also selects
that mode's hooks. Keep a custom integration unchanged rather than applying this
plan solely to obtain instruction resources.

The proposed extension is a **resources-only operation in the existing planner**,
with skill destinations selected independently of hooks. It would reuse the
same ownership ledger, lock, preimage checks and rollback; limit writes to the
suite, skill entrypoints and optional inert MCP fragment. Its first increment
would support fresh resource adoption and updates to an explicit resources
profile. It would refuse existing receiver-init or ambiguous ownership records
before writes, even for identical overlapping files. Migration between profiles
requires a separate design. Resource verification/removal would require no
receiver setup. Explicit projection options would live in a versioned inventory,
with older inventories still readable through their existing lifecycle. This is
a design proposal, not a currently supported command or proof of custom-project
adoption.

### Source verification

Implementation commit `ca9b1844320a484d3980e801cd2693b7f93467a7` passed 20 focused
suite-installation cases and 15 existing onboarding cases on Python 3.12.11.
Checks cover captured-source provenance, collisions, edited/foreign content,
stale plans, rollback, selection preservation, projected links, inert MCP and
doctor consistency. Independent review found no remaining material blocker.
Ten optional Textual widget cases were skipped in that environment; a full-suite
installation through an actual harness client remains unverified.

A CLI preview against an empty fictional project emitted its complete file/hash
inventory without creating project files. Packaging inspection confirms the
helper, suite assets and directly referenced supporting docs are included by the
existing wheel/sdist declarations. These are source/fixture and declaration
checks, not a published artifact or live client adoption claim.
