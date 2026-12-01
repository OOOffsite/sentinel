# Hand off an observation without implying execution

Use when an observation requires another owner or an authorized implementation
workflow. Keep the handoff short enough to act on and include the evidence needed
to preserve scope.

- **Question and scope:** requested fact, receiver mode, project/namespace and
  any selected source binding.
- **Observed:** actual fields, source/receipt times, cursor/revision and relevant
  source or fixture references. Distinguish supplied records from live reads.
- **Not established:** missing identity, stale/unavailable data, unsupported
  projection, tests not run or absence of live adoption evidence.
- **Proposed next action:** concrete owner/workflow, affected scope and the proof
  needed afterward. Preserve already granted authorization without treating a
  recommendation as execution.

Separate creation of a plan, delivery of the handoff, acknowledgment, applied
change and verified outcome. Route a message only within the task's existing
communication authorization. The handoff itself does not start a service, send
work to an agent, change a registry, install a skill or approve native controls.

For a source change, preserve the [adopted boundary](../../../docs/INTEGRATION.md).
For project-local setup, reuse [sentinel-setup](../../skills/sentinel-setup/SKILL.md)
rather than inventing another installer.
