# Project-owned web entry

The unpublished 0.4.1.dev6 candidate supports one project-owned HTML entry while retaining Sentinel's installed components, assets, APIs and optional UNH loader. Without `--web-entry`, the installed `web/live.html` remains the default. There is no extra server, asset copy, directory mount or replacement dashboard.

## Prepare the actual entry

From the consuming project's root, using the reviewed package:

```bash
mkdir -p sentinel-ui
sentinel-openrig materialize-entry --output sentinel-ui/index.html
```

This creates only a new HTML file and prints its SHA256 and the packaged template's SHA256. Its parent must exist; existing files and symlinks are never overwritten. It does not start a monitor, enable UNH, change a manifest, or touch the configuration, journal, exporter or checkpoint. Keep the file in the consuming project's version control.

The entry uses the installed observed shell, `./assets/live-adapter.js` and `./assets/sentinel.css`. It also contains an inert integration hook:

```html
<template id="sentinel-unh-overlay">
<script type="module" src="./assets/unh-overlay.js"></script>
</template>
```

You can edit the title and surrounding project markup. Preserve this exact template once and the observed shell/asset references. It is the real activation location: with `--unh-overlay`, Sentinel replaces the template with its existing loader tag, including the validated configured `project_id`. Otherwise the template stays inert and makes no UNH request. The shared implementation and its six-second failure handling remain packaged; no overlay code is duplicated.

## Adopt explicitly

Add the entry path to the existing, separately reviewed monitor invocation:

```bash
sentinel-openrig serve --config /path/to/config.json --db /path/to/journal.sqlite \
  --port 8766 --public-origin http://127.0.0.1:8772 \
  --web-entry /path/to/project/sentinel-ui/index.html --unh-overlay
```

These are adoption instructions, not an instruction to launch another monitor. Preserve the current journal, configuration, exporter and checkpoint; the consuming project controls its existing process lifecycle. For a container, make the same reviewed file readable at the explicit container-side path and compare hashes across the mount. A host-only file that the running monitor cannot read is not adoption evidence.

The server snapshots the selected HTML before listening. Editing it requires a reviewed process restart to serve new bytes; there is no file watcher. Missing, symlink, special, oversized (over 256 KiB), non-UTF-8 or malformed integration entries fail startup rather than silently falling back to the wheel. Only that HTML is served, at `/`. Nearby files, local copies of `assets/`, arbitrary paths and directory indexes are never served. Review the selected HTML as executable application source; entry validation is not an HTML sanitizer or a security boundary against the trusted local account.

Host/Origin/Fetch Metadata checks, loopback binding, exporter-only POST restrictions and the exact route allowlist remain unchanged. The optional UNH script/frame permissions still apply only to the enabled live page. `--web-entry` alone grants no remote script/frame permission. The shared UNH service retains its own reviewed controls; its configured project is an initial filter, not an authorization boundary.

## Inspect source and runtime separately

The startup log names the resolved entry path, its kind (`package` or `project`) and its source SHA256. A successful `/` response provides:

| Header | Meaning |
| --- | --- |
| `X-Sentinel-Entry-Source` | `project` for an explicit entry, otherwise `package`. |
| `X-Sentinel-Entry-SHA256` | Exact input HTML bytes captured at startup. |
| `X-Sentinel-Rendered-SHA256` | Exact response bytes, after opt-in loader activation. |

Compare the source hash with the project file and the rendered hash with the downloaded response body. The hashes may differ with UNH enabled because Sentinel activates the inert hook. No source path is exposed in HTTP headers, and v1/v2 JSON response contracts are unchanged.

For `unh.project/1`, the consuming project can declare `overlay.entry: "sentinel-ui/index.html"` only when this is its actual served entry. The inspected UNH contract requires a non-hidden project-relative path: do not use `.uharness/overlay-snippet.html`, an unused copy, or an installed wheel path. The materialized file contains the real `unh-overlay.js` reference recognized by UNH's bounded source inspection. Source inspection alone establishes no runtime adoption: verify the server's source hash, rendered loader/project, browser behavior and current project telemetry separately before updating readiness evidence.

## Upgrades and rollback

The materializer never refreshes an existing file automatically. On package upgrades, generate a temporary entry, review differences and deliberately retain or update the owned source; verify it against the candidate before adoption. Removing `--web-entry` restores the installed entry on the next reviewed restart. Removing `--unh-overlay` disables the shared overlay without deleting the project file. No data migration, schema change, hook installation or global harness change is involved.
