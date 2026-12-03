# Guided project setup

Start with a local configuration you can inspect, then connect evidence one source
at a time. The CLI, terminal interface and `sentinel-setup` skill use the same
planning engine. You can change interfaces without changing the setup rules.

**Availability:** introduced in `0.8.0a0`; see the [release record](release-0.8.0a0.md)
for qualification and publication state. The `0.7.0a0` wheel does not contain
`sentinel-project init`, the TUI or independent hooks. Setup writes currently
support macOS and Linux.

## 1. Understand what you are connecting

Read [Sentinel and OpenRig](openrig-foundation.md) for the illustrated foundation.
OpenRig owns agents, queues, lifecycle and its native activity hooks. Sentinel
retains and presents observations from that foundation. Its dashboard can be
your primary observation view; OpenRig remains the control authority.

| Your aim | What to install | What establishes success |
| --- | --- | --- |
| Explore an empty monitor | Python 3.11+ and Sentinel | Configuration validates; receiver returns its project identity |
| Observe an OpenRig fleet | OpenRig, Node.js 22/24, pinned exporter | Correct rig identity, committed observations, fresh readback |
| Generate local setup | Sentinel 0.8.0a0 | Reviewed plan applied; configuration and owned files verify |
| Use the terminal wizard | Sentinel 0.8.0a0 with the `tui` extra | The same plan/apply workflow works in a terminal |
| Retain independent Claude Code hook metadata | Optional generated project hooks | A real harness event reaches the separate hook journal |
| Let an MCP client read Sentinel | Sentinel 0.8.0a0 with the `mcp` extra | A configured client reads a bound local receiver |

Installing a package is not proof that a daemon is running. A declared seat is not
a discovered process. A hook receipt does not prove task completion.

## 2. Install the setup tools

Create an isolated Python environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install 'sentinel-openrig[tui]==0.8.0a0'
sentinel-project --help
```

Use `python -m pip install sentinel-openrig==0.8.0a0` if you only need the CLI/skill.
From a reviewed source checkout, the equivalent extra is `.[tui]`. The core remains
free of third-party Python runtime dependencies. The TUI uses the pinned
[Textual](https://textual.textualize.io/) extra; it does not change the receiver.
Keep this environment available: generated hook commands use this interpreter's
absolute path. Re-run setup to review an interpreter change before removing it.

## 3. Choose the project and evidence source

Use the project you intend to observe, not the Sentinel source directory unless
you are deliberately observing Sentinel development. The directory must exist.

Choose a stable lowercase **project ID**, a **namespace**, and a free loopback
**port**. Project IDs begin with a letter and contain up to 63 letters, digits or
hyphens. Namespaces label this project's journal/exporter scope; this initializer
does not turn the receiver into a shared multi-project server.

Choose one hook mode:

- `none` is the default. Use OpenRig's existing native telemetry path.
- `claude-code` adds independent local lifecycle/tool-category hooks alongside
  existing project hooks. It does not replace OpenRig hooks or permission rules.

Codex CLI/Desktop skills can guide the same setup. This generator does not invent
or install a Codex native hook contract. Explicit desktop evidence remains a
separate source with its own publisher and identity binding.

## 4. Preview the exact changes

Replace the example directory and identifiers with your own values:

```bash
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766
```

For optional Claude Code metadata, add `--harness claude-code`:

```bash
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 \
  --harness claude-code
```

The command prints a plan and writes nothing. Review its file list, create/update
operations, before/after hashes and next commands. It refuses unmanaged file
collisions, edited owned integration files, invalid JSON and symlinks along the
managed paths. Repeating an unchanged successful setup produces no changes.

| Planned artifact | Purpose |
| --- | --- |
| `.sentinel/config.json` and `roster.json` | Receiver identity and an illustrative `project.observer` seat; bindings start empty |
| `.sentinel/setup.json` | Local generator configuration and a random session-hashing key |
| `.sentinel/installation.json` | Owned-file hashes and exact hook fragments for verification/removal |
| `.sentinel/.gitignore` | Keeps local configuration and runtime evidence out of Git |
| `.agents/skills/sentinel-setup` and `sentinel-monitor` | Project-local Codex-compatible guidance |
| `.claude/skills/...` | Equivalent project-local skills when Claude mode is selected |
| `.claude/settings.local.json` | Adds owned hook entries while preserving unrelated settings/hooks |
| `.sentinel/hook_capture.py` | Independent metadata collector, only in Claude mode |

Add `--suite full` to include all five specialist skills, four command prompts,
four patterns and their catalog/inventory through this same planner. The
[suite installation guide](specialist-suite.md#install-the-complete-suite-in-a-project)
lists the complete destinations and optional inert MCP fragment. Omitted suite
and MCP options preserve prior choices, including setup through the existing TUI.
The fresh-project default remains the monitor/setup pair.

For a project with a custom receiver/configuration layout, use the separate
[`resources` operation](specialist-suite.md#existing-custom-integrations) to
project the suite without initializing a receiver or selecting hooks. Its skill
targets are independent, and it refuses overlap with a legacy `init` ownership
ledger. Both operations reuse the same file transaction helpers.

Review the illustrative roster before native binding. Add real logical seats to
the receiver configuration using the existing roster contract; do not assume the
starter seat describes a launched agent.

## 5. Apply through your preferred interface

### CLI

Repeat the reviewed command with `--apply`:

```bash
sentinel-project init --repo /path/to/project \
  --project-id orbit --namespace orbit-local --port 8766 \
  --harness claude-code --apply
```

Apply checks file preconditions under a local writer lock and uses atomic file
replacement. On a write failure it rolls back its unchanged writes. Concurrent
operator edits remain preserved; a process crash can still require inspecting
partial files before retrying. The trusted local account is the security boundary.

### Terminal interface

```bash
sentinel-project tui --repo /path/to/project
```

1. In **Configure** (**F2**), set directory, project ID, namespace, port and
   optional hook mode. An existing owned setup preloads its saved identity.
2. Select **Preview** or press **Ctrl+P**. This opens **Changes** (**F3**).
3. Move through the change list with the arrow keys. The detail pane explains
   each file, its operation and hashes; hook rows show the exact command.
4. **Apply plan** becomes available only after preview. Changing an input
   invalidates that preview; preview again before applying.
5. Select **Apply plan**, then **Verify** (**F5**). **Readiness** (**F4**)
   separates file checks, command discovery and independent hook evidence.
   It never labels runtime integration verified from setup alone.
6. **Remove…** previews removal; review it before **Apply removal**.
7. **F6** opens the canonical JSON report; **Esc** closes it. **Ctrl+Q** exits.

![Actual Sentinel terminal change-review screen with navigation rail, selectable file and hook operations, detail pane and explicit Apply plan action, rendered from a synthetic project at 120 by 40 cells.](../../site/assets/integration/onboarding-review-wide.png)

*Real Textual output from a fictional project; no live fleet is represented.
[Full-size review](../../site/assets/integration/onboarding-review-wide.png)
· [Compact 80×24 setup](../../site/assets/integration/onboarding-configure-compact.png).*

The terminal workspace follows OpenRig's explorer/detail and keyboard-navigation
patterns. Its implementation uses optional Textual widgets over Sentinel's
Python planning engine. The [native OpenRig terminal companion](openrig-companion.md#native-terminal-companion)
is a separate source extension for reading coverage inside `rig tui`.

### Skill-guided setup

After initialization, use `sentinel-setup` in a harness that discovers the
generated project-local skills. The skill explains the same CLI plan and
verification flow. `sentinel-monitor` stays read-only. Neither skill grants an
agent additional permissions. Native trust and hook-review prompts remain under
the user's control; initialization does not bypass them.

## 6. Verify configuration before activating anything

```bash
sentinel-project doctor --repo /path/to/project
```

Expect `installation: installed`, `configuration_valid: true`, and an empty
`problems` list. `dependencies_on_path` only checks command discovery, not version
compatibility, sign-in, process health or telemetry flow. `runtime_verified`
remains false; this command cannot certify a live OpenRig integration.

Claude hook evidence will initially be `absent`. Start or resume Claude Code in
that project after reviewing its hook settings. A subsequent lifecycle/tool
event can create the local hook journal. Inspect bounded metadata with:

```bash
sentinel-project hooks --repo /path/to/project --limit 20
```

Supported events are `SessionStart`, `PostToolUse`, `PostToolUseFailure`, `Stop`
and `SessionEnd`. The collector discards prompts, transcript references, tool
arguments/results, raw session IDs and paths. It retains a salted session
reference, event type, static tool category, capture clock and receipt sequence.
It reads bounded input, never calls the network, returns no model context and
does not block work when capture fails.

The buffer retains at most 2,000 receipts; events older than seven days expire on
the next successful capture write. Reads do not prune or create a journal. This
is a lossy local evidence buffer, not Sentinel's planned durable cold archive.
Its 90-second freshness label means recent receipt, not a live agent heartbeat.

## 7. Start the receiver, then connect native telemetry

Initialization prints a receiver command but does not execute it. In a dedicated
terminal, intentionally run the generated command. For the example above:

```bash
sentinel-openrig serve --config /path/to/project/.sentinel/config.json \
  --db /path/to/project/.sentinel/journal.sqlite3 --port 8766 \
  --hook-dir /path/to/project/.sentinel
```

Omit `--hook-dir` when independent hooks are not selected. The optional hook
endpoint is `GET /api/v3/hooks?limit=20`; without the flag it returns 404. It is
project/namespace bound, uses the same local HTTP guard and performs no capture
on read. Hooks are currently inspected through this endpoint, the CLI and
terminal verification; they do not become dashboard fleet nodes, native metrics,
SSE invalidation notices or MCP tools.

Open `http://127.0.0.1:8766/`. An unknown/empty native roster is expected until
you follow [the native telemetry steps](openrig-foundation.md) and
[exporter operations](operations.md). Verify the immutable OpenRig rig/node
identities, exact exporter pin, namespace and checkpoint before binding seats.
Never infer a binding from a chat UUID, terminal title or nearby listening port.

## 8. Troubleshoot one evidence boundary at a time

| What you see | Next check |
| --- | --- |
| `init` is not a command | You have the older wheel; install reviewed development source |
| TUI extra missing | Install `.[tui]` in the same environment as `sentinel-project` |
| Edited/unmanaged file refused | Compare the existing file and ownership receipt; preserve your changes |
| Invalid existing hook JSON | Repair its syntax without replacing foreign settings |
| Dependency found but no observations | Verify actual OpenRig/exporter versions, configuration and operation |
| Hooks remain absent | Inspect project hook settings and interpreter path; reload/restart the harness as required |
| Hook state is stale | No recent receipt; this does not establish an idle or stopped agent |
| Hook state is invalid | Inspect binding/file integrity; no retained contents are trusted |
| Hook API returns 404 | Receiver was started without `--hook-dir` |
| Dashboard seats remain unknown | Check real exporter ingestion and verified node bindings; hooks do not replace them |

## 9. Remove integration without deleting history

```bash
sentinel-project remove --repo /path/to/project
sentinel-project remove --repo /path/to/project --apply
```

Removal deletes only unchanged owned integration files and the exact owned hook
fragments. Foreign hooks/settings remain. Edited owned files cause refusal so
you can reconcile them. Configuration, verified bindings, setup data, journals,
locks and checkpoints remain. No running service is stopped. Reinitialization
can restore the integration for the same project/namespace.

## Design and verification

See the [reuse decision](../research/DRTW-guided-onboarding.md),
[CLI specification](../reference/cli.md),
[hook evidence contract](../../contracts/hook-evidence.schema.json) and
[architecture](../wiki/architecture.md). Fixtures verify file ownership,
failure paths, privacy, bounded capture, local HTTP reads and the terminal flow.
Fixture success does not establish native harness activation on your project.
