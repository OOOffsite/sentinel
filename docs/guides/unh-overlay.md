# Optional Unified Live Harness overlay

The unpublished 0.4.1.dev4 candidate can mount the existing Unified Live Harness (UNH) UI in Sentinel's real live page. Standalone Sentinel remains the default. This is a browser integration, not a replacement monitor, exporter, queue, orchestrator or separate harness connection.

## Enable explicitly

Keep the existing configuration, database and exporter invocation. Add the flag only to the reviewed Sentinel monitor command:

```bash
sentinel-openrig serve --config /path/to/config.json --db /path/to/journal.sqlite --port 8766 --unh-overlay
```

The configured `project_id` is passed to the shared script before insertion. Sentinel never uses a hardcoded project, an empty scope or an all-projects fallback. This value selects the initial UNH project filter; it is not a locked authorization scope, and the shared service retains its project picker. The external dependency is exactly `http://127.0.0.1:4788/overlay.js`, served by the separately managed local UNH service on the browser's computer. Sentinel does not install, start or proxy that service.

Only the enabled live HTML response permits that exact script path and the loopback4788 frame origin in its Content Security Policy. `connect-src` stays same-origin. The simulation and API responses do not gain those permissions. Loading local executable JavaScript is an explicit trust decision for the development/admin environment; it is not suitable as an automatic public-site integration. The embedded service retains its own reviewed controls, authorization and cookie/CSRF boundaries. Sentinel sends no producer token, telemetry, prompt, transcript or control request to it.

The shared script owns its launcher, Shadow DOM, dialog, iframe, keyboard/focus behavior, reduced motion and controls. Sentinel only reserves footer space after a successful mount, so the launcher cannot cover existing controls or analytics. Failed loads reserve no extra space and do not mark Sentinel telemetry unavailable. A compatible pre-existing UNH v1 API is reused without downloading another script or taking cleanup ownership. Unsupported or failing pre-existing APIs are preserved. For a new load, a six-second deadline abandons the optional load; its late auto-mount completion is destroyed. Reload the page to retry after starting or recovering UNH. A rendered overlay is not proof of `unh.project/1` adoption, native session activity or upgrade readiness.

## Explicit local port publication

When a consumer needs a project-relative application entry for source inspection, use the [project-owned entry](project-web-entry.md) workflow. It reuses this loader and its existing opt-in behavior; an unused copied snippet is not runtime adoption.

When a container or local tunnel publishes Sentinel on another loopback port, add its exact browser origin:

```bash
sentinel-openrig serve --config /path/to/config.json --db /path/to/journal.sqlite --port 8766 \
  --public-origin http://127.0.0.1:8772 --unh-overlay
```

The bind address stays `127.0.0.1`. Only explicit HTTP origins with a port on `127.0.0.1`, `localhost` or `[::1]` are accepted. Remote hosts, wildcard bind names, userinfo, paths, queries, fragments and invalid ports are rejected. The declared origin adds only its exact Host/Origin values to the existing local request allowlist. Forwarded headers are not trusted. Browser cross-site restrictions and exporter-only POST checks remain intact. The flag supports an already authorized local publication; it does not create a forwarder or claim another project's listener.

## Compatibility and rollback

Both flags are process options, outside the checkpoint-bound configuration. Observation/configuration1.1.0, simulation1.0.0, initialization1.0.0 and native evidence schemas remain unchanged. Removing `--unh-overlay` restores default same-origin serving with no overlay request. Removing `--public-origin` removes the added publication origin. Preserve the journal, checkpoint, namespace and bindings throughout adoption or rollback.

The dev4 package does not add missing telemetry. Retained transport and bounded rig health use the existing dev3 `/api/v2/snapshot`; v1 deliberately excludes native evidence. Address-only receipts cannot become seat links or cross-pod traffic. Project-unbound mission metadata, accepted outcomes and build verdicts remain unavailable.

## Verification scope

Source/HTTP tests cover default-off behavior, exact scope, error/deadline/late completion, version rejection, fixed origins, unchanged configuration/journal, publication validation and request guards. Real-browser checks cover shared service present/absent, project-picker scope, open/Escape/focus return, reduced motion and reserved launcher bounds at desktop/narrow sizes. Package installation and per-instance adoption require their own receipts; no public publication is implied.
