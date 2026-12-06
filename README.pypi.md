# SENTINEL

*monitor the situation*

**Local, evidence-driven observability for OpenRig-managed agent fleets.**

Sentinel receives a defined OTLP HTTP JSON subset from the existing upstream exporter, retains allowlisted metadata in SQLite, and serves a loopback dashboard and read API. It distinguishes observed activity, declared topology, and simulation. Missing or stale evidence remains unknown.

This is a **Python package** for Python 3.11 or newer, with no third-party core Python runtime dependencies. Its core commands are `sentinel-openrig` and `sentinel-project`. Optional extras support stdio MCP, an HTTPS observation gateway, OAuth remote MCP and a local Parquet archive.

**Sentinel 0.8.1a0 is an alpha prerelease.** Source qualification, checked
artifacts, registry publication and consumer adoption have separate verification
records in the [release guide](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/release-0.8.1a0.md).

**Actual fleet telemetry requires a separately installed OpenRig system and the pinned upstream exporter running on Node.js 22/24.** These integration prerequisites are not installed by pip. Sentinel can initialize configuration and show an empty monitor without them.

## Capabilities

- Inspect sampled presence and activity with explicit freshness rules.
- Associate immutable exported node IDs with operator-verified logical seats.
- Read local status, roster, snapshots, and cursor-based history.
- Use the shared fleet UI components for the live monitor and separately labeled simulation.
- Optionally project retained native transport receipts and rig-scoped health metadata through the additive v2 API, with explicit coverage limits.
- Retain metadata without prompts, transcripts, or message bodies.
- Validate project declarations and review plans for isolated worktrees and AgentSpecs.
- Serve two through eight explicitly registered local namespaces with isolated journals and a shared dashboard.
- Preview project-local setup, portable instruction resources and optional independent Claude Code hooks.
- Migrate verified bindings offline through recoverable configuration epochs while preserving historical replay.
- Let an explicitly configured MCP client read supported projections through the optional stdio adapter.
- Configure shared independent sources, hooks, intake diagnostics and bounded sustained invalidation streams.
- Retain explicit task roots/handoff successors, rig-scoped finite history, fleet hierarchy and admitted skill/plugin metadata as separate evidence domains.
- Preserve recovery receipts with independent revision history and original-clock freshness, using the existing source coordinator.
- Optionally expose permitted observations through admitted OIDC principals or externally issued OAuth MCP tokens, with per-namespace grants and revocation.
- Explicitly migrate ordinary observation history to a new local archive store and verify cold objects before hot-row eviction.

OpenRig remains the agent and queue authority. Sentinel does not launch agents or enqueue work. The separate legacy simulation never substitutes for real observations, and the current observation API does not establish directed messages between agents.

## Installation

Use a project-local environment and the exact reviewed **0.8.1a0** artifact.
The command below requires that version to be available on PyPI; consult its
release record when evaluating source before publication.

This version adds local namespace selection, guided setup, portable resources,
MCP reads, private exporter identity receipts and offline binding migrations.
Existing optional GitHub/desktop sources remain separate evidence domains;
Shared source, task, fleet and recovery capabilities require explicit configuration. Back up an existing
journal before upgrading. Changing bindings requires the explicit migration
workflow; package installation alone does not migrate them or restart a service.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install sentinel-openrig==0.8.1a0
sentinel-openrig --help
sentinel-project --help
```

Select optional dependencies deliberately:

```bash
python -m pip install 'sentinel-openrig[mcp,remote,archive,tui,project]==0.8.1a0'
```

`mcp` supplies the stdio adapter, `remote` supplies maintained OIDC/HTTPS
dependencies, and remote MCP requires both. `archive` supplies pinned DuckDB;
`tui` supplies Textual setup and `project` supplies full manifest validation.
Install only what the reviewed configuration uses. Offline installations need
verified local artifacts and separately supplied optional dependencies.

Git is needed for project preparation. No upstream binary or exporter is vendored.

## Documentation

Source, issues, release assets, and documentation are maintained in [OOOffsite/sentinel](https://github.com/OOOffsite/sentinel).

- [Getting started](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/getting-started.md)
- [Operations](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/operations.md)
- [Wiki](https://github.com/OOOffsite/sentinel/tree/main/docs/wiki)
- [API and contracts](https://github.com/OOOffsite/sentinel/tree/main/docs/reference)
- [Status and verification limits](https://github.com/OOOffsite/sentinel/blob/main/docs/STATUS.md)
- [Release notes](https://github.com/OOOffsite/sentinel/blob/main/CHANGELOG.md)
- [0.8.0a0 upgrade guide](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/release-0.8.0a0.md)
- [0.8.1a0 upgrade guide](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/release-0.8.1a0.md)
- [Gap integration operations](https://github.com/OOOffsite/sentinel/blob/main/docs/guides/openrig-gap-operations.md)
- [Gap delivery ledger](https://github.com/OOOffsite/sentinel/blob/main/docs/planning/openrig-gap-delivery-ledger.md)

## Compatibility and boundaries

**0.8.1a0 is an alpha prerelease.** Observation/configuration contract **1.1.0**
and simulation contract **1.0.0** remain separate. OpenRig compatibility is pinned
to **0.7.21** and exporter commit `1beecce96befec880a93f60b11d83b44d7347620`;
verify the actual installed pairing before production use. An explicitly
epoch-migrated journal rejects older receiver startups. Reversing bindings adds
an inverse epoch and preserves later observations; it does not downgrade the
journal format or restore an older backup over new evidence.

The receiver remains loopback-only under local OS custody. Optional remote
listeners enforce their own identity/access boundary; real provider/TLS/client
qualification is still required. Project-only reads exclude daemon-wide queue,
histogram and raw rig evidence. Catalog presence is not resource application,
declared edges are not message traffic, and queue completion is not accepted
proof. Native owner acquisition and mission acceptance remain unavailable.

Archive migration is offline, explicit and recoverable; it does not convert a
consumer journal during installation. Only ordinary observation rows move to
cold storage. The 128-seat ceiling and bounded archive implementation do not
establish production capacity, sustained throughput or live consumer adoption.

## License

Sentinel is licensed under **Apache-2.0**. The separately obtained upstream exporter has its own license and is not included in this distribution.
