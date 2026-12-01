# Triage an evidence discrepancy

Reusable prompt text; it does not register a host slash command. MCP prompt
retrieval takes zero arguments, supplies startup-bound context and performs no
read. Preserve that binding; obtain the concrete symptom and relevant supplied
records from the task, or replace placeholders for manual reuse.

> Use the Sentinel evidence-triage role for `<symptom-or-conflicting-claim>` in
> project `<project-id>`, namespace `<namespace-id>`, using `<receiver-or-records>`.
> Determine whether the discrepancy is identity, admission/freshness, unsupported
> source coverage, discarded metadata or a failed read. Choose only the relevant
> bounded reads supported by that receiver mode. Preserve the original source
> and receipt times, domain limits and independent cursors. Return what is known,
> what remains unknown and the smallest useful next check. Do not reinterpret
> absent/stale evidence as idle or complete, query private content, repair a
> journal, activate a collector or begin background polling.

Role: [evidence triage](../../skills/sentinel-evidence-triage/SKILL.md).
Use [source to claim](../patterns/source-to-claim.md) for information-loss questions
and [read-only handoff](../patterns/read-only-handoff.md) for proposed owner action.
