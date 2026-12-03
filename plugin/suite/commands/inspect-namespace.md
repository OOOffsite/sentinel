# Inspect namespace evidence

Reusable prompt text; it does not register a host slash command. MCP prompt
retrieval takes zero arguments, supplies startup-bound context and performs no
read. Use that bound identity in MCP; replace bracketed inputs only for manual
reuse or supply the remaining question from the task.

> Use the Sentinel namespace-inspector role to inspect the existing receiver
> at `<receiver-url>` for stable namespace `<namespace-id>` and expected project
> `<project-id>`, preserving any MCP startup binding and receiver mode. Answer
> `<observation-question>` with a bounded read of supported
> routes. Check bound coverage/status through MCP, or registry/status through
> authorized direct HTTP, before interpreting other data;
> do not select by display name, read another project's content or fall back to
> unscoped routes. State the receiver mode, selected identity, cursor/read time,
> observations and unknowns. If supplied records are the only available input,
> review them as offline evidence and state that no live read occurred. Do not
> register projects, start services, change bindings or operate agents.

Role: [namespace inspector](../../skills/sentinel-namespace-inspector/SKILL.md).
Use [identity before interpretation](../patterns/identity-before-interpretation.md)
and [freshness and admission](../patterns/freshness-and-admission.md) as needed.
