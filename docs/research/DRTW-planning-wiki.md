# DRTW: planning documentation in the project wiki

**Reviewed:** 30 November 2026. **Scope:** the [0.8 planning wiki](../wiki/namespace-pilot-acceptance.md). Reuse established documentation tools and recognized authoring patterns before adding infrastructure.

## Findings and fit

| Existing tool or pattern | Evidence and useful role | Decision and limit |
| --- | --- | --- |
| Repository wiki and existing Markdown builder | [Public documentation research](DRTW-public-documentation.md), [Pages workflow](../guides/github-pages.md); already supports Markdown, relative links, static assets and link validation | Reuse. No new generator, runtime dependency or remote mirror. |
| [Diataxis](https://diataxis.fr/) | Authoritative framework separates tutorials, how-to guides, reference and explanation | Use explanation for the plan; link exact contracts and procedures rather than duplicating them. |
| [C4 model](https://c4model.com/) | Authoritative architecture visualization guidance | Use a clearly bounded context view. This documentation does not claim a complete C4 model or deployed architecture. |
| [arc42](https://arc42.org/overview) | Maintained architecture template covers goals, constraints, context, decisions, quality and risks | Reuse relevant sections selectively; avoid a second competing specification. |
| [MADR](https://adr.github.io/madr/) | Maintained Markdown architecture decision records | Use decision status, context, options, consequences and supersession when actual decisions are made. Open choices remain open. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | W3C accessibility recommendation | Plan labeled controls, keyboard behavior, visible focus, contrast and reflow checks; this documentation run is not a conformance audit. |

These are complementary patterns, not interchangeable packages. No numerical ranking, current popularity score or advisory-audit claim is justified by this review. The existing builder is preferred because it already fits the repository and publication path. Frameworks guide the content; they do not justify a framework migration.

## References used by the plan

- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): authoritative contract vocabulary; preserve the project's declared schema versions.
- [WHATWG Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): one-way browser event transport behavior.
- [RFC 6455](https://www.rfc-editor.org/rfc/rfc6455): WebSocket protocol; authorization and durability remain application concerns.
- [SQLite write-ahead logging](https://www.sqlite.org/wal.html): concurrency and checkpoint constraints; no extrapolated throughput guarantee.
- [OpenRig AgentSpec at reviewed upstream revision](https://raw.githubusercontent.com/mvschwarz/openrig/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/docs/reference/agent-spec.md): native execution configuration; verify installed-version compatibility before use.

All ten external sources in this page returned HTTP 200 during the demonstration. That verifies reachability on the review date, not correctness of every assertion, long-term maintenance, package security or future availability. The local run report retains final URLs, response titles and body hashes. Vendor/upstream sources are preferred for the specific claims they govern.

## Integration and verification

The parent integrated this reuse record and four editable SVG illustrations into the canonical acceptance page, retaining the original diagram sources and reconciling newer scope, storage and release decisions. Each illustration also has adjacent explanatory text. A static selector concept illustrates the requested visual treatment; behavioral implementation remains future work. The source snapshot and run receipts stay separate from public inputs because they contain local operational context.

The existing site check validates generated local links, anchors, assets, duplicate IDs and repository-subpath paths. Rendered desktop/narrow inspection checks the actual output. Real PM keys, implementation PRs, commit hashes and deployment receipts are appended when they exist; missing identifiers remain explicit.

No new code-host/wiki service, custom event bus, diagram runtime or analytics dependency is required. Publish through the existing repository and Pages workflow after review. Return to the [planning page](../wiki/namespace-pilot-acceptance.md) or [wiki](../wiki/index.md).
