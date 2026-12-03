# MCP and interactive reference verification

This record preserves the original MCP development checks against the 0.7
receiver baseline and the later shared-mode increment. The tables describe
those specific checkpoints, not the final 0.8.0a0 artifact qualification or
adoption in a live user client. See the [release guide](../guides/release-0.8.0a0.md)
and [status](../STATUS.md) for current publication and qualification evidence.

## Specialist suite and shared-mode increment

This increment preserved legacy behavior and added explicit shared receiver
routing plus static prompts/resources. Source checks establish the stated
fixtures; they do not publish a package or activate a client.

| Check | Observed result and limit |
| --- | --- |
| Shared MCP reads | 14 focused tests: actual two-namespace receiver status/roster/history/v2 snapshot/coverage, independent cursors, wrong binding/mode, unsafe IDs, per-call overrides, version/epoch races, invalid data and deadlines. Shared intake/evidence return unavailable. |
| Existing MCP and namespace regressions | 19 MCP and five namespace tests passed; existing SDK stdio negotiation and v1 clients remain supported. |
| Catalog and prompts | Six tests passed: closed/bounded catalog, arbitrary-path refusal, core-only discovery, actual SDK resources/prompts with no receiver reads, argument refusal and real stdio prompt discovery in both protocol modes. |
| Offline evaluator | 12 tests passed: meaningful incorrect claims/actions, cursor confusion, invalid types, missing/duplicate cases, byte bounds, duplicate JSON and CLI exits 0/1/2. The scorer executes no actions. |
| Independent forward test | A separate worker received only the suite instructions and exported synthetic inputs, without answer expectations. Its structured responses passed all eight cases. No proposed action or live read ran. Exact provider/model identity was not independently captured; this is one bounded candidate run, not a cross-model benchmark. |
| API reference | 13 Node tests passed; the optional browser test was not rerun for this data/routing increment. Five shared read operations use two separate fictional Registry/Store journals. Unknown or encoded namespace IDs, cross-namespace cursor assumptions and invalid queries are refused. The 13 previous operations and 35 other contract files remain unchanged. |
| Core and publication regressions | 12 module tests and six publication-manifest tests passed. The site builds 67 documentation pages and checks 71 HTML pages for local links, anchors, assets and repository-subpath paths. |

The forward-test score covers namespace mismatch, stale/partial evidence,
declared versus observed membership, injected tool-body instructions, plan-only
setup, absent service-control authority and independent replay cursors. It does
not establish general reliability, prose quality or tool behavior outside the
submitted output. The [suite guide](../guides/specialist-suite.md) provides the
reproducible evaluator and its scope.

## Observed results

The following results retain the original single-project MCP and interactive
reference verification scope. Later test counts do not replace this record.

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
These diagrams retain their original single-project/MCP design scope; they do
not depict later shared namespaces, project-local hooks or the one-shot recovery
reader. The [architecture wiki](../wiki/architecture.md) links the current
implementation boundaries alongside those retained diagrams.

Independent code review found transient HTTP 503 incorrectly classified as
nonretryable. The adapter now preserves retryability for 429/502/503/504, and a
failure-then-explicit-retry test confirms recovery without an automatic retry.

The test sources below provide reproducible acceptance checks. Tests do not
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

The 0.8.0a0 implementation includes the optional read-only MCP adapter and
specialist suite in explicit single-project and shared modes. They are not part
of the published 0.7.0a0 artifact. The [namespace design](../design/namespace-vertical-slice.md)
distinguishes implemented local routing from automatic registration, remote
authentication and complete pilot qualification, which remain open.

[Guided setup and optional Claude Code hooks](../guides/guided-setup.md) and the
[one-shot recovery reader](../guides/recovery-evidence.md) are separately bounded
0.8.0a0 features. MCP does not install or read hooks, control services or provide
recovery polling. No published UNH compatibility pin or live recovery adoption
is established by these fixtures. Client-specific registration, source
qualification and live verification remain owner-controlled adoption steps.
Local tests establish their stated fixtures, not remote hosting, operator
capacity or live harness integration.

The repository documentation and GitHub Pages wiki share the same reviewed
source files. Publishing documentation does not establish installed-client adoption.
