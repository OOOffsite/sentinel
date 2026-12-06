# Source coverage and compatibility

Sentinel preserves a selected, bounded metadata view of OpenRig. It is not a
mirror of every OpenRig API or a general-purpose OpenTelemetry backend. This
reference follows a value from its source, through the pinned exporter and
Sentinel's normalizer, to the projection a reader can actually query.

**Review basis: 2026-11-30, source inspection.** The compatibility audit inspected
the exact OpenRig/exporter revisions below and existing test sources. It did not
rerun those tests, activate a collector or establish live project coverage.
Hooks, MCP and private identity receipts were subsequently included in the
0.8.0a0 checkpoint; the source-review evidence below retains its original date. Consult [status and readiness](../STATUS.md)
and the relevant release record for distribution and executed-test evidence;
a package version, source commit and active deployment are different facts.

Start with [Sentinel and OpenRig](../guides/openrig-foundation.md) for the system
overview, [operations](../guides/operations.md) for the native collection path,
or [guided setup](../guides/guided-setup.md) for independent project hooks.
The adopted boundaries are [ADR-S01](../INTEGRATION.md) and the
[MCP reuse decision](../research/DRTW-mcp-server.md).

## 0.8.1a0 candidate additions

This heading preserves its existing link anchor. These additions now ship in the
**published 0.8.1a0 alpha**; see its [release record](../guides/release-0.8.1a0.md).

The baseline exporter audit below remains accurate for its original normalized
stream. Explicit optional domains now preserve additional data separately:

| Domain | Retained evidence | Boundary |
| --- | --- | --- |
| Task roots and handoffs | Admitted roots, authoritative handoff successors and finite transition pages | Queue done is not accepted proof; event/tenure pages remain rig-scoped. |
| Fleet/resources | Default rig graph, safe context metadata, explicitly admitted skill/plugin catalogs | Declared edges are not observed messages; missing context timestamps stay unknown. |
| Metric details | Histogram sum, bucket bounds/counts and supported failure dimensions | Off by default; source-global, not project attribution. |
| Shared sources | Same independent GitHub/Desktop collection and hook reads as single mode | Separate revisions and explicit registry1.1 configuration. |
| Recovery | Retained manager receipts and continuity/replay | No process, listener, health or progress inference; no service controls. |
| Archives | Verified Parquet observation rows with bounded cross-tier queries | Only ordinary raw observation rows leave SQLite; other domains remain hot. |

See [integration operations](../guides/openrig-gap-operations.md) and the
[gap delivery ledger](../planning/openrig-gap-delivery-ledger.md) for exact
commits and remaining live qualification. These additions preserve the v1/v2/v3
contracts; the new domain reads use v4 paths and independent schemas.

## Read the coverage labels correctly

| Label | Meaning here | What it does not establish |
| --- | --- | --- |
| **Supported** | This exact implementation reads, validates or projects the listed subset. | That a particular installation is configured, compatible, fresh or active. |
| **Unavailable** | A supported source/read failed or cannot currently supply trustworthy data. | An empty healthy result or an inactive agent. |
| **Unknown** | Available evidence cannot resolve the requested fact. | A negative answer such as no activity, no input request or no work. |
| **Unsupported** | The current receiver or adapter deliberately has no admitted implementation for that capability. | That OpenRig has no such feature. |
| **Deferred** | A possible integration needs the explicit acceptance work described below. | A promised release date or permission to collect the domain. |

There are four different kinds of missing data: a source route can exist but
remain unread; an exporter can read a field but omit it; Sentinel can discard an
emitted field during normalization; or Sentinel can retain metadata without
building a dashboard projection for it. Adding an MCP tool or UI cannot recover
information already discarded upstream.

![Component diagram tracing supported OpenRig metadata through the pinned exporter, Sentinel normalization and read projections, with a separate note distinguishing independent hook receipts.](../../site/assets/diagrams/onboarding-source-coverage.svg)

*Figure 1. Coverage is the intersection of source, collector, retention and
consumer support. [Full-size SVG](../../site/assets/diagrams/onboarding-source-coverage.svg)
· [Editable PlantUML](../diagrams/onboarding/source-coverage.puml).*

The native path is OpenRig metadata → exporter → accepted logs/metrics → SQLite
projections → HTTP/UI/MCP readers. Native transport/health uses a separate strict
payload. GitHub/Desktop evidence and project-hook receipts have their own source
identity and do not enlarge the native exporter contract.

## Exact compatibility baseline

| Component | Reviewed baseline | Why the pin matters |
| --- | --- | --- |
| OpenRig | CLI **0.7.21**, commit [`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`][openrig-pin] | Finite telemetry, node inventory and native scope semantics are source-version-specific. |
| Native exporter | `smota/openrig-telemetry`, commit [`1beecce96befec880a93f60b11d83b44d7347620`][exporter-pin] | Defines the actual source calls, emitted signals, enums, checkpoints and retry behavior. |
| Sentinel source references | Reviewed development checkpoint `7259581b6278fc946bb7accd3f7232533e2a6cda`, integrated as `aa58f7fb2a79e37b63f262d4db955ff83c2a4eb5` | Identifies the reviewed source lineage, including explicitly labeled development hooks and MCP. Integration is not package publication or runtime adoption. |
| Contracts | Observation/configuration **1.1.0**; native evidence **1.0.0**; snapshot v2 **2.0.0**; independent evidence envelope **3.0.0** | Route, contract and package version numbers are independent. See the [contract catalog](contracts.md). |

OpenRig and exporter links use immutable upstream commits. Sentinel code and test
links below point to the repository's **moving `main` branch**, so they may show
later changes rather than the exact reviewed checkpoint. The follow-on source
coverage fixtures were added after that checkpoint and are identified separately.

The optional native adapter checks the exact OpenRig version, its configured
immutable rig ID/name association and source boot before and after domain reads.
The finite exporter pin and its Node runtime must also be verified for the
installation. An installed CLI version alone does not qualify the entire path.
The [companion UI](../guides/openrig-companion.md) is another optional consumer;
its web/TUI source patches do not broaden collection.

## What the collector actually reads

**`--rig` does not scope queue transitions to a project.** It limits rig/node
inventory sampling. The pinned finite queue-transition API has no rig or node
filter; its accepted optional item filter is `qitemId`. Namespace labels do not
add immutable rig attribution to those records. Running an exporter per project
does not make that daemon-wide transition stream project-isolated.

| Reader and source | Fields or envelope used | Scope and bound | Current disposition |
| --- | --- | --- | --- |
| Exporter: `/api/telemetry/v1/queue-transitions` | Transition/item IDs, recorded timestamps, state, provenance and closure metadata | Boot-bound cursor or start position; at most 128 rows per read; optional `qitemId`; no rig/node filter | Supported narrow queue evidence; per-project attribution is not established. |
| Exporter: `/api/rigs`, with conditional `?archived=only` | Active IDs; archived inventory to distinguish absent configured/previous rigs | Up to 32 active and 512 archived rigs at the audited pin | Sampling input, not a retained project/rig catalog. |
| Exporter: `/api/rigs/:rigId/nodes` | Node/rig identity, runtime, session status, arbitrated activity/input state and `lastSwap` | At most 64 nodes per rig; matching rig identity required | Seat gauges and observed tenure changes only. |
| Native adapter: `/api/health-summary/version`, `/api/rigs`, `/api/telemetry/v1/events?start=latest&rigId=…` | Exact version, unique ID/name association and source boot | Boundary checks around native reads; boot must match the exporter checkpoint | **Finite events supply a boot-envelope check only. Their event rows are not projected.** |
| Native adapter: `/api/queue/outbox/list?rig=RIG_NAME&limit=100` | Retained delivery metadata | Rig-name query bracketed by immutable ID/name checks; at most 100 rows | Bounded transport evidence; reaching the bound marks partial/truncated coverage. |
| Native adapter: `/api/health?limit=100&scope_type=rig&scope_id=RIG_ID` | Exact rig-scoped findings and source-global assessment coverage | At most 100 rows; global and seat findings are rejected | Partial health evidence; global evaluation does not certify the rig. |
| Native missions | No mission endpoint is called | Configured mission IDs are declarations only | **Unsupported:** `mission_scope_unverified`, zero indexed rows. |

The [finite source implementation][finite-source] bounds rows, record/response
sizes and cursors. Cursors are boot-bound; `sequenceSpaceId` is null and
`historyCompleteness` is `unknown`. Its source projection excludes event payloads,
queue notes/bodies and current-owner joins. “Finite” describes bounded retained
reads; it does not mean Sentinel collects all finite streams.

The ordinary exporter owns queue checkpoints, pending replay and retry. Optional
native sampling shares the seat cadence, yields to pending upstream transactions,
uses bounded deadlines and makes one best-effort export without advancing the
queue checkpoint. Delivery failure can leave the last native projection waiting
or stale rather than creating a new unavailable-domain sample.

## Emitted fields versus retained fields

Every ordinary normalized record retains its kind, namespace, exporter instance,
observation time, signal name, value and narrow signal data. History adds journal
sequence and receiver receipt time. The receiver requires the configured
`openrig.source.namespace`, service name `openrig-telemetry-exporter` and a valid
exporter instance. Extra resource/scope attributes do not become arbitrary
retained metadata. See the [normalizer source][normalizer-source].

### Logs

| Exporter log | Retained by Sentinel | Omitted or unavailable | Reader consequence |
| --- | --- | --- | --- |
| `openrig.queue.transition` | Transition ID, normalized state label, coverage status, identity provenance, closure reason, boot and occurrence time | Optional qitem ID, replay flag, severity and repeated coverage attributes are discarded. Actor session and closure target are not exported. | History/recent-log evidence, without a queue-item graph, actor attribution or per-rig join. |
| `openrig.telemetry.gap` | Allowlisted gap code, decimal ID/from/through values, boot and occurrence time | Affected field, detailed counts and omitted/total summaries are discarded; unfamiliar permitted codes map to `unknown`. | A retained gap is visible; it is not a lossless upstream diagnostic report. |
| `openrig.telemetry.failure` | Failure stage, boot and occurrence time | Failure category, signal and item count are discarded. Raw exception text is not retained. | Stage-level failure evidence only. |
| `openrig.seat.tenure_change.observed` | Node ID, previous/new generation, fixed continuity marker, boot and time | Runtime on this log is discarded. No initial generation or intermediate changes are synthesized. | An observed `lastSwap` change between samples, not full tenure history. |

The finite event source's arbitrary bounded `type` field is not the same as
these four exporter log names. Neither the finite event history nor
`/api/telemetry/v1/nodes/:nodeId/tenures` rows are exported by this pipeline.

### Metrics and traces

| Exporter signal | Retained by Sentinel | Projection and interpretation |
| --- | --- | --- |
| Gauge `openrig.seat.activity` | One-hot 0/1 or null values, activity label, node ID, optional runtime and sample time | Snapshot resolves one current active state. Missing, expired, future, null or ambiguous samples become unknown. |
| Gauge `openrig.seat.presence` | One-hot 0/1 or null values, presence label, node ID, runtime and time | A non-running presence forces activity unknown. Running is process/session evidence, not task progress. |
| Gauge `openrig.seat.needs_input` | Valid nonnegative count with node/runtime/time | History retains the count; snapshot reduces it to yes/no/unknown. Missing authority is not a confirmed no. |
| Sum `openrig.queue.transition.observed` | Cumulative count, state, optional closure and interval start/sample time | Paginated history contains these non-seat records; no standalone aggregate dashboard series is implied. Not lifetime or daily totals. |
| Histogram `openrig.queue.state.duration` | **Only its count**, state/departure labels and start/sample time | Sum, bucket counts and bounds are discarded. **This is not duration analytics:** mean, percentile, elapsed time and a faithful histogram cannot be reconstructed. |
| Sum `openrig.telemetry.coverage.gap` | Count, allowlisted gap code and start/sample time | Cumulative gap metadata, not a complete loss ledger. |
| Sum `openrig.telemetry.failure` | Count, stage and start/sample time | Category is discarded; distinct upstream categories can normalize alike. Not a faithful stage/category breakdown. |
| Trace span `openrig.queue.state` | Nothing | **Unsupported intake:** `/v1/traces` returns 404. Configure the reviewed `logs,metrics` signal set. Upstream recorded-interval spans would not establish causal agent traces even if retained. |

Metric descriptions, units, temporality and monotonic flags are not persisted
after normalization. These omissions are why Sentinel must not advertise itself
as a full OTLP metrics/tracing backend. The upstream signal vocabulary is defined
by the [pinned exporter][exporter-pin]; Sentinel's accepted wire subset is defined
by the [HTTP reference](api.md#ingestion-routes).

### Enumerations are compatibility limits

The exporter recognizes runtimes `claude-code`, `codex`, `pi`, `omp`, `terminal`
and `stub`. Unknown/missing runtime remains omitted or null; the list is not an
inventory of every harness OpenRig can support. Presence is `running`, `exited`,
`stopped`, `detached` or `unknown`. Activity is `working`, `idle`, `needs-input` or
`unknown`, sampled from the server-derived `activityState.display` in
[node inventory][inventory-source], not inferred from terminal text.

Queue states are `pending`, `in-progress`, `done`, `blocked`, `failed`, `denied`,
`canceled` and `handed-off`. A reported queue state is source metadata, not
independent acceptance of its work. Preserve unknown labels when a future source
does not match the reviewed allowlist; do not silently broaden the contract.

## Native and independent evidence stay separate

| Domain | Retained facts | Deliberate limit |
| --- | --- | --- |
| Native transport | Pseudonymous outbox ID/from/to addresses; recorded and delivery timestamps; closed delivery state | Addresses are not immutable node identities. Recorded time is not independent dispatch proof. Body/content are excluded. |
| Native health | Pseudonymous finding ID, detector, category, severity, status, started/last time and freshness; source assessment coverage | Freeform summary, evidence content, recommendations and actions are excluded. Coverage stays partial; `evaluated_ns` is null because a source-global evaluation cannot establish rig-local health. |
| Native missions | Declared-total metadata and explicit unsupported reason | No verified project-bound mission rows or accepted-work index. A schema permitting `native_mission_index` does not mean the current adapter emits it. |
| Selected GitHub evidence | Exact selected repository/commit/workflow/run/attempt job outcomes | Separate evidence-v3 binding and revision. Not the whole workflow verdict, release acceptance or artifact verification. |
| Desktop reports | Explicitly selected, separately trusted reported-turn metadata | Report capture age differs from adapter read/receipt time. No automatic OpenRig node ownership, process liveness or native Desktop collection is implied. |
| Independent Claude Code hooks — since 0.8.0a0 | Lifecycle/tool-category receipts, including reported failure events, under source `claude-code.project-hooks`, schema `sentinel.hook-evidence/1` | Separate project-local journal. No prompt/transcript/raw tool arguments; no native OpenRig identity or accepted-work claim. The optional `sentinel_hooks` MCP read was added in 0.8.1a0. |

The [native adapter][native-adapter] validates a strict native payload separately
from ordinary observation history. Snapshot v2 carries its latest retained
sample with admission and freshness state, including when that sample is
inadmissible; it does not fall back to an older success. GitHub/Desktop follow the [independent source contract](../design/evidence-sources-v3.md),
not the OpenRig exporter pin. Independent hooks have their own
[schema](../../contracts/hook-evidence.schema.json) and
[read route](api.md#independent-hook-evidence--since-080a0); they require explicit
configuration. Their seven-day/2,000-receipt buffer expires records on writes,
has no archive, and does not advance observation/evidence-v3 cursors or SSE.

## Which reader exposes which projection

This table covers the audited observation pipeline and the explicitly separate
sources discussed here. It is not an exhaustive catalog of every development
API or a claim about integrations owned by another source adapter.

| Projection | HTTP surface | MCP tool (introduced in 0.8.0a0 unless noted) | Interpretation |
| --- | --- | --- | --- |
| Receiver/journal status | `/api/v1/status` | `sentinel_status` | Receiver identity and retained state; not source reachability. |
| Declared seats | `/api/v1/roster` | `sentinel_roster` | Planned membership, not discovered activity. |
| Seat and native snapshot | `/api/v2/snapshot` | `sentinel_snapshot` | Current/replay seat projection, 40 recent normalized logs and separate native sample. |
| Normalized records | `/api/v1/history` | `sentinel_history` | Paginated retained logs/metrics, including non-seat counters; limit 1–500. |
| Receiver intake outcomes | `/api/v2/intake` | `sentinel_intake` | Current-process request outcomes; not source event history or new-row counts. |
| Compact coverage | `/api/v3/coverage` | `sentinel_coverage` | Configured/observed/bound counts, identity and selected independent-source summaries; not every OpenRig capability. |
| GitHub/Desktop evidence | `/api/v3/evidence` | `sentinel_evidence` | Separate source bindings and independent evidence revision/replay. |
| Independent hook receipts — since 0.8.0a0 | `/api/v3/hooks` | `sentinel_hooks` since 0.8.1a0 | Explicit `--hook-dir` read, limit 1–250; absent route when unconfigured. No replay/SSE contract. |
| Change notifications | `/api/v2/events`, optional `/api/v3/events` | None | Committed-counter invalidation followed by readback; no durable event delivery or upstream stream forwarding. |

The [MCP adapter](mcp.md) preserves its original seven tools and adds hooks,
tasks, fleet and recovery in 0.8.1a0, for eleven fixed tools. It retains stdio
transport and allowlisted static contract/semantics resources. Data reads are bracketed by coverage
identity checks; receiver epoch/version must remain stable. It has no source
poller, cache, retry loop, SSE subscription, arbitrary URL/file tool or control
command. Schema-checked responses preserve uncertainty; MCP does not improve
their underlying source coverage. See [MCP architecture](../design/mcp-architecture.md).

## Freshness, identity and security scope

![Decision diagram checking declared versus observed identity, source support, admitted sample time, freshness and domain availability before choosing a bounded evidence statement.](../../site/assets/diagrams/onboarding-evidence-decision.svg)

*Figure 2. A readable endpoint, fresh receipt and available domain are separate
checks. [Full-size SVG](../../site/assets/diagrams/onboarding-evidence-decision.svg)
· [Editable PlantUML](../diagrams/onboarding/evidence-decision.puml).*

Read the axes independently:

1. **Identity:** receiver project/namespace, exporter instance, configured binding
   and source boot must describe the intended scope. Never join by display name,
   recency or matching timestamps. Queue records retain the attribution limit
   described above even when receiver identity matches.
2. **Admission:** future, regressing, unknown or retired boot/time samples can
   remain in retained evidence without being trusted as current. A newer failure
   must not revive an older successful value.
3. **Freshness:** source sample time, receiver receipt time and read time differ.
   TTL is a freshness boundary, not history completeness, retention or proof that
   an agent stopped. Rereading an old Desktop file does not freshen its turn.
4. **Domain coverage:** a fresh native wrapper may contain unavailable or
   unsupported domains. `available` transport means its bounded retained window;
   empty partial health does not mean healthy zero. Evidence-v3 states and native
   domain states use different vocabularies.
5. **Work outcome:** process presence, an activity estimate, a hook receipt,
   a reported result and independently accepted work remain distinct facts.

The receiver trusts the local OS account. Host/Origin/Fetch Metadata checks are
browser protections, not tenant authentication. MCP's project/epoch checks detect
restart/retarget races; they do not authenticate another hostile local process.
Source digests similarly do not authenticate an untrusted Desktop publisher.

Prompt, transcript, terminal content, tool arguments, message bodies, credentials
and private database reads remain outside this collection policy. A public GET
declaration does not establish side-effect-free behavior, safe content or
authorization to collect it. Bounded request sizes and reads do not establish
bounded lifetime journal growth, archival storage or production capacity.

## Diagnose missing data without inventing it

| Symptom | Distinguish these causes | Useful next check |
| --- | --- | --- |
| Roster is populated; no observed seats | Declaration only; sampling disabled/not due; queue-only records; missing node bindings | Compare roster, coverage counts and snapshot/history. A rising observation cursor may contain only logs or counters. |
| Intake errors; cursor does not advance | Namespace/service mismatch, unsupported data, changed exporter instance/native configuration, unavailable journal | Read fixed intake codes. Preserve checkpoint/journal identity; do not delete them to suppress a mismatch. |
| `/v1/traces` is 404 | Unsupported receiver signal | Use the reviewed `logs,metrics` plan. This does not prove the source produced no recorded intervals. |
| Observed node is `unmapped` | No verified node→seat binding; exported node key may be pseudonymous | Inspect the actual metadata key and reviewed binding configuration. Do not substitute its display name. |
| Raw registration ID differs from exported ID | Checkpoint enables seat pseudonymization | Sentinel 0.8.0a0 can prepare a [private mapping receipt](../design/exporter-identity-receipts.md); require producer custody and independent receiver-history corroboration. |
| Running presence; activity/input unknown | Missing field/authority, unfamiliar enum, stale/null series, ambiguous one-hot or clock admission | Inspect source/receipt times and the latest per-field rows. Do not label it idle or reuse an older good value. |
| Native waiting/stale while observations advance | Native disabled, seat cadence not due, pending replay priority, bounded read/export failure or admission/TTL | Compare native sample/receipt/admission separately from observation cursor. A failed optional delivery need not create a new native sample. |
| Fresh native wrapper; domain unavailable | Version/scope/boot check failed, response invalid, or domain read failed | Read domain state/reason, then correct the reviewed pairing. Fresh receipt is not successful source assessment. |
| Empty health or mission rows | Partial source-global health coverage; unsupported mission project scope | Keep health evaluation unknown and mission `mission_scope_unverified` visible. Neither is healthy/completed zero. |
| No full event/tenure timeline | Source exists but current collector does not export those rows | Classify a collector gap. A boot check or observed `lastSwap` change cannot reconstruct history. |
| No duration percentiles or detailed failure categories | Emitted fields are discarded during normalization | Classify a retention gap. A different reader cannot recover sum/buckets/categories. |
| No per-project queue graph | Daemon-wide transition stream; qitem ID discarded; actor/closure target not exported | Classify an attribution limit. Outbox address pseudonyms do not repair immutable endpoint identity. |
| No costs/model/proof/workflow/remote topology | Source domains are not integrated | Classify deferred capability, not source outage. Apply the per-domain acceptance gate below. |
| MCP errors while a browser page loads | Identity/epoch/schema/response-size/deadline failure or optional endpoint absent | Use the fixed error code. Another explicit client read may recover; there is no hidden retry or cached-success fallback. |
| Hooks absent/stale or unavailable to MCP | Hook mode unconfigured, no receipt, TTL/clock/binding issue, or no MCP hook tool | Read the separate hook route/CLI if configured. Never convert this into an OpenRig activity claim. |

Use the [API reference](api.md), [synthetic API explorer](../../site/api/index.html)
and [MCP error reference](mcp.md#errors) to interpret these states. The public
explorer uses fixtures; it does not connect to a visitor's receiver.

## Deferred domains and acceptance gates

These are dispositions, not a roadmap promise. Re-evaluate one public contract at
a time when there is an operator need, a changed upstream pin or a demonstrated
coverage problem. Route availability alone is insufficient.

| Capability or source family | Current disposition | Acceptance before changing the claim |
| --- | --- | --- |
| Per-project queue attribution | Unsupported attribution in this stream | Immutable rig/node provenance supplied by an authoritative contract; multi-rig negative fixtures proving other-project records cannot be relabeled; explicit checkpoint/migration semantics. |
| Full finite event/tenure history | Deferred collection | Review privacy/field allowlist, boot-bound pagination, gaps/deduplication and replay contract; test missing/intermediate generations without invented continuity. |
| Queue timing and category analytics | Deferred retention/projection | Additive versioned metric contract preserving required units/temporality/buckets/categories; test lossless values, category collisions, reset semantics and historical migration before publishing analytics. |
| Trace intake | Unsupported | Explicit OTLP subset, size/security/storage policy, causality limits and negative wire tests; no 404 routing workaround or generic OTLP claim. |
| Missions, slices, scopes, proof, progress and review | Native missions unsupported; broader integration deferred | Verify project and immutable work identity, reviewer independence, source authority and accepted-work semantics; test wrong/global scope and stale/revoked outcomes. |
| Usage, costs, model/provider/account details | Deferred | Authoritative scope/window/unit contract, sensitive-field review, explicit configuration and failure/freshness handling. Presence in inventory must not imply permission to retain account data. |
| Rich rig/session/activity/hook-bridge data | Only the narrow inventory subset supported | Review each added field's authority, provenance, privacy and supported runtime mapping; retain unknown for unrecognized subtypes. Native hooks remain OpenRig-owned. |
| Workflows, watchdogs, project views and mission-control state | Deferred | Select a bounded read model; separate controls/action history from observations; verify identity, permissions, stale/error behavior and truthful UI meaning. |
| Expanded health/diagnosis/attention/context | Only bounded rig findings supported | A scope-specific assessment contract and evidence for healthy-zero claims; exclusions for freeform evidence, suggested actions and private context. |
| Hosts, network, gateways, remote topology, IPC or A2A | Deferred | Authenticate principals and namespace access; explicit ownership/message semantics, replay/expiry/revocation and cross-project negative tests. Existing protocols or endpoints are not active integrations. |
| Process/resources/startup/restore/environment inventory | Deferred | Scope and privacy review plus evidence distinguishing existence/status from advancing work; no live-control side effects in reads. |
| Specs/plugins/skills/context packs/agent images and discovery | Deferred configuration metadata | A justified allowlisted metadata contract. Do not sweep file paths, content or settings merely because discovery routes exist. |
| Transcripts/files/terminal/chat bodies | Excluded by policy | Keep excluded; any different product scope requires a new explicit privacy and security decision before implementation. |
| MCP hook reads | Deferred development extension | Adopt the separate hook contract, identity binding, bounds and unavailable semantics; add fixed-tool/schema/stdio tests. Do not alias receipts into native snapshot evidence. |

Before accepting any pin or contract change, verify exact source/dependency
identity, run the relevant positive and negative fixtures, qualify an isolated
receiver/exporter pair, compare old/new projections and migration behavior, and
record installation separately from project adoption. Document the supported
fields, deliberate losses and failure states before exposing a new UI claim.
The [compatibility plan](../design/openrig-compatibility-refactor-plan.md) and
[namespace pilot](../wiki/namespace-pilot-acceptance.md) hold broader proposed work.

## Existing test evidence and remaining verification

The audit inspected the following test sources at its reviewed baseline. Their
repository links follow current `main`, not an immutable Sentinel revision, and
are **not a claim that this documentation task executed them**. Consult the linked
release/verification records for executed results. Exact upstream-pin integration
cases may skip unless their documented input is supplied.

| Boundary | Existing source evidence |
| --- | --- |
| Native privacy, scope, boot/version checks and unsupported mission binding | [`test_native_exporter.mjs`][native-tests], including `global mission IDs never establish target project binding` and `health scopes exclude other rigs…` |
| Native strict payload, admission, latest-failure behavior and exact-pin integration | [`test_native_evidence.py`][native-evidence-tests] |
| OTLP rejection, fixed diagnostics, trace refusal and notification bounds | [`test_receiver_transport.py`][receiver-tests] |
| Ordinary TTL, history, non-seat records and atomicity | [`test_module.py`][module-tests] |
| Future/late/null field admission, replay and migration | [`test_clock_recovery.py`][clock-tests], including `test_future_after_good_is_unknown_not_the_older_value` |
| MCP fixed destination, closed arguments, identity/epoch checks, byte/deadline bounds and real stdio | [`test_mcp.py`][mcp-tests] and [MCP verification](mcp-verification.md) |
| Development hook privacy, read-only bounds, retention and explicit receiver binding | [`test_hook_evidence.py`][hook-tests] and [`test_hook_receiver.py`][hook-receiver-tests] |

### Follow-on constructed-input evidence

Three targeted development tests in
[`tests/test_source_coverage.py`][source-coverage-tests] passed after the source
audit. This is follow-on source, not part of checkpoint `7259581`; its link follows
current `main`. The tests use **constructed legal OTLP fixtures** matching the pinned signal
subset, then read the retained history after reopening the journal:

- `test_different_duration_distributions_cannot_be_recovered_from_history`:
  different sums and bucket distributions with the same count become the same
  retained row. The count represents intervals, not seconds.
- `test_failure_categories_collapse_so_retained_counts_are_not_category_totals`:
  two categories normalize alike and deduplicate; summing retained values does
  not recover the source categories' combined count.
- `test_optional_queue_id_is_removed_without_losing_transition_identity`:
  optional qitem identity disappears while different transition IDs remain
  independently retained.

These fixtures establish the narrow information-loss behavior; they are not a
live-source run or qualification of the whole exporter. They do not change the
audit's source-inspection status. A real multi-rig queue-attribution scenario,
support for every OpenRig node subtype, and live project freshness/adoption
remain unestablished by this reference. An intentional additive contract change
must revisit the fixture expectations instead of silently changing the claim.

[openrig-pin]: https://github.com/mvschwarz/openrig/tree/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc
[exporter-pin]: https://github.com/smota/openrig-telemetry/tree/1beecce96befec880a93f60b11d83b44d7347620
[finite-source]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/finite-telemetry.ts
[inventory-source]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/node-inventory.ts
[normalizer-source]: https://github.com/OOOffsite/sentinel/blob/main/tools/sentinel.py
[native-adapter]: https://github.com/OOOffsite/sentinel/blob/main/exporter/native-evidence.mjs
[native-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_native_exporter.mjs
[native-evidence-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_native_evidence.py
[receiver-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_receiver_transport.py
[module-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_module.py
[clock-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_clock_recovery.py
[mcp-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_mcp.py
[hook-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_hook_evidence.py
[hook-receiver-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_hook_receiver.py
[source-coverage-tests]: https://github.com/OOOffsite/sentinel/blob/main/tests/test_source_coverage.py
