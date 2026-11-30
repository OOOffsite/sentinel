# Sentinel coverage companion (isolated candidate)

This optional source patch adds a read-only coverage card to the existing OpenRig rig page. It is based on upstream OpenRig `v0.7.21`, commit `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, and the Sentinel `0.7.0a0` coverage contract. It is not an official OpenRig plugin: that version has no public UI extension registration seam. Installing Sentinel alone does not install this patch or activate the companion.

The card leaves topology, native rig and node IDs, controls, routes, native event delivery and query invalidation unchanged. It does not register desktop sessions as nodes. It distinguishes three counts with different scopes: nodes registered in the selected OpenRig rig, bindings configured in the associated Sentinel namespace, and metadata identities retained by Sentinel. No percentage, execution activity, message custody, or build-success claim is derived from those counts.

## Reproduce the isolated source patch

Use a new checkout, leaving the installed CLI and daemon untouched:

```sh
git clone --depth 1 --branch v0.7.21 https://github.com/mvschwarz/openrig.git openrig-sentinel-review
git -C openrig-sentinel-review rev-parse HEAD
```

Verify the result is exactly `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, then check and apply the downloaded patch:

```sh
git -C openrig-sentinel-review apply --check /absolute/path/to/openrig-0.7.21-sentinel-0.7.0a0.patch
git -C openrig-sentinel-review apply /absolute/path/to/openrig-0.7.21-sentinel-0.7.0a0.patch
```

The source checkout retains OpenRig's Apache-2.0 license. No package version or global installation is changed by these steps.

## Explicit activation

The companion is disabled unless the daemon is started with `OPENRIG_SENTINEL_COMPANION_CONFIG` naming an absolute local JSON file. The regular file is read once, before daemon initialization. Maximum size is 16 KiB; symlinks and duplicate keys are rejected. Invalid configuration fails startup with the fixed error `invalid_config`; it never silently selects a different target. There is no config discovery, hot reload, global setting write or credential field.

Example configuration using fictional values:

```json
{
  "schema_version": "1.0.0",
  "origin": "http://127.0.0.1:43199",
  "host_self_id": "host-fictional",
  "project_id": "acme-example",
  "namespace": "review-fixture",
  "rig_ids": ["rig_alpha"]
}
```

The operator must use the real durable OpenRig self-host ID, exact persisted rig IDs, and Sentinel's explicit project/namespace. `local` is a positional routing token and is rejected as `host_self_id`. Names, paths, process recency, listener presence and desktop metadata do not establish these identities. This config records a trusted association, not an identity join between the two systems. It is a trusted local operator file, not a multi-tenant path authorization mechanism.

After separately reviewing, building and selecting the patched distribution, an operator can pass this variable to that distribution's normal `rig daemon start` command for the intended isolated daemon. A source patch alone does not affect a globally installed `rig`; select the patched executable explicitly. The CLI's existing `buildDaemonEnv` preserves this variable. The patched `createDaemon` loads it; no programmatic-only injection is needed. This document does not launch, restart or change an installed daemon. Apply to a live installation only under the operator's deployment procedure and explicit scope.

## Request and failure contract

The browser requests only the same-origin `GET /api/sentinel/rigs/:rigId/coverage`. Existing `browserBoundary` and `hostReadThrough` remain ahead of the route. Non-GET requests, including the framework's HEAD fallback, cannot trigger a companion read. Query parameters, remote-host forwarding and arbitrary endpoint selection are refused. Unset config, an unknown or mismatched self-host ID, an unlisted rig, or a missing native rig produce no Sentinel request. The UI also suppresses the card until host selection is known and local. Rig-keyed queries consume cancellation signals and never reuse another rig's data.

For an authorized local rig the daemon requests exactly `/api/v3/coverage` from the configured `http://127.0.0.1:PORT` origin. No DNS, redirects, credentials, browser Origin, cookies or arbitrary headers are forwarded. The read has a 2-second absolute deadline, 8 KiB header limit and 64 KiB body limit. Only an uncompressed JSON response is admitted. Duplicate keys, opaque fields, unsafe numbers, invalid enums and project/namespace mismatches fail closed with fixed reason codes. Concurrent requests share one in-flight read; there is no background collection job or persisted companion cache.

Successful responses contain an exact selected-scope envelope, native registered-node count, `mapping_basis: configured_association`, and the closed Sentinel coverage projection. Responses carry `Cache-Control: no-store`. Failures contain only fixed codes; source errors, local paths and credentials are never reflected. The route never invokes native controls or emits native events.

The Sentinel projection has its own `evidence_revision`, independent of `observation_cursor` and `native_sample_id`, so source-only commits remain visible. `captured_ns` describes the projection read, not original source capture or execution. The card displays last-reported source states (including stale, unknown, waiting, partial and unavailable), with no build outcome. Detailed evidence remains in Sentinel. Visible cards poll every 10 seconds; background polling is disabled. The browser response frame expires after 30 seconds, checked every 5 seconds and on focus/visibility changes, independently of Sentinel's observation TTL. The displayed receipt age is browser-local, not native capture age. A failed read, expired frame or backward client-clock jump replaces the prior frame with unavailable. A disabled or unassociated companion has no card.

## Review and rollback

Tests use fictional loopback HTTP fixtures and the existing browser boundary/read-through middleware. They cover default-off behavior, exact host/rig/project binding, redirect refusal, timeout and byte limits, schema rejection, independent evidence revisions, remote/unknown host suppression, delayed old-rig cancellation and unavailable states. The existing digital twin renders the real rig page with a fictional companion fixture; its data is not live observation.

Reproduce the focused checks from this checkout with Node 22 or 24:

```sh
npm ci --ignore-scripts
npm run test -w packages/daemon -- test/sentinel-companion.test.ts
npm run test -w packages/ui -- test/sentinel-coverage.test.tsx
npm run build -w packages/daemon -w packages/ui
TWIN_ROUTE=/topology/rig/rig_alpha TWIN_THEME=dark npm run twin:build -w packages/ui
node test/capture-sentinel-companion.mjs /absolute/path/to/review-artifacts
```

The capture helper uses a fresh temporary Chrome profile under the artifact directory and a copy of the static twin with the coverage disclosure expanded and a fictional-data banner. It records the measured viewport width and overflow. On macOS headless Chrome the narrow capture uses 500 px, its minimum layout viewport; it does not claim a 390 px device test. Set `OPENRIG_TEST_CHROME` to the local Chrome executable if needed. If the system temporary volume is full, supply a short writable `TMPDIR` on the test volume separately from the profile; long paths can exceed Unix-socket limits. The normal production card starts collapsed.

The wider native regression suites require the repository's normal local native SQLite dependency build. The fixture companion tests themselves need no running OpenRig daemon, native session, real Sentinel database or credentials.

Rollback is to omit the config variable on the next operator-managed daemon start, or revert this isolated source patch and rebuild. It creates no database rows or native nodes and needs no migration. Existing Sentinel v1/native APIs and all existing OpenRig native APIs remain unchanged. Production acceptance still requires an explicitly bound real Sentinel/OpenRig test; fixture success does not claim deployment or live observation.

## Isolated validation record

The patch passed 104 targeted and native regression tests, final daemon/UI builds, and clean-base application. Rendered fictional fixtures at 1440 and 500 pixels had no horizontal overflow. This does not qualify an installed daemon/Sentinel pair.

[Reviewable patch](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/openrig-0.7.21-sentinel-0.7.0a0.patch) · [Wide fixture](https://oooffsite.github.io/sentinel/assets/integration/openrig-companion-wide.png) · [Narrow fixture](https://oooffsite.github.io/sentinel/assets/integration/openrig-companion-narrow.png)

The patch applies only to the exact upstream base above. Source installation and local activation are separate operator actions. The Python distribution includes this guide, not a modified OpenRig executable.
