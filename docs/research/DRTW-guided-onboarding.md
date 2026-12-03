# DRTW: guided project onboarding

Reviewed 2026-11-30. Consumer: Sentinel project setup and documentation.
Decision: reuse Sentinel's receiver contracts and preparation boundary, standard
JSON/filesystem operations, native Claude Code command hooks and Textual for an
optional setup TUI. CLI, setup TUI and skills call one planning engine. For native
OpenRig observation, reuse its existing terminal renderer through an explicitly
pinned companion source patch instead of embedding Textual or another terminal
framework into OpenRig.

## Candidates and evidence

| Candidate | Layer | Compatibility and cost | Decision |
| --- | --- | --- | --- |
| Existing `sentinel-project prepare` | Installed project | Generates separate worktrees/AgentSpecs; no in-place init or owned hook undo | Preserve; reuse configuration validation rather than overload fleet preparation |
| Python argparse, pathlib, JSON and atomic replacement | Standard library | Already used; no core dependency addition | Use for deterministic plans, CLI and ownership ledger |
| Python curses | Standard library | Terminal foundation, but would require custom forms, focus and testing infrastructure | Defer; more bespoke interaction code for this form |
| Textual 8.2.8 | PyPI / established TUI | Python >=3.9,<4; MIT; built-in widgets, keyboard navigation and headless pilot testing | Adopt as optional `tui` extra |
| prompt_toolkit 3.0.53 | PyPI | Python >=3.10; mature prompt/full-screen primitives; more composition needed for persistent plan/verify view | Defer; good lower-level alternative |
| Questionary 2.1.1 | PyPI | Python >=3.9; MIT; guided questions but less suited to persistent editable review | Defer |
| Rich 15.0.0 | PyPI | Python >=3.9; terminal rendering rather than complete form lifecycle | Reuse through Textual; no independent custom interaction layer |
| Existing `sentinel-monitor` skill | Installed project | Explicitly read-only; cannot own hook installation | Preserve and add a separate setup workflow skill |
| Claude Code native command hooks | Harness standard | Project-local JSON settings, existing event envelope, no extra agent protocol | Adapt with explicit optional metadata capture |

PyPI metadata was checked for exact versions/runtime constraints; Textual's
official testing guide was retrieved. Package metadata is not a security audit.
No comparable download measurements or full maintenance/security audit were
collected, so weighted numerical scores would be fabricated. The top three
choices for this task are existing Sentinel primitives, standard-library planning
and Textual's tested form interface. Optional dependencies keep the core small.

## Reuse the native OpenRig terminal foundation

Inspected OpenRig **v0.7.21**, exact commit
`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, on 2026-11-30. The TUI files were
unchanged from that base during this inspection. This resolves a different
question from the Python project-setup form: how to present Sentinel coverage
inside OpenRig's native terminal UI while preserving its navigation and control
boundary.

The inspected implementation is custom TypeScript/ANSI, not Ink or Textual.
`renderScreen(state, snapshot, options, inputLine)` is the render entry point over
the existing state/snapshot model, returning lines and hit targets. The same
instance-scoped dispatch path serves keyboard, mouse, command grammar and
control-socket navigation. The native explorer/master-detail layout, top command
bar and ambient footer are already established. Semantic color roles degrade
through truecolor, 256-color, 16-color and plain-text modes. `string-width` and
grapheme-aware helpers handle terminal cells; `yaml` supports structured input.
The package manifest names both direct runtime dependencies, even though the
package README's shorter dependency sentence mentions only YAML.

| Candidate | Evidence and fit | Decision |
| --- | --- | --- |
| Extend the pinned native renderer with a scoped Sentinel coverage view | Uses existing explorer selection, Overview, render models, semantic styles and width handling. Requires a reviewed source patch because this pin exposes no public TUI extension registry. | Adopt for the native observation companion; qualify exact-version behavior separately. |
| Keep Textual as an optional standalone setup interface | Shares Python planning/validation with CLI and skill workflows; existing headless tests exercise preview/apply/verify and narrow terminals. Does not run inside OpenRig. | Retain for project setup. |
| Embed or replace the native TUI with Ink/Textual | Neither framework is part of the inspected OpenRig TUI. Adds another rendering/input model and integration surface without a public host extension seam. | Reject for this bounded companion task. |
| Build a separate ANSI Sentinel fleet explorer | Would repeat native selection, command grammar, terminal-cell handling and accessibility/fallback work. | Defer; no demonstrated unmet need requiring a second fleet shell. |
| Use only links to the Sentinel browser dashboard | Avoids native source changes, but gives no contextual coverage summary in the selected rig's terminal view. | Keep as a complementary navigation path, not the complete native companion experience. |

Reuse has two forms here. Within OpenRig, reuse its actual rendering and shared
navigation implementation. Across the independent Python setup interface,
reuse clear context, deliberate commands and persistent feedback, while keeping
its plan/ownership logic in Sentinel's existing engine. Visual similarity alone
does not establish shared code or runtime integration.

The selected native design is a bounded coverage summary on the selected local
rig's Overview. It must preserve native identity, view state, controls and source
ordering; keep configured association distinct from node identity; and keep
unavailable or stale coverage explicit. It must not relabel hook receipts as
native activity or turn a coverage read into a control action. This decision
records the reviewed foundation and intended integration. It does not establish
that the candidate patch passed tests, shipped, or was activated in an installed
OpenRig daemon. The [companion guide](../guides/openrig-companion.md) owns that
version-specific installation and verification record.

No new adoption counts, security scores, maintenance scores or performance
measurements were collected for this comparison. Direct source fit and avoided
duplicate state/input machinery support the decision; they are not substitutes
for integration tests or an audit.

### Pinned implementation references

- [TUI package manifest](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/package.json): direct dependencies and TypeScript build.
- [TUI architecture and interaction guide](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/README.md): explorer/master-detail, command bar, footer and common input grammar.
- [Renderer](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/render.ts): `renderScreen`, rendered lines and hit targets.
- [View-state store](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/state.ts): instance-scoped state and shared dispatch.
- [Command registry](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/commands/registry.ts) and [grammar](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/grammar.ts): built-in commands and semantic action parsing.
- [Semantic theme](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/theme.ts): truecolor/256/16/plain fallbacks.
- [Terminal width helpers](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/tui/src/visual-layout.ts): bounded explorer width and grapheme-aware columns.

## Why a small project planner is needed

Existing preparation deliberately targets a new external fleet directory and
creates Git worktrees. It does not own arbitrary project files or merge hook
fragments. A bounded planner fills that gap: fixed file destinations, exact
before/after hashes, no writes during preview, explicit apply, writer locking,
edited-file refusal and ownership-scoped removal. It is not another launcher,
daemon, service manager, global harness installer or package manager.

Claude Code lifecycle events have a distinct source identity. Relabeling them as
OpenRig telemetry would falsify provenance. The new local hook buffer has its own
closed schema, binding, finite input/read limits and failure behavior. The
existing OTLP intake, observation contracts and native evidence remain unchanged.
Codex native hook installation is deferred until its supported project-local
contract is verified; skills and explicitly configured desktop evidence are the
documented paths meanwhile.

## Integration and rollback

Use `sentinel-project init` for a plan and `--apply` for reviewed local writes.
The Textual view calls the same engine. It invalidates a preview when inputs
change. Native hook settings preserve foreign entries and permission controls.
The collector retains only lifecycle/tool-category metadata; its local buffer is
bounded and is not the proposed hot/cold storage system. `remove` preserves data
and deletes only unchanged owned integration files. Hook reads are optional and
do not add source capture to an HTTP request.

## Verification boundaries

The complete specialist-suite increment reuses this same planning and ownership
engine, with an explicit full-suite selection and the existing bounded catalog
loader. A package-shaped neutral subtree preserves resource relationships;
project skill links are projected and supporting docs remain explicitly bound
to the reviewed package location. An optional stdio MCP review fragment reuses
the [existing MCP binding contract](DRTW-mcp-server.md), without adding client
registration or optional dependencies to core setup. The
[suite guide](../guides/specialist-suite.md#install-the-complete-suite-in-a-project)
records installation and remaining adoption boundaries.

Custom receiver layouts reuse that projection through an explicit resources
profile in the same planner. Skill destinations are selected independently of
hooks; the versioned inventory records context without becoming receiver
configuration. Exclusive ownership admission avoids borrowing overlapping legacy
init assets whose hash-only ledger cannot restore prior content. Removal retains
profile identity in the existing ledger/inventory, with no second undo store or
controller. This extends the selected primitives rather than introducing a new
installation framework; consumer adoption remains a separate verification step.

Full fleet preparation now reuses the existing `jsonschema` library, already used
by MCP and test tooling, through an optional `project` extra. `validate` and
`prepare` check the three canonical Draft 2020-12 contracts before semantic
checks or writes; missing dependencies fail with an installation hint. This
closes the older parser's acceptance of unknown fields and fractional interval
values without adding a dependency to the core receiver or local init engine.
The static browser builder uses pinned Ajv standalone output from the same
schema, with deterministic build inputs and no browser-side compiler/network.

Test setup purity, idempotence, foreign settings, edited files, identity changes,
symlinks/hardlinks, stale previews, interrupted writes, collector privacy and
bounds, route guards and real terminal-widget interaction. Test native harness
adoption separately before claiming a project's telemetry is connected.

## References

- [Textual widgets and testing](https://textual.textualize.io/guide/testing/)
- [Textual 8.2.8 package metadata](https://pypi.org/project/textual/8.2.8/)
- [prompt_toolkit](https://python-prompt-toolkit.readthedocs.io/en/stable/)
- [Questionary](https://questionary.readthedocs.io/)
- [Rich](https://rich.readthedocs.io/en/latest/)
- [Python filesystem operations](https://docs.python.org/3/library/os.html)
- [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)
- [Claude Code hook guide](https://code.claude.com/docs/en/hooks-guide)

The Claude documentation origin returned HTTP 403 to direct fetching during this
review; indexed reference text confirmed the selected event names/settings shape.
Collector/merge fixtures are measured implementation evidence. No live Claude
session was modified to turn that reference into an adoption claim.
