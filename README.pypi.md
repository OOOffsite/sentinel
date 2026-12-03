# SENTINEL

*monitor the situation*

**Local, evidence-driven observability for OpenRig-managed agent fleets.**

Sentinel receives a defined OTLP HTTP JSON subset from the existing upstream exporter, retains allowlisted metadata in SQLite, and serves a loopback dashboard and read API. It distinguishes observed activity, declared topology, and simulation. Missing or stale evidence remains unknown.

This is a **Python package** for Python 3.11 or newer, with no third-party core Python runtime dependencies. Its commands are `sentinel-openrig` and `sentinel-project`; the optional `mcp` extra adds the `sentinel-mcp` adapter.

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

OpenRig remains the agent and queue authority. Sentinel does not launch agents or enqueue work. The separate legacy simulation never substitutes for real observations, and the current observation API does not establish directed messages between agents.

## Installation

Use a project-local environment for the **0.8.0a0 alpha prerelease**:

This version adds local namespace selection, guided setup, portable resources,
MCP reads, private exporter identity receipts and offline binding migrations.
Existing optional GitHub/desktop sources remain separate evidence domains;
shared mode does not yet expose every single-project source. Back up an existing
journal before upgrading. Changing bindings requires the explicit migration
workflow; package installation alone does not migrate them or restart a service.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install sentinel-openrig==0.8.0a0
sentinel-openrig --help
sentinel-project --help
```

Select optional dependencies deliberately:

```bash
python -m pip install 'sentinel-openrig[mcp,tui,project]==0.8.0a0'
```

`mcp` supplies the stdio adapter, `tui` supplies the Textual setup interface, and
`project` supplies full project-manifest schema checks. For an offline core
installation, use `python -m pip install --no-deps --no-index /path/to/sentinel_openrig-0.8.0a0-py3-none-any.whl`
after verifying the release checksums. Optional dependencies must be provided
separately in an offline environment.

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

## Compatibility and boundaries

**0.8.0a0 remains alpha software.** Observation/configuration contract **1.1.0**
and simulation contract **1.0.0** remain separate. OpenRig compatibility is pinned
to **0.7.21** and exporter commit `1beecce96befec880a93f60b11d83b44d7347620`;
verify the actual installed pairing before production use. An explicitly
epoch-migrated journal rejects older receiver startups. Reversing bindings adds
an inverse epoch and preserves later observations; it does not downgrade the
journal format or restore an older backup over new evidence.

The receiver binds to loopback and trusts the local OS account. It is not an authenticated remote gateway. A received observation is not proof of source reachability or complete history. The 128-seat implementation ceiling is not a validated capacity claim. Retention, remote security, and sustained throughput remain future work.

## License

Sentinel is licensed under **Apache-2.0**. The separately obtained upstream exporter has its own license and is not included in this distribution.
