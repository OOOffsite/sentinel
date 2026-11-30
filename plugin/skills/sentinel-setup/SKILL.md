---
name: sentinel-setup
description: Guide project-local Sentinel setup, preview optional telemetry hooks, verify configuration, and remove owned integration files while preserving telemetry data.
---

# Guided Sentinel setup

Use the installed `sentinel-project` command as the shared authority. This skill
is a setup workflow; `sentinel-monitor` remains observation-only. These commands
are a development capability; check `sentinel-project --help` before assuming an
older package includes them.

1. Establish the project directory, stable project ID, namespace and unused
   receiver port. Read existing project instructions and hook settings. Keep
   OpenRig-owned activity hooks and permission controls intact.
2. Explain dependencies: Python runs Sentinel; OpenRig plus its pinned Node
   exporter provides native fleet telemetry. The optional TUI and MCP extras
   are separate. A missing command on PATH is not evidence of a stopped service.
3. Run `sentinel-project init --repo PROJECT --project-id ID --namespace NS`.
   It prints a plan without writing. Add `--harness claude-code` only when the
   user wants independent lifecycle/tool-category metadata. No Codex native
   hooks are installed by this generator. Never disguise hook events as OpenRig
   node activity or bind a node from a chat ID or friendly name.
4. Explain the planned files and hook command, whose interpreter is pinned to
   the environment running setup. Preserve existing hooks. Within the user's
   authorized setup scope, apply the reviewed arguments with `--apply`.
   Alternatively run `sentinel-project tui --repo PROJECT` for the same engine.
   Do not bypass native harness trust or hook-review prompts.
5. Run `sentinel-project doctor --repo PROJECT`. Report file validity, hook
   receipts, native receiver/exporter operation and independent work acceptance
   separately. Synthetic test events prove a fixture path, not adoption.
6. Follow the generated receiver command and the native exporter guide only
   within the user's service-start authorization. Initialization never launches
   a service, agent or exporter, and never changes global harness configuration.
7. For removal, preview `sentinel-project remove --repo PROJECT`, then use
   `--apply` within the user's removal request. Edited owned files cause refusal;
   reconcile them rather than overwriting. Journals and configuration are kept.

Claude Code hooks retain only a salted session reference, event name, static
tool category, receipt sequence and capture clock. They discard prompt,
transcript, tool input/output and filesystem paths. The seven-day/2,000-event
local buffer is bounded and lossy; it is not a cold archive or durable queue.

Full guide: https://oooffsite.github.io/sentinel/docs/guides/guided-setup.html
OpenRig foundation: https://oooffsite.github.io/sentinel/docs/guides/openrig-foundation.html
