# Sentinel specialist suite

Use the suite to help an assistant inspect one namespace, explain evidence gaps,
preview monitoring setup or review a proposed integration. It reuses Sentinel's
existing tools and contracts. It does not create a second agent controller.

This is **source development for the 0.8.0a0 candidate**. Source files, packaged
resources, client registration, project adoption and live telemetry are separate
steps. Nothing here installs a plugin, starts a server or grants service-control
authority. See [MCP setup](mcp.md) for the independently launched read adapter.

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

## Adoption and removal

Use the existing [guided setup](guided-setup.md) for project-local monitor/setup
files. That generator continues to copy only its established monitor/setup pair;
the specialist suite is an opt-in catalog for clients to consume. New skills
are shipped as plugin resources but are not silently written into projects or
global harness folders.

For a project-local client entry you explicitly added, removal means removing
that entry or its managed skill reference. Keep receiver journals and source
configuration unless a separate request authorizes changing them. OpenRig
continues to own native sessions, roles, queues and lifecycle controls.
