# MCP and interactive reference verification

Development verification on 2026-11-30, isolated branch `codex/sentinel-mcp`.
The source baseline is parent commit `108ce18`. These checks do not qualify the
complete 0.8.0a0 namespace milestone or claim adoption in a live user client.

## Observed results

| Check | Result and scope |
| --- | --- |
| Complete Python fixtures | 171 passed on Python 3.11.15, including the initial 18 MCP checks and pinned exporter interoperability. |
| Final MCP fixtures | 19 passed after adding a slow-body deadline case; both slow headers and slow bodies are interrupted. |
| Complete Node fixtures | 124 passed; the optional browser test was run separately. |
| Interactive reference browser suite | 8 passed using installed Chromium/Playwright, including actual Swagger Execute across all five scenarios, keyboard skip/focus, accessible example selection, repository subpath and enforced CSP isolation. |
| Installed wheel | Core alone on Python 3.11: no MCP/jsonschema installed; missing-extra command fails clearly on stderr. Python 3.14.6 with `[mcp]`: real installed receiver plus current/legacy stdio clients, all seven tools and schema resources pass outside the checkout. |
| Complete installed runtime fixtures | 172 Python and 117 Node tests passed on Python 3.14.6 using an installed-wheel scratch copy. The explorer's eight source/browser checks are separate because Pages assets are not runtime wheel assets. |
| Source archive | Full documentation rebuild passes from the extracted sdist; vendor license/notices, manifest, examples and editable UML sources are present. |
| Dependency audit | 57 resolved development packages, zero known vulnerabilities returned by `pip-audit` on 2026-11-30; not proof of absence or of future resolutions. |
| Static site | 59 documentation pages, 63 HTML pages; links, anchors, assets and subpath paths pass. Checked-in API examples match regenerated canonical projections. |
| Independent visual review | Architecture/MCP diagrams and API desktop/390px layouts reviewed. Corrected schema contrast, distorted statechart, skip-link hash handling, unnamed example selector and low-contrast state markers. No observed page overflow or API network traffic. |

The seven architecture diagrams rendered with PlantUML 1.2025.9 and Graphviz
14.0.2. Each SVG has title/description metadata, captions, a text equivalent and
editable source links. The explorer adds an eighth UML state diagram.

Independent code review found transient HTTP 503 incorrectly classified as
nonretryable. The adapter now preserves retryability for 429/502/503/504, and a
failure-then-explicit-retry test confirms recovery without an automatic retry.

Logs and review screenshots are retained in the workstream handoff evidence;
the test sources below provide the reproducible acceptance checks. Tests do not
claim a load/capacity benchmark, remote-auth assurance, cross-browser coverage,
or live Claude Code/Codex registration. Linux Python 3.11–3.14 CI is configured
to install the optional extra; a local run is not that hosted CI result.

## Acceptance boundaries

- Real SDK stdio discovery, tools and resources in current and legacy modes.
- Real isolated Sentinel receiver, including expected project binding and
  unconfigured evidence; no production receiver or project contacted.
- Negative fixtures for inputs, identity/epoch changes, malformed JSON and
  schemas, redirects, proxies, media type, size, deadlines and concurrency.
- Optional package installation and dependency audit; core remains independent.
- OpenAPI examples from canonical schemas and real synthetic Store projections.
- Browser execution across fresh, stale, unavailable, replay and rejected states;
  no API network requests, keyboard/mobile checks and local source references.
- Editable UML diagrams and built Pages links, assets and repository-subpath paths.

See [MCP test source](https://github.com/OOOffsite/sentinel/blob/main/tests/test_mcp.py),
[API explorer tests](https://github.com/OOOffsite/sentinel/blob/main/tests/test_api_explorer.mjs),
[MCP DRTW decision](../research/DRTW-mcp-server.md) and
[API explorer DRTW decision](../research/DRTW-api-explorer.md).

## Publication and adoption

The code and docs are under development until merged and published by the main
workstream. Local tests establish their stated fixtures, not remote hosting,
operator capacity or live harness integration. Client-specific registration,
hooks, daemon/IPC/A2A integration, remote authentication and the namespace pilot
remain independent work with separate acceptance. Version files remain 0.7.0a0
until the parent completes its full release gate; this adapter is not in that
already-published artifact.

No Plane target or PM key has been established for this workstream. The canonical
repository docs and existing GitHub Pages wiki are its documentation surfaces.
