# Security

The core receiver remains a local observer under a trusted OS account. The published 0.8.1a0 alpha adds a separate optional authenticated gateway and OAuth MCP resource server. Package publication and fixture checks do not establish a live provider, production deployment or consumer adoption. See the [release record](guides/release-0.8.1a0.md).

## Operating boundary

- The receiver binds to loopback. Host, Origin, and Fetch Metadata checks reduce common browser-origin risks; they are not authentication.
- Ingestion accepts a specific exporter JSON subset. No secrets, prompts, transcripts, or message bodies belong in that telemetry.
- Keep journals, checkpoints, configuration, and identity bindings local. Back up deliberately.
- Static GitHub Pages output contains documentation only. Never publish a runtime directory or expose a receiver through Pages, a proxy, or an iframe.
- Pin and inspect the separate upstream exporter. Exact-version interoperability remains a production gate.

Remote access uses the explicitly configured [HTTPS gateway](guides/authenticated-gateway.md), which checks exact provider/subject admission, direct/team grants, opaque sessions, CSRF, revocation and bounded reads. Raw daemon/rig aggregates, fleet, archive and histories require a separate daemon grant; ordinary project grants receive restricted task and seat projections. The [remote MCP server](guides/remote-mcp.md) introspects externally issued tokens and exposes only fixed read tools. Neither starts the backend or changes OpenRig. Actual TLS/provider/client and multi-user verification remain qualification gates.

The credential wrapper injects separate producer/source tokens only into the pinned exporter's exact allowed request shapes. Private-file readers reject symlinks, special files and unsafe custody. Offline checkpoint and archive transitions preserve the original source; their explicit offline assertion is not proof that another process has stopped. Archive readers refuse missing/corrupt objects and exhausted bounds. No observer result establishes native task acceptance or owner authority.

## Reporting a vulnerability

Do not put sensitive payloads, identities, journals, or credentials in a public issue. Use GitHub private vulnerability reporting if it is enabled on [OOOffsite/sentinel](https://github.com/OOOffsite/sentinel/security). Its availability and a dedicated security contact have not yet been verified. If no private channel is available, request one in an issue without disclosing exploit or private details.

No response-time commitment or supported-version security policy is claimed for this alpha. The maintainer should verify the private reporting channel; package publication does not establish its availability.
