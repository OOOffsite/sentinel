# Interactive API explorer

[Open the API explorer](../../site/api/index.html) to browse Sentinel's real OpenAPI operations, JSON Schema models and example responses in Swagger UI. **Try it out → Execute** runs a deterministic synthetic fixture in the browser. It does not contact a receiver, collect telemetry or alter a journal.

The [canonical OpenAPI document](../../contracts/openapi.json) remains the authority. The explorer bundles its repository-local references, adds operation groups and examples, and substitutes the reserved `https://sentinel-fixture.invalid` server. The API version comes from that document at build time. The [sandbox document](../../site/assets/api/contract.json) is a presentation artifact, not a new receiver contract.

## Inspect a request

1. Select **Fresh · within TTL** and expand **Observation → GET /api/v2/snapshot**.
2. Open **Schema** to inspect the observation and native-evidence envelopes. Open **Example Value** to inspect the synthetic response.
3. Choose **Try it out**, then **Execute**. The response includes an `x-sentinel-fixture` header. The page announces that no request was sent.
4. Select **Stale · TTL elapsed** and execute again. Native evidence becomes `stale`; expired seat fields become `unknown`.
5. Select **Unavailable · journal failure**. A snapshot request returns HTTP 503 instead of an empty success.
6. Select **Replay · retained cursor**. A snapshot request uses retained cursor `3` by default. Enter `at=0` to inspect the empty historical boundary. The fixture supports retained cursors `0` through `3`.

Scenario changes apply to the next execution. An earlier response remains visible until a new execution replaces it. Response headers record the scenario that produced that response.

## Scenario state machine

![UML statechart of independent freshness and request-outcome dimensions](../../site/assets/api/scenario-state.svg)

This UML statechart separates evidence freshness from request outcomes. The five scenario labels are a documentation walkthrough, not a single product enum. Replay selects retained history without changing the current journal; rejection leaves the journal unchanged. A fresh sample can still have partial coverage, missing fields and unknown history.

The editable diagram source is `site/assets/api/scenario-state.puml`. Re-render it with PlantUML: `plantuml -tsvg site/assets/api/scenario-state.puml`. The diagram uses Sentinel's brand palette and remains a static accessible image with a text explanation.

| Scenario | Useful request | What to inspect |
| --- | --- | --- |
| Fresh | `GET /api/v2/snapshot` | Native `fresh`, working observed seat, unknown history completeness and unavailable immutable communication. |
| Stale | `GET /api/v2/snapshot` | Native `stale`; expired presence/activity become `unknown` after the 90-second fixture TTL. |
| Unavailable | `GET /api/v1/status` | HTTP 503 with `journal unavailable`; no fallback to old or empty success data. |
| Replay | `GET /api/v1/snapshot?at=0` | Historical mode, empty cursor boundary and explicit high watermark. `at` is an observation cursor, not a timestamp. |
| Rejected | `POST /v1/logs` | HTTP 403, `request_forbidden`, `guard`, `retryable: false`. Read operations remain available in this example. |

## Additional examples and limits

`GET /api/v1/history?limit=1` returns one retained observation with a continuation cursor. Request `after=1&limit=1` to read the next one. Invalid limits, repeated or unknown parameters, unsafe integer values and out-of-range replay cursors return HTTP 400.

The fixture deliberately leaves optional GitHub and Desktop sources disabled. `GET /api/v3/coverage` reports each domain as `disabled` with `not_configured`; the evidence and v3-events routes return HTTP 404. Their complete JSON Schema models remain available in the renderer. This is not an example of a healthy configured source. The roster and in-memory intake counts remain readable during the synthetic journal-failure scenario; disabled-source routes continue to return 404. See [independent source evidence](../design/evidence-sources-v3.md) for the configured-source behavior and revision rules.

`GET /api/v2/events` returns one finite SSE `snapshot` frame. It illustrates the wire format; it does not model heartbeats, reconnects, capacity limits, backpressure or an active connection. Actual invalidation events ask consumers to reread authoritative projections. They are not a replay log or evidence of agent-to-agent messages.

For intake, the default `{"resourceLogs":[]}` and `{"resourceMetrics":[]}` examples demonstrate a valid empty **no-record** acknowledgement. The fixture also demonstrates malformed JSON, invalid envelope, oversized body, guard rejection and journal failure outcomes. It refuses nonempty batches with an explicit fixture limitation. It does **not** duplicate Sentinel's exporter allowlist or claim to validate arbitrary OTLP. An acknowledgement is neither a newly inserted row count nor proof that an agent completed work.

The receiver's [HTTP API](../reference/api.md), [intake diagnostics](../design/receiver-intake-diagnostics.md) and [observation model](../wiki/observation-model.md) describe the actual behavior.

## Test an actual local receiver

The public explorer intentionally has no live-server toggle. Use the [getting-started guide](getting-started.md) to create a new isolated configuration and journal, choose a free loopback port and start an explicitly owned receiver. Then inspect it from a local terminal, for example:

```bash
curl --fail-with-body http://127.0.0.1:8766/api/v1/status
curl --fail-with-body 'http://127.0.0.1:8766/api/v1/history?after=0&limit=10'
```

Those commands are real local reads when a receiver exists at that port; they are not fixture requests. Keep the receiver's Origin, Host and Fetch Metadata protections enabled. A public documentation origin is not an allowed origin for a local Sentinel receiver. Do not add CORS exceptions or copy credentials into this explorer. Use the separately documented exporter setup for actual ingest validation.

## Build and verification

From a checkout with `requirements-dev.txt` and `requirements-docs.txt` installed:

```bash
python tools/build_api_explorer.py
python tools/build_api_explorer.py --check
node --test tests/test_api_explorer.mjs
python tools/build_site.py
```

The standalone builder uses Sentinel's projection code with a fixed clock and a temporary synthetic SQLite journal. It checks every generated projection against the canonical JSON Schema, emits only static public assets and removes the temporary journal. It neither starts a receiver nor reads a real project database. The site build regenerates the same contract artifacts for publication.

The site build first checks that committed examples still match the canonical
projection code. `--check` fails without rewriting stale assets; regenerate and
review them when a contract or projection changes. The explorer and its vendor
licenses are distributed in the source archive and GitHub Pages, not the runtime
wheel. Its Node/browser tests run in source CI; installed-wheel validation covers
the receiver and MCP runtime separately.

The Node suite verifies scenario semantics, pagination, schema-reference resolution, integrity hashes, isolation from the browser's network function, destination/method rejection and fixture-body limits. To run the optional real-browser check, set `SENTINEL_PLAYWRIGHT` to the absolute path of an existing Playwright ESM entry point. Set `SENTINEL_CHROME` only when using an existing compatible Chromium executable:

```bash
SENTINEL_PLAYWRIGHT=/path/to/playwright/index.mjs \
SENTINEL_CHROME=/path/to/chromium \
node --test tests/test_api_explorer.mjs
```

Without that environment variable the browser case is explicitly skipped. The browser test serves only task-owned static files on an ephemeral loopback port. It executes all five scenarios through Swagger UI, checks that no API request leaves the renderer, verifies the `connect-src 'none'` backstop, and checks mobile overflow under `/sentinel/`. Screenshots are written to `build/api-explorer/`. They are test evidence, not live telemetry.

## Maintenance

Swagger UI is pinned to `5.36.0` and vendored unchanged. Runtime assets have no CDN, remote validator, remote fonts or external schema fetches. Request testing uses Swagger's documented request interceptor and Swagger Client's `userFetch` hook. A narrow `wrapComponents` plugin supplies the response-example selector's accessible name. The page's Content Security Policy independently forbids connection APIs, form submission and framing via objects.

See the [DRTW decision](../research/DRTW-api-explorer.md), [vendor manifest](../../site/assets/api/vendor-manifest.json), [Apache-2.0 license](../../site/assets/api/swagger-ui-LICENSE.txt) and [bundled third-party notices](../../site/assets/api/swagger-ui-NOTICES.txt). Upgrades must repeat the browser isolation check and review the bundled notices. Hash verification is not a complete vulnerability audit.
