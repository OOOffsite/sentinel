# DRTW: interactive public API explorer

**Date:** 2026-11-30. **Consumer:** Sentinel documentation and API explorer. **Question:** Which maintained renderer can expose the existing OpenAPI 3.1 schemas and deterministic request examples on GitHub Pages without connecting visitors to local daemons?

## Six-layer discovery

1. **Installed packages:** the existing Node manifest pins only `openrig-telemetry`; no API-reference renderer is installed. Python documentation uses `markdown-it-py`. Neither renders an interactive OpenAPI reference.
2. **Platform/stdlib:** browser `Response`, URL parsing and CSP provide the fixture boundary; Python JSON, SQLite and temporary files support reproducible examples. They do not provide an API documentation renderer.
3. **Installed skills:** DRTW, DocsMax and UI Studio guide reuse, publication parity and design review; none supplies an embedded API-reference component.
4. **Registry:** inspected npm metadata for Swagger UI, Scalar, RapiDoc, Stoplight Elements and Redoc, and their upstream documentation. Registry versions below are the versions observed during this review, not promises about future latest versions.
5. **Established patterns:** OpenAPI 3.1 with JSON Schema 2020-12; Swagger's request interceptor plus the documented Swagger Client `userFetch` option; static self-hosted assets; UML statecharts with separate regions for independent state dimensions.
6. **Custom code:** limited to repository-local schema rebasing, Sentinel-generated synthetic projections, the fixture-only fetch adapter and a brand stylesheet. The renderer, schema viewer, request form and response viewer are upstream Swagger UI.

## Candidates and weighted rubric

Weights: security **0.30**, adoption **0.25**, compatibility **0.25**, maintenance **0.15**, bundle **0.05**, each dimension scored from 0 to 5. Security and adoption are **unknown**, represented as a 0–5 range for every candidate; this review did not establish complete transitive CVE coverage or comparable adoption counts. Maintenance is provisionally 4/5 because each observed release was published in the preceding two weeks; release recency does not prove support responsiveness. Compatibility scores describe this task's integration fit. Only the adopted runtime bundle was measured; unmeasured bundle scores stay 0–5.

The resulting wide score intervals overlap. Ranking below is a **provisional feasibility decision**, principally based on the verified fixture extension and a bounded self-hosted distribution; the intervals are not an empirical claim that one product is safer or more popular.

| Candidate / layer | Version, release date, license | Compatibility / maintenance / bundle | Weighted interval, normalized to 1 | Decision |
| --- | --- | --- | --- | --- |
| **1. Swagger UI / L4** | `swagger-ui-dist@5.36.0`, 2026-11-23, Apache-2.0 | 5 / 4 / 4; OpenAPI 3.1, documented interceptor and custom fetch; 2,012,096 bytes of renderer JS + CSS | **0.41–0.96** | Adopt, pinned and tested. |
| **2. Scalar / L4** | `@scalar/api-reference@1.85.0`, 2026-11-26, MIT | 4 / 4 / unknown; documented `customFetch` and polished integrated client | **0.32–0.92** | Defer; credible fallback if Swagger's request extension changes. |
| **3. RapiDoc / L4** | `rapidoc@15.0.0`, 2026-11-24, MIT | 3 / 4 / unknown; maintained web component, request forms; equivalent fixture boundary not verified here | **0.27–0.87** | Defer pending equivalent no-network proof. |
| Stoplight Elements / L4 | `@stoplight/elements@9.0.30`, 2026-11-21, Apache-2.0 | 2.5 / 4 / unknown; OpenAPI components; requires further integration-boundary investigation | **0.245–0.845** | Not selected for this bounded change. |
| Redoc / L4 | `redoc@3.2.0`, 2026-11-19, MIT | 2.5 / 4 / unknown; schema-oriented rendering; current try-it product/edition boundary needs verification | **0.245–0.845** | Not selected; do not assume older community-edition limitations still hold. |
| Hand-built renderer / L6 | No package | No maintained operation/schema renderer; would duplicate forms, JSON Schema navigation and response rendering | Not scored: fails reuse requirement | Rejected. |

Package unpacked sizes were also observed: Swagger UI 13,351,918 bytes; Scalar 52,319,923; RapiDoc 2,337,936; Elements 2,813,606; Redoc 4,637,972. **Those are package archive contents, not comparable browser payloads.** They are not used to fabricate comparative runtime-size scores.

## Top-three tradeoffs

| Option | Advantages for Sentinel | Costs / unresolved issues |
| --- | --- | --- |
| Swagger UI | Familiar operation forms, response and schema tabs; local browser distribution; request interceptor and custom fetch verified in an actual browser; Apache license matches project. | Roughly 2 MB uncompressed renderer; task-specific stylesheet required for Sentinel's dark palette; the underlying client hook must be reverified on upgrades. |
| Scalar | Purpose-built reference/client combination; current documentation explicitly exposes `customFetch`; likely less restyling. | Browser distribution size and isolation behavior were not tested; changing renderers now adds another dependency evaluation. |
| RapiDoc | Web-component integration and current upstream OpenAPI tooling; framework-independent embedding. | The original `rapidocweb.com` documentation URL redirected to unrelated content during review, so it was not trusted. Current upstream is `rapi-doc/RapiDoc`; safe custom-fetch integration remains unverified. |

## Adopted integration

Use [Swagger UI configuration](https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/) for `spec`, `requestInterceptor`, disabled `validatorUrl`, disabled query configuration and no persisted authorization. Use the [Swagger Client HTTP API](https://github.com/swagger-api/swagger-js/blob/master/docs/usage/http-client.md) `userFetch` request property to return an in-memory browser `Response`.

The exact adopted [Swagger UI source at v5.36.0](https://github.com/swagger-api/swagger-ui/tree/v5.36.0) was inspected to confirm operation execution passes the request through that HTTP client. A real-browser test then exercised the extension, rather than treating documentation alone as proof. No global `fetch` override is needed. The documented `wrapComponents` plugin API adds an accessible name to the pinned `ExamplesSelect` native select while preserving its upstream state and selection behavior; this narrow render wrapper must also be reviewed on upgrade.

The [API explorer](../../site/api/index.html) loads local scripts and styles. A prebuilt specification has only internal JSON references. It does not fetch the canonical server URL, remote schemas or remote validators. `connect-src 'none'` is an independent browser backstop. The fixture adapter rejects unknown origins, credentials in URLs, unsupported methods and undocumented paths, and has no network fallback.

Examples are computed with Sentinel's existing `Store` against a temporary synthetic journal and fixed clock, then validated against canonical schemas. This reuses the actual freshness, admission and replay implementation. Arbitrary ingest validation is deliberately not reimplemented: only empty no-record examples and fixed error paths are supported. Optional source evidence is disabled in the example dataset and reported as such.

The editable walkthrough diagram uses UML state notation via PlantUML. Product architecture diagrams and the walkthrough distinguish observations, invalidations, source freshness, control decisions and agent messages; an arrow does not invent telemetry.

## Provenance and upgrade procedure

The npm artifact is `https://registry.npmjs.org/swagger-ui-dist/-/swagger-ui-dist-5.36.0.tgz`, with integrity:

```text
sha512-Lt6/Kb0gXmLdiabLhvso4VdJP9V7qJWB0zh0gzeXUV3+CMOTzMmvpJRSXN7EAjfwixwmoi9ezDbLHiexC7lA9A==
```

Only the unmodified `swagger-ui-bundle.js`, `swagger-ui.css`, Apache license and bundle notices are vendored. Exact byte lengths and SHA-256 hashes are in the [vendor manifest](../../site/assets/api/vendor-manifest.json). The page uses subresource integrity for the renderer script and stylesheet. There are no runtime npm packages or CDNs to install for visitors. Vendoring is not proof of a clean transitive security audit.

1. Review the upstream release, license/notices and available security advisories before changing the pin.
2. Download the exact npm artifact in a task-local build directory, verify registry integrity, and replace only the required distribution files.
3. Update the manifest, SRI attributes and version references. Regenerate the local contract bundle.
4. Run the unit/schema checks and the real-browser network-isolation test. Review desktop, mobile, keyboard and schema-expanded views.
5. Build the complete Pages site and verify published links. Preserve the raw OpenAPI download and readable HTTP reference as the noninteractive alternative.

The safe fallback is the existing static [HTTP API reference](../reference/api.md) with raw schemas; do not work around a renderer failure by enabling public requests to loopback. If changing the renderer, repeat the feasibility comparison and prove the replacement's fixture boundary before publication.

## Verification evidence and open follow-ups

On 2026-11-30, all eight tests in `tests/test_api_explorer.mjs` passed with the installed Playwright and Chrome. The browser case exercised all five scenario choices through the actual Swagger UI at a `/sentinel/` subpath, observed no outgoing API requests, verified the CSP connection block and checked a 390px viewport for horizontal overflow. It also verified keyboard skip navigation and an accessible name for the response-example selector. It saved local screenshots under `build/api-explorer/`. The builder validated all generated examples against JSON Schema and produced byte-identical artifacts across two independent temporary journals. These are isolated development checks; publication requires a verified documentation deployment.

- Repeat the full renderer dependency/security review on each version upgrade; current complete CVE/adoption metrics remain unknown.
- Review assistive-technology behavior beyond native labels, focus visibility and keyboard smoke checks before claiming accessibility conformance.
- Add richer configured-source examples only by reusing canonical project-bound synthetic collectors, without adding source tokens or live connections to Pages.
- Keep docs, diagrams, provenance and the published wiki/Pages reference in parity with accepted contract changes.

## Primary references

- [Swagger UI configuration](https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/), [plugin API](https://swagger.io/docs/open-source-tools/swagger-ui/customization/plugin-api/) and [pinned source](https://github.com/swagger-api/swagger-ui/tree/v5.36.0).
- [Swagger Client custom HTTP implementation](https://github.com/swagger-api/swagger-js/blob/master/docs/usage/http-client.md).
- [Scalar configuration](https://scalar.com/products/api-references/configuration), including `customFetch`.
- [RapiDoc current upstream](https://github.com/rapi-doc/RapiDoc), [Stoplight Elements](https://github.com/stoplightio/elements) and [Redoc](https://github.com/Redocly/redoc).
- [OpenAPI 3.1 specification](https://spec.openapis.org/oas/v3.1.0), [JSON Schema 2020-12](https://json-schema.org/draft/2020-12) and [PlantUML state diagrams](https://plantuml.com/state-diagram).
