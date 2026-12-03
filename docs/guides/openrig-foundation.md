# Sentinel and OpenRig

Sentinel is an observability workspace above OpenRig. OpenRig runs and coordinates your native agent fleet. Sentinel takes supported evidence from that fleet, retains it, and gives you a dedicated place to inspect what was received, how recent it is, and what remains unknown.

You can use Sentinel as your everyday **observation UI** instead of keeping the OpenRig UI open for that purpose. Native agent lifecycle, queue operations, permission prompts and other controls still belong to OpenRig. The two interfaces share an OpenRig foundation; Sentinel has its own receiver, SQLite journal, read API and presentation layer.

This guide explains that relationship, the dependencies behind it, and the steps from an empty installation to a meaningful observation. It covers the **0.8.0a0 native observation path**, [guided setup](guided-setup.md) and optional [MCP adapter](mcp.md). See the [release record](release-0.8.0a0.md) for qualification and publication state. A source checkout, generated configuration or successful documentation example does not establish that your fleet is connected.

## Start with the two responsibilities

![Component diagram showing OpenRig UI and CLI controlling the OpenRig daemon, while a pinned exporter sends supported metadata to Sentinel's receiver, SQLite journal, read API and dedicated observation dashboard.](../../site/assets/diagrams/onboarding-layers.svg)

*Figure 1. Two views of one native foundation. Cyan arrows show observation interfaces or metadata flow; the lime arrow stays inside OpenRig's control boundary. Static architecture illustration. [Full-size SVG](../../site/assets/diagrams/onboarding-layers.svg) · [Editable PlantUML](../diagrams/onboarding/layers.puml).*

Think of the OpenRig side as the place where the work is operated. It owns native rig and node identities, agent sessions, queues and control actions. Its UI and CLI remain the authority for those operations.

Think of the Sentinel side as the place where evidence is read. Sentinel preserves metadata received through defined contracts, projects it into useful views, and keeps observed state distinct from declarations or simulated activity. A roster can say an agent is expected before an actual agent exists. A journal can show a retained sample after the source has become unreachable. Those differences remain visible.

| When you want to… | Use | Why |
| --- | --- | --- |
| Start, stop, inspect or operate a native agent session | OpenRig's supported CLI or UI | OpenRig owns the session and its lifecycle. |
| Assign native queued work or answer a native permission prompt | OpenRig's established workflow | Observation tools do not grant execution authority. |
| See the declared roster and retained seat observations | Sentinel dashboard | It combines declaration, mapping and freshness in an observation view. |
| Examine what Sentinel received earlier | Sentinel history and replay | Replay selects retained observations; it does not reconstruct unseen events. |
| Diagnose rejected, empty or accepted intake requests | Sentinel intake/coverage views | These are receiver outcomes, separate from inserted rows or producer delivery. |
| Read Sentinel evidence from an assistant | Optional MCP adapter | Seven bounded read tools reuse the local HTTP contracts. |
| Configure a real project and its observation workflow | Guided setup plus the operations guide | Preparation, source connection and verification are separate steps. |

“Above OpenRig” describes this responsibility boundary. It does not mean Sentinel reads OpenRig's private database, embeds every OpenRig control, or replaces the OpenRig daemon. Installing the Python package does not install or modify OpenRig.

## What technology they share

The common foundation is **OpenRig's supported native metadata**, carried into Sentinel by a pinned upstream exporter. The exporter already knows how to request supported metadata, maintain its cursor/checkpoint, sample seat information and retry transport. Sentinel reuses that work instead of adding another native-source collector.

The observation path is:

1. OpenRig exposes its supported metadata API.
2. The pinned `smota/openrig-telemetry` exporter reads bounded native metadata.
3. The exporter sends the documented OTLP HTTP JSON subset to Sentinel's loopback receiver.
4. Sentinel validates, allowlists, normalizes and deduplicates the supported fields, then commits metadata to SQLite.
5. The dashboard reads bounded projections. Server-sent events tell it when to read again.

This is interoperability through contracts, not a claim that the products use the same frontend framework. Sentinel's public GitHub Pages site is another separate surface: it serves documentation and an illustrative product preview. It does not connect visitors to their local fleets.

![UML sequence diagram showing exporter sampling from OpenRig, validated metadata committing before acknowledgment, then dashboard snapshot reads and SSE invalidation followed by another read.](../../site/assets/diagrams/onboarding-sample-sequence.svg)

*Figure 2. A sample, a committed row, an HTTP acknowledgment and a browser update are different events. [Full-size SVG](../../site/assets/diagrams/onboarding-sample-sequence.svg) · [Editable PlantUML](../diagrams/onboarding/sample-sequence.puml).*

In this sequence, a valid request can contain duplicates or an empty supported batch, so an HTTP success need not advance a journal counter. The SSE arrow is an invalidation hint, not a copy of the agent's message and not a durable event stream. The following snapshot read supplies the retained data the UI can display. A readable receiver does not by itself prove that OpenRig or the exporter is healthy.

## The terminal foundation is OpenRig's own renderer

OpenRig's terminal UI is a distinct implementation from its web UI. At **OpenRig v0.7.21**, exact commit **`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`**, the native TUI is a custom TypeScript/ANSI application. It is not an Ink application and does not run on Python Textual. Its package manifest declares `string-width` and `yaml` as direct runtime dependencies; those packages support terminal-cell measurement and structured configuration rather than providing a complete widget framework.

This matters when deciding what Sentinel should reuse. A familiar-looking terminal should preserve OpenRig's navigation and evidence vocabulary where it reads OpenRig state. Adding a second renderer inside the same native screen would create another focus, layout and input model to maintain. A bounded companion panel can instead use the existing render path and display an explicitly associated Sentinel coverage read.

### How the native TUI is composed

| Native foundation | Verified source behavior | What Sentinel can reuse |
| --- | --- | --- |
| Explorer and master-detail layout | The left explorer chooses scope; the content pane presents the selected resource and view tab. The explorer has a bounded width based on terminal columns. | Keep host/rig context visible while presenting observation details for that exact selection. |
| `renderScreen` rendering core | Upstream describes a pure state/snapshot-to-screen boundary. The entry point accepts view state, fleet snapshot, render options and command text, then returns rendered lines and hit targets. | Add a scoped observation summary through the existing renderer; keep network acquisition outside presentation. |
| Shared navigation state | `createViewState` exposes one dispatch path. Keyboard, command parsing, mouse hit targets and the control socket use the same semantic actions. | Preserve selection, navigation history, scrolling and command behavior; do not create a parallel state store for a companion card. |
| Command bar and registry | The parser derives command verbs from the built-in registry. Help and other command projections use that registry. | Follow the established command vocabulary when a native action is actually supported. The registry is internal source infrastructure, not a public Sentinel extension installer. |
| Ambient footer and notices | Native layout includes a status/footer area separate from selected-resource content. | Make availability and scope legible without turning a recent observation into a global health verdict. |
| Semantic ANSI colors | Named roles such as accent, warning, error and dim map to truecolor, 256-color, 16-color or plain-text output. `NO_COLOR`, a dumb terminal and no-color mode preserve readable text. | Reuse native semantic roles and explicit status words; never rely on a Sentinel-specific color alone. |
| Terminal-cell width | `string-width` and grapheme-aware helpers measure and truncate displayed columns. | Keep long identities and Unicode labels within the native viewport without splitting a grapheme. |

The corresponding pinned sources are [the TUI manifest](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/package.json), [renderer](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/render.ts), [view state](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/state.ts), [command registry](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/commands/registry.ts), [theme](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/theme.ts) and [column-layout helpers](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/visual-layout.ts). These are implementation evidence for this exact baseline, not a compatibility promise for a later upstream revision.

### Choose the terminal surface for the task

| Surface | Its task | Implementation and boundary |
| --- | --- | --- |
| OpenRig native TUI | Browse the fleet and use native OpenRig navigation/workflow | Existing TypeScript/ANSI renderer, shared view state and command grammar |
| Native Sentinel coverage companion | Show associated Sentinel coverage within the selected local rig Overview | Source-development patch against the pinned OpenRig tree; reuse its renderer and semantic styles, with separately bounded coverage reads |
| `sentinel-project tui` | Configure a project, review proposed local writes, apply explicitly and verify configuration or hook receipts | Optional Python Textual view over the same planning engine as `init`, `doctor` and `remove` |
| `sentinel-setup` skill | Guide an assistant through the same setup and verification steps | Calls the documented project commands; does not create a second installer or a native OpenRig controller |

The native companion and the setup TUI answer different questions: “what evidence is available for this rig?” and “what project-local configuration should I create?” Reuse the explorer/master-detail, deliberate command and persistent status language for coherent interaction. Keep the Python setup engine optional so a monitor or CLI-only installation does not acquire a terminal-widget dependency.

At this upstream pin there is no public TUI extension-registration API for installing the Sentinel view. The native companion therefore remains a version-specific source patch with its own review, build, activation and rollback procedure; `pip install sentinel-openrig` does not modify the installed `rig` executable. Its intended placement is the **selected local rig's Overview**, where identity and scope are already explicit. A source patch or a rendered fixture is not proof that a live daemon/TUI pair has adopted it. See the [companion guide](openrig-companion.md) for the current supported surfaces and validation boundary, and the [onboarding reuse decision](../research/DRTW-guided-onboarding.md#reuse-the-native-openrig-terminal-foundation) for the implementation tradeoff.

## Choose the dependency tier you need

Sentinel is distributed as a **Python package**. OpenRig and the native exporter are separate dependencies with their own installation and lifecycle. “Zero third-party Python runtime dependencies” applies to Sentinel's core package; it does not mean a real native fleet can be observed without OpenRig or Node.js.

| Tier | Required pieces | What it lets you do | What is still missing |
| --- | --- | --- | --- |
| Read public documentation | A browser | Browse guides, diagrams, schemas and synthetic API examples | No receiver, journal or live fleet connection |
| Run the core monitor | Python 3.11+ with SQLite 3.25+ support, Sentinel package | Create a configuration, serve a local dashboard, inspect an empty journal | Native source observations |
| Observe an OpenRig fleet | Core monitor, separately installed OpenRig, Node.js 22 or 24, pinned exporter | Collect supported native metadata into one isolated journal/namespace | Verified identity bindings and deployment-specific acceptance must still be completed |
| Prepare isolated project resources | Optional `project` extra (since 0.8.0a0) (JSON Schema validation), Git and a valid project manifest | Validate three canonical contracts and plan/apply isolated resources | Agent launch, provider access and live observation are separate; the historical 0.7.0a0 CLI has older shape checks |
| Query through MCP | Sentinel 0.8.0a0 with its optional `mcp` extra, compatible MCP client, running receiver | Discover contracts and make bounded read-only tool calls | No additional collection, hooks or service controls |
| Add optional evidence sources | Explicit source configuration and its supported prerequisites | Retain selected GitHub jobs or a trusted local Desktop report | These reports do not become native OpenRig nodes or prove worker liveness |

Python normally provides SQLite through its standard library. Check the actual interpreter used to run Sentinel if SQLite support or its version is uncertain. Git is needed for source checkout, the documented exporter checkout and project worktree preparation; it is not itself the telemetry transport.

The currently reviewed native pairing is **OpenRig 0.7.21** with exporter commit **`1beecce96befec880a93f60b11d83b44d7347620`**. That is a compatibility baseline, not a blanket promise for any installed daemon. Verify the installed CLI and test the exact source/exporter/receiver combination before relying on it. OpenRig's own supported runtime, harness, provider and terminal requirements still apply; follow its current documentation rather than treating Sentinel's Python requirements as the full fleet requirements.

### Check what is already installed

Use these read-only commands in the shell that will run the components:

```sh
python3 --version
python3 -c 'import sqlite3; print(sqlite3.sqlite_version)'
node --version
rig --version
git --version
```

Expected interpretation:

- Python must be 3.11 or newer, and SQLite must support the documented journal queries.
- Node should match the supported exporter range: 22 or 24.
- `rig --version` identifies the CLI available to that shell. It does not prove that the daemon or any agent is running.
- A missing command tells you which dependency to install; it is not a reason to reinstall or restart everything.

If OpenRig is not installed, begin with [OpenRig's getting-started guide](https://openrig.dev/docs/getting-started). Review its installation and setup effects, select its supported harness/provider configuration and complete its own readiness checks. Sentinel does not provide agent credentials, provider billing, terminal sessions or an alternative control-plane installation.

## Walk through a first native connection

Use a small isolated trial first. Keep the same project, namespace, configuration, journal and exporter checkpoint together throughout the trial. The names in examples are illustrative; choose real values deliberately.

![UML activity diagram showing dependency preparation, existing or new OpenRig setup, verified identity binding or explicit unmapped state, local receiver/exporter startup, evidence checks and preserved restart inputs.](../../site/assets/diagrams/onboarding-setup-journey.svg)

*Figure 3. First-use checklist as a workflow. An unknown view is a valid result when evidence is missing. No step silently launches agents. [Full-size SVG](../../site/assets/diagrams/onboarding-setup-journey.svg) · [Editable PlantUML](../diagrams/onboarding/setup-journey.puml).*

### 1. Decide what you will observe

Choose the intended OpenRig rig and the project whose work it represents. Record the authoritative daemon source URL and immutable materialized rig identity. Use OpenRig's supported inspection commands for the installed version. A human-readable rig name, repository folder or Codex chat ID is not a substitute for an immutable native node or rig ID.

Decide whether the trial may see daemon-wide queue metadata. The exporter's `--rig` seat filter does not necessarily scope every queue measurement to the same rig. If strict project separation is required, use the appropriate isolated daemon arrangement and verify that boundary. Each receiver configuration binds one project and namespace. Since 0.8.0a0, an [explicit local registry](../design/namespace-vertical-slice.md) can serve two through eight such configurations with separate journals; it does not add remote authentication or project-scoped upstream queues.

### 2. Install Sentinel in an isolated Python environment

The [getting-started guide](getting-started.md) gives both source and prerelease installation routes. Choose one route and keep the interpreter/environment explicit. This guide targets `sentinel-openrig==0.8.0a0`; check its publication record before installing.

After installation, run `sentinel-openrig --help` and `sentinel-project --help`. The first command operates the observation configuration and receiver; the second validates and prepares project declarations. Installing a package has not yet created a fleet, registered a node or started the receiver.

### 3. Create the observation configuration

Start with the small illustrative roster in the getting-started guide, or follow [guided setup](guided-setup.md) for the source-development generator. For a larger team requiring AgentSpecs, mission declarations and isolated worktrees, use [project preparation](project-setup.md).

A roster declares intended membership. The receiver configuration names one project and namespace and starts with empty identity bindings unless you supply verified ones. Review the generated files before applying them. Preparation success proves that files and declarations passed their checks; it does not prove that hooks fired or that native metadata reached Sentinel.

### 4. Establish identity before the first journal

If authoritative exported node-to-seat evidence is available, configure those bindings before creating the journal. The [operations identity procedure](operations.md#establish-identity) includes the `sentinel-openrig bind` command and its constraints. When pseudonymization is enabled, correlate the actual exported immutable identifier rather than guessing from a display name.

If identity cannot yet be verified, leave bindings empty. Unmapped evidence is more useful than a confident-looking false join. Once a journal exists, its configuration is bound to that history. Stop and plan an explicit migration or a deliberately new journal before changing identity; changing the config file is not a migration.

### 5. Start the receiver and attach the exporter

Follow the two explicit processes in [operations](operations.md): start one loopback Sentinel receiver, then one exporter from the exact pinned checkout. Use the same namespace, endpoint and persistent checkpoint. Do not start two exporters against one checkpoint or erase the checkpoint to make a retry appear successful.

Run foreground processes in terminals you own, or under an already reviewed service/multiplexer arrangement. Starting a receiver does not require restarting OpenRig or agent sessions. A generated launch command remains a command for the operator to run; it is not proof that a service manager adopted it.

### 6. Verify the path one boundary at a time

Check each fact independently:

| Boundary | Evidence to inspect | What that evidence establishes |
| --- | --- | --- |
| Configuration | Project, namespace, roster and intended endpoint | The declaration you selected |
| Running receiver | `/api/v1/status`, running version and expected identity | A receiver answered with that contract and journal identity |
| Intake | `/api/v2/intake` and fixed rejection reasons | Receiver request outcomes, not producer acknowledgment or inserted-row count |
| Retained observations | Snapshot/history and source timestamps | Metadata retained and admitted under the corresponding contract |
| Source coverage | `/api/v3/coverage` and exporter diagnostics | Reported source coverage/freshness within its documented scope |
| Presentation | Actual local dashboard, network responses and console | The running generation can render the relevant retained data |

Compare more than one observation where the source actually changes. A legitimately idle fleet may produce no new event history. Native samples can advance independently of the legacy observation cursor. Use the [observation model](../wiki/observation-model.md) and [HTTP reference](../reference/api.md) to interpret the relevant counters rather than requiring every counter to move together.

The [API explorer](api-explorer.md) helps you learn the response shapes using synthetic scenarios. Its “Try it out” responses are generated fixtures in your browser; they do not test the live receiver you just started.

### 7. Keep a repeatable restart and rollback path

Record the package version, exporter commit, verified IDs, selected namespace, process invocations and checkpoint location. Keep private values out of public documentation. Preserve configuration, journal and checkpoint across normal restarts so the next run continues the same history.

To stop a foreground trial, use Ctrl-C in its owned terminal. Stop only the companion/exporter processes you started. For upgrades, follow the [running-consumer procedure](operations.md#upgrade-a-running-consumer), including a consistent backup and verification of the actual running version and served UI assets.

## Read unknown, stale and unavailable correctly

![UML state diagram distinguishing an empty monitor, current retained evidence, stale retained evidence and an unavailable view, with transitions based on new usable evidence, freshness expiry and read recovery.](../../site/assets/diagrams/onboarding-evidence-state.svg)

*Figure 4. A conceptual reading aid. These labels explain the experience; they are not a replacement for each endpoint's exact enums. [Full-size SVG](../../site/assets/diagrams/onboarding-evidence-state.svg) · [Editable PlantUML](../diagrams/onboarding/evidence-state.puml).*

A new roster begins as a declaration. No usable sample means the corresponding observed state is unknown. A known identity plus an admitted, sufficiently recent source sample can support a current observation. When its freshness window passes, retained evidence becomes stale. If a read or rendering path fails, the view can be unavailable even while a native agent continues working.

Current evidence can legitimately report idle, waiting, input required or failure. “Current” describes freshness under a specific contract, not task quality or successful completion. A failed build job remains failed even if its report was just received. An assistant's reported completed turn is not independently accepted work.

Three signals that often look similar must stay separate:

- **A process exists:** operating-system evidence identifies a process; it does not establish useful work.
- **A terminal shows output:** the session displays text; it does not prove that structured telemetry advanced.
- **Structured telemetry advanced:** the relevant source sample/revision changed under its contract; it does not automatically establish a successful outcome.

Clock admission matters too. A future-dated sample can remain retained in history while its display field is unknown. A successful intake response, waiting for wall time, or re-reading the same sample does not automatically repair that admission decision. Consult the [clock recovery explanation](../design/future-clock-recovery.md) before altering configuration or history.

## Hooks, SSE, IPC, MCP and A2A have different jobs

The source-development setup workflow uses a shared planning engine for CLI, optional Textual TUI and a `sentinel-setup` skill. It plans project-local changes first, requires explicit apply, and keeps removal tied to owned files or hook fragments. The skill and TUI are interfaces to the same workflow. Neither should ask you to infer “connected” from a hook file or an open socket.

| Mechanism | The job it can perform | Sentinel boundary |
| --- | --- | --- |
| Project-local harness hooks | Emit narrowly defined lifecycle/tool-category/outcome metadata at the source | The source-development Claude Code adapter writes independent, bounded hook metadata. Existing hook fragments are preserved. Verify emissions separately from installation; hooks do not establish OpenRig presence. |
| OpenRig's supported metadata API | Expose native fleet facts the exporter understands | Existing native observation foundation. Sentinel does not inspect the private daemon database. |
| OTLP HTTP JSON | Carry the supported exporter subset into the receiver | Defined intake and allowlist; not acceptance of every OTLP payload or raw tool body. |
| SSE | Tell a browser that a retained projection may have changed | Implemented bounded invalidation notifications. Read back the snapshot; do not treat the stream as replayable history. |
| Local IPC | Carry local notifications under another application's own contract | A notification or successful socket write is not automatically a Sentinel journal observation. An explicit adapter contract is required. |
| MCP stdio | Let a model client request retained evidence | Optional development read adapter; no hook installer, collector, arbitrary URL access or service control. |
| A2A | Coordinate peer agents using an explicit protocol | No Sentinel A2A server is shipped in this baseline. Native addresses alone do not establish directed communication or message custody. |

The development Claude Code hook adapter retains lifecycle, tool-category and outcome metadata in a project-owned `.sentinel/hooks.sqlite3` journal under its independent `sentinel.hook-evidence/1` contract. Its bounded seven-day hot buffer is not an archive and does not implement the future cold-storage policy. It omits prompts, transcripts and raw tool arguments. Native hook installation for Codex CLI/Desktop remains unavailable until its supported contract is verified; OpenRig-managed harness hooks remain OpenRig-owned. Follow [guided setup](guided-setup.md) for the supported read and verification commands.

The existing native observation path can work without Sentinel adding harness hooks: OpenRig and its pinned exporter provide the supported source. Additional project-owned hooks can improve coverage where their adapter contract is implemented and verified. They do not replace source identity, clock handling, receiver validation or an explicit privacy policy. Prompts, transcripts, tool bodies and secrets do not belong in Sentinel's metadata path.

## Optional views and extensions

### Bring a small coverage view into OpenRig

The [coverage companion](openrig-companion.md) is an optional, separately reviewed source patch for an exact OpenRig baseline. It adds a read-only coverage card to OpenRig's existing rig page while leaving native controls and topology unchanged. It is not installed by `pip`, and it is not an official UI plugin. Its configured association between a rig and Sentinel namespace is not an automatic node identity join.

Use this option when a compact coverage summary beside OpenRig controls is useful. Use Sentinel's own dashboard for detailed retained evidence and its observation workflow. The two views can coexist because they read the same explicitly selected Sentinel coverage contract.

### Query the journal from an assistant

The [MCP guide](mcp.md) describes a client-owned stdio process that reads one explicitly bound local receiver. Startup fixes the project, namespace and endpoint. Its tool calls remain bounded and read-only, and source health or unavailable states stay visible in the returned evidence. Adding the MCP adapter does not upgrade the receiver or install the native exporter.

### Plan for the shared-server future

The [namespace pilot plan](../wiki/namespace-pilot-acceptance.md) covers the future shared server, registration, remote modes, wider source onboarding and storage qualification. Those are separate acceptance gates. The existing configuration-per-namespace model, local trust boundary and SQLite journal remain the baseline described here. Do not expose the loopback receiver as an authenticated remote service merely because the future design includes remote operation.

## Diagram maintenance and further reading

These diagrams reuse the existing Sentinel PlantUML theme and brand palette. The sequence, activity and state views use UML notation. The layer map is a component responsibility view informed by C4 boundaries, without claiming a complete formal C4 model. Every figure has an editable source, an accessible image description and a prose equivalent.

For local rendering, use PlantUML with Graphviz from `docs/diagrams/onboarding/` so the local shared-theme include resolves. The reviewed renderer is PlantUML 1.2025.9 with Graphviz 14.0.2. No remote rendering service, font download or active SVG content is needed. Recheck SVG accessibility metadata and the published page whenever a diagram changes.

The sources below define the interfaces and responsibilities used by this guide. They are reference material, not evidence that a specific running installation has passed acceptance.

- [OpenRig getting started](https://openrig.dev/docs/getting-started): OpenRig's own installation, fleet and operating prerequisites.
- [OpenRig telemetry](https://openrig.dev/docs/telemetry): supported native metadata surface.
- [Pinned exporter source](https://github.com/smota/openrig-telemetry/tree/1beecce96befec880a93f60b11d83b44d7347620): reviewed collection, checkpoint and transport behavior.
- [OpenTelemetry Protocol specification](https://opentelemetry.io/docs/specs/otlp/): transport and encoding vocabulary; Sentinel accepts its documented subset.
- [WHATWG server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): browser EventSource behavior and reconnection semantics.
- [MCP transport specification](https://modelcontextprotocol.io/specification/latest/basic/transports): client/server stdio transport semantics.
- [SQLite WAL documentation](https://sqlite.org/wal.html): journal concurrency and backup context.
- [Sentinel architecture](../wiki/architecture.md), [integration decision](../INTEGRATION.md), [contracts](../reference/contracts.md) and [security boundary](../SECURITY.md): the project's implementation-specific obligations.
