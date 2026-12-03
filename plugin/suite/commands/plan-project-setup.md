# Preview project setup

Reusable prompt text; it does not register a host slash command or install skills.
MCP retrieval takes zero arguments, supplies startup-bound context and performs
no read or setup action. A receiver binding does not supply a project directory
or permission to change it; obtain missing setup inputs from the task. This
request is plan-only; the existing setup skill owns the full workflow.

> Use the Sentinel setup role to preview project-local setup for `<project-dir>`,
> project ID `<project-id>`, namespace `<namespace-id>` and port `<port>`. The
> intended hook choice is `<none-or-claude-code>`. Verify that the available CLI
> supports this workflow, then use its shared initializer to produce a plan
> without applying it. Explain the exact planned files and hook command, existing
> settings preservation, interpreter dependency and validation/removal path.
> Distinguish local initialization from namespace-server registration and from
> fleet preparation. Do not apply the plan, install user-scope skills, replace
> OpenRig-owned hooks or start any service/agent. Report unsupported installed
> capabilities rather than substituting another installer.

Reuse [sentinel-setup](../../skills/sentinel-setup/SKILL.md).
The [guided setup reference](../../../docs/guides/guided-setup.md) explains the
shared CLI/TUI/skill engine. A plan is not installation or adoption evidence.
