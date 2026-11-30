# Async reporting capability matrix (source to UI)

Audited 2026-11-30 (America/New_York) by `research.sources`. Historical baseline: Sentinel 0.5.0 at `eb74d06`; core repairs shipped in 0.6.0. Current follow-on target: **0.7.0a0**, with GitHub/desktop adapter and UI code implemented but final integration and acceptance pending. Installed OpenRig 0.7.21 (`255fa708`); pinned exporter SHA256 `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.

These are source findings plus isolated fixtures. Nothing here is a claim about a running consumer or a rendered browser view. Existing line citations below identify the original 0.5.0 audit; current repair status is stated explicitly. The companion decision record is [DRTW: asynchronous reporting](../research/DRTW-async-reporting.md).

Abbreviations: `LA` = `web/assets/live-adapter.js`, `EL` = `web/assets/sentinel-elements.js`, `S` = `tools/sentinel.py`, `NE` = `tools/native_evidence.py`, `NX` = `exporter/native-evidence.mjs`.

## Classes

| Class | Meaning |
| --- | --- |
| wired | A producer, journal, read API and renderer exist. Consumer behaviour still needs its own evidence |
| partial | Wired, with a stated limit in coverage or meaning |
| local | Computed in the browser; needs no producer |
| not wired | An upstream source exists; Sentinel does not read it |
| implementation in progress | Authorized adapter/domain work exists outside the integrated pipeline; not yet wired or accepted |
| implemented, acceptance pending | Source/adapter/UI code exists for the target; final integration, installed resources and rendered acceptance remain unqualified |
| not exposed | Upstream stores related data, but no read API yields the fact the panel needs |
| no producer | Nothing inspected produces the fact |

## Shared pipeline

| Stage | Source |
| --- | --- |
| Producer, original | Pinned exporter: `openrig.telemetry.queue_transitions` logs and `openrig.telemetry.metrics` |
| Producer, native (opt-in) | `NX:71-99`, one `sentinel.openrig.native` snapshot per seat cadence |
| Transport | Existing `POST /v1/logs`, `/v1/metrics`; fixed diagnostic error fields preserve accepted input, status and success bodies |
| Validation | `S.norm`, `NE.validate`; separate process-local intake counts after response writes |
| Journal | Immutable `records`; separate `native_samples`; additive admitted metric heads/winners and per-field clock lookup |
| Read API | Existing v1/v2 status/snapshot/history/intake/notifications; 0.7.0a0 adds independent `/api/v3/evidence`, source-aware events and default-on compact coverage |
| UI update | Existing coalesced snapshots/age refresh/fallback/intake; new source UI code labels independent current evidence during legacy replay, pending final integration/acceptance |

`GET /api/v1/history` (`S:272-275`) is served but the live UI does not call it.

## Integrated repair status

| Repair | Implemented on branch | Remaining boundary |
| --- | --- | --- |
| Asset delivery | Receiver pins allowlisted UI bytes at startup; missing startup assets stay unavailable until restart | Does not repair an older running process or prove consumer adoption |
| Local navigation | Narrow user-activated top-level document exception plus HTML COOP | API/assets/stream/POST guards stay in force; no remote gateway |
| Intake visibility | Fixed POST error classifications; `/api/v2/intake` and a separate current diagnostics panel | Counts response writes from all local clients, including duplicates; not client acknowledgment, row insertion or exporter identity |
| Snapshot delivery | Bounded SSE, pings, 300 s rotation target, browser coalescing/backoff/fallback and safe failures | Notifications do not replay history or establish source freshness; native-only history remains unaddressable by a dedicated cursor |
| Clock recovery | `83f8d4b`: permanent zero-allowance admission and per-field blocking cleared by a later inserted valid row; 0.6.0 core acceptance completed | Follow-up comparison recommends keeping the index; loaded-host costs and unmeasured limits remain explicit in [performance follow-up](../reference/async-performance.md) |

These changes preserve the original exporter/checkpoint transaction and strict native 1.0.0 envelope. The 0.6.0 acceptance record does not qualify the new optional source domains below.

## 0.7.0a0 source and UI implementation status

| Boundary | Implemented behavior | Acceptance limit |
| --- | --- | --- |
| Activation | Separate exact-project `--evidence-config`; no source reads/coordinator by default | Configuration and negative feature-off behavior need final installed acceptance |
| Coverage | `/api/v3/coverage` is guarded, no-store, accepts no query and remains available with source collection off | Counts describe different scopes; no liveness, health, rig-identity or activity-ratio inference |
| Independent evidence | Guarded `/api/v3/evidence[?at=REVISION]`; source selections/samples have independent revisions and binding epochs | Legacy observation cursor is not an evidence revision; installed replay/admission qualification pending |
| Source invalidation | `/api/v3/events` shares four-stream capacity with v2 and adds only its own evidence revision field | Guarded 404 without config; no query parameters, replay guarantee or invented legacy telemetry |
| GitHub selected jobs | Exact repository/commit/workflow/run/attempt binding, bounded selected-job outcomes; source UI code implemented | Final source-to-browser acceptance pending; selected-job success is not workflow/release/artifact success |
| Desktop reported turns | Strict bounded file reader plus source UI code | Trusted publisher and capture precision/age required; not process liveness, automatic wake or task acceptance |
| OpenRig coverage card/proxy | Separate isolated patch targets the shared compact coverage contract | Pending acceptance; not installed into upstream or an automatic consumer binding |

The [prerelease guide](../guides/release-0.7.0a0.md),
[API reference](../reference/api.md#optional-evidence-and-coverage--upcoming-070a0)
and [synthetic configuration example](../reference/cli.md#synthetic-configuration-validation-without-activation)
describe these boundaries without claiming publication. The existing element and
line-number tables below retain their baseline trace; the current status column
and this table identify the follow-on changes.

## Custom elements

`EL:222` registers 17 tags. `components()` (`EL:223-226`) exposes 16; `sentinel-analytics` (`EL:218-221`) is a layout container for the analytics panels, rig health and observation coverage.

| # | Element (definition) | Adapter mapping | Data source | Class and limit |
| --- | --- | --- | --- | --- |
| 1 | `sentinel-shell` `EL:23-53` | `LA:91` | status, snapshot clock, local controls | wired. The integrated repair displays safe route/status/fixed failure reasons and labels the retained view unavailable |
| 2 | `sentinel-kpi-strip` `EL:54-61` | `LA:92-98` | see KPI table | mixed |
| 3 | `sentinel-pod-rail` `EL:62-69` | `LA:99` | roster, `snapshot.seats` | wired; unmapped identities form their own group |
| 4 | `sentinel-legend` `EL:70-73` | `LA:163` | constants | local |
| 5 | `sentinel-scope-filter` `EL:74-80` | `LA:100`, filtering `LA:82`, events `LA:165` | roster, seats | local. Search covers name, team, runtime, node ID; the element's "mission" placeholder is overridden |
| 6 | `sentinel-constellation` `EL:112-182` | `LA:101` | roster, activity | partial. Nodes wired. `linksAvailable:false`, empty `links`/`messages`; Trace is disabled (`EL:134`). Directed edges: not exposed |
| 7 | `sentinel-inspector` `EL:81-88` | `LA:102-103` | one seat observation | wired |
| 8 | `sentinel-event-stream` `EL:89-97` | `LA:104-107` | last 40 logs; native rows | partial; see filters |
| 9 | `sentinel-incident-radar` `EL:98-107` | `LA:108` | native `health` | partial: rig-scoped episodes, source-global coverage (`NX:49-54`). Needs the native exporter |
| 10 | `sentinel-time-machine` `EL:108-111` | `LA:109`, `LA:160`, `LA:170` | `?at=<cursor>`, `S:289-298` | partial. History completeness unknown. Disabled when only native samples exist, because `hasRecords` reads the observation watermark (`LA:87`) |
| 11 | `sentinel-traffic-chart` `EL:183-192` | `LA:53-62`, `LA:110` | native `transport` outbox rows | partial: at most 100 retained rows, 1 h of 5 min bins, lower bounds |
| 12 | `sentinel-activity-mix` `EL:193-196` | `LA:111` | scoped seats | wired |
| 13 | `sentinel-comparison` `EL:197-200` | `LA:112`, `LA:161` | in-memory marks | local; lost on reload; preserved by normal Follow, cleared by namespace/receiver-epoch change or counter regression |
| 14 | `sentinel-traffic-matrix` `EL:201-204` | `LA:113` | none (`available:false`) | not exposed |
| 15 | `sentinel-mission-chart` `EL:205-213` | `LA:114` | declared mission count only | not wired (proof readiness); mission outcome acceptance not established; see below |
| 16 | `sentinel-coverage` `EL:214-217` | `LA:115-116` | status, seats, independent intake projection | wired. Receipt time remains legacy `last_received_ns`, which native-only commits do not move. Intake remains current, separately labeled during replay |

## KPI cards

| Card (`id`) | Line | Value path | Class |
| --- | --- | --- | --- |
| Visible fleet (`seats`) | `LA:93` | scoped roster and observed items | wired |
| Retained records (`messages`) | `LA:94` | `native.payload.transport.rows` | partial (retained receipts, not traffic) |
| Indexed missions (`tasks`) | `LA:95` | `missions.indexed_count/declared_total` | not wired: `NX:84` hard-codes `mission_scope_unverified`, so no index is ever shown |
| Build verdict (`builds`) | `LA:96` baseline | 0.6.0 placeholder; 0.7.0a0 optional selected-job projection | implemented, acceptance pending. No OpenRig build producer is inferred; use the exact selected GitHub jobs/run/attempt label |
| Health episodes (`incidents`) | `LA:97` | `health.rows.length` | partial. Zero rows renders `—`, never a healthy verdict |
| Journal cursor (`cursor`) | `LA:98` | `snapshot.cursor` | wired. Does not move on native-only commits |

## Event feed filters

Defined at `LA:107`; applied at `LA:104-106`.

| Filter | Source | Class and limit |
| --- | --- | --- |
| Observed logs (`all`) | `snapshot.recent` | partial: newest 40 log rows (`S:299`). Metric samples never appear |
| Coverage logs (`coverage`) | name matches `gap\|coverage\|failure` | partial: filtered after the 40-row limit |
| Queue metadata (`queue`) | name matches `queue\|qitem` | partial: same |
| Seat metadata (`seat`) | name matches `seat` | partial: same; in practice tenure changes |
| Native transport (`transport`) | `LA:63-72` | partial, native sample only |
| Native health (`health`) | `LA:63-72` | partial, native sample only |
| Mission index (`missions`) | `LA:63-72` | not wired: rows are always empty (`NX:84`) |
| Native provenance (`provenance`) | `LA:49` | wired |

An empty "queue" view can mean "none among the newest 40", not "none retained".

## Native upstream producers for the four unavailable areas

OpenRig paths are relative to `@openrig/cli/daemon/dist/`.

### Mission readiness and proof requirements: producer exists, not wired

The installed daemon has an attributed, project-scoped judgment ledger for proof **requirements**, and derives readiness from it. This does not establish mission outcome acceptance, publication or a build result.

| Fact | Evidence |
| --- | --- |
| Verdicts `accept`, `reject`, `withdraw`, by an actor listed in `proofPolicy.judges`; `accept` requires readable evidence | `domain/proof/judgments.js:290-345` (SHA256 `fac2ede3…`) |
| Receipts are hash-identified, sequenced, chained (`previous`) and published without replacement | same |
| Slice readiness `ready` / `not-ready` / `unknown` / `legacy` | `judgments.js:187-269` |
| Mission and project readiness derived from slices | `judgments.js:385-501` |
| Read API `GET /api/proof?project=<catalog id>[&scope=…]`; CLI `rig proof show --project <id> --json` | `routes/proof.js:179-202` (SHA256 `cfbd527a…`) |

Limits that must be carried into any projection:

- The binding is `project` (workspace catalog ID). It is not the same field as Sentinel `project_id`; an operator must declare the mapping in a separate project-proof config. Never match by name.
- Label it proof readiness and accepted requirements. It is not mission outcome completion, publication, or a build or CI verdict. `queue done` is explicitly not acceptance.
- Native schema 1.0.0 and its pinned config digest stay untouched: this needs its own config, OTLP scope, table, read API and notification revision (main decision `5eb33a3`; `docs/research/openrig-lanes/evidence-and-identity.md` on the integration branch).
- `legacy` and `unknown` must stay distinct from `not-ready`.
- `GET /api/proof` also issues an in-memory preparation receipt (`routes/proof.js:181`) and reads the project tree on each call. Measure cost before polling it at seat cadence, and drop actor, reason, evidence and path fields.
- No call was made against a live project. The response shape is from source only.

`GET /api/missions/:missionId` also returns readiness, but `POST /:missionId/complete` writes an authored status directly. Authored status is not acceptance.

### Directed communication and cross-pod matrix: data stored, edge not exposed

| Candidate | What it gives | Why it is not a verified edge |
| --- | --- | --- |
| `GET /api/queue/outbox/list` (`routes/queue.js:1812-1825`) | sender and destination session addresses, state | Addresses, not immutable identities. `guardBinding` is optional |
| Queue rows | `source_session`, `destination_session`; DB columns `minting_generation_uuid`, `claimed_by_generation_uuid` (`domain/queue-repository.js:2692`, `:5306`) | The API row mapper returns neither generation column. They are null when unresolved or older |
| `GET /api/telemetry/v1/queue-transitions` | `qitemId`, `actorSession`, `identityProvenance` | One actor per transition, as an address |
| `GET /api/telemetry/v1/nodes/:nodeId/tenures` | immutable `nodeId` to `generationUuid` | No session address, so it cannot be joined to the two above |
| `network_receipts` (cross-host) | binding and hub item IDs | Only covers network-connector traffic |

Smallest upstream change that would make an edge verifiable: return the two generation UUIDs on queue reads. A consumer could then map each to a node through tenures, with no join by name or current owner. This needs maintainer agreement; Sentinel must not read the daemon database. Until then the mesh links and matrix stay unavailable. A queue edge would also describe routed work, not all communication.

### Selected GitHub build jobs: implemented, acceptance pending

A pattern search of OpenRig daemon `routes`, `domain` and migrations for build, CI, check-run and test-result identifiers returned no build producer. This is a scoped absence, not proof that none exists elsewhere. GitHub Actions supplies the separate optional source. Its adapter, independent receiver/domain and UI code are implemented for 0.7.0a0, with final integration and acceptance pending. No current consumer verdict or publication is established by that code.

The evidence retains explicit repository, commit, workflow/job, run identity/attempt and source-time binding. A completed coherent run with every selected required job successful can yield selected-job success even if an unrelated workflow job failed. Skipped required jobs, ambiguous coverage and partial reruns are not success. Workflow success, release publication and artifact verification remain different facts. Proof judgments and authored mission status must not be relabelled as CI execution.

### Desktop observations: implemented, acceptance pending

The separate desktop reader/domain and UI code are implemented, with final
integration and acceptance pending. Its input is a trusted publisher's strict
`sentinel.desktop-evidence-source/1` file, not a live desktop API query by
Sentinel. The reader validates explicit project/host/epoch/policy/thread binding
and bounded observations; an unkeyed integrity digest does not authenticate the
publisher. The API does not gather screen, terminal or prompt content.

Reported turn state is distinct from worker-process liveness, automatic wake,
task execution and independent task acceptance. Capture time/precision and
freshness are distinct from adapter-read time and receiver receipt. Periodic
reads cannot make an old capture fresh. No name/time join creates an OpenRig
seat binding. During legacy replay, the source UI must visibly label its separate
current evidence; final rendered behavior remains an acceptance check.

### Other candidate domains remain separate

Project-proof readiness and declared relationships remain researched, unimplemented
projections in this integration branch. Neither may enter the existing strict
native payload. Declared edges cannot enable observed communication particles or
the traffic matrix. A dedicated native-history cursor, generic CI coverage and
cross-host authenticated exposure are also outside the implemented repairs.

## Gaps in the delivery path

| ID | Baseline finding | Current state | Stage |
| --- | --- | --- | --- |
| M1 | Four unrelated faults return one 400 body | repaired: fixed code/stage/status/retryable fields distinguish outcomes; legacy error text retained | validation |
| M2 | A 400 blocks the original exporter batch; with default `--on-permanent-error stop` it is not resubmitted and the process exits 1 | send outcome reproduced; block handling and exit from exporter source (`:179`, `:2005-2049`, `:2326-2344`, `runQueueTransitionsExporter`) | transport |
| M3 | Receiver outage exhausts retries and the exporter loop exits; the pending batch is preserved but needs a restart | exhaustion reproduced; exit from source (no catch in the loop) | transport |
| M4 | `{"resourceLogs":[]}` returns 200 with nothing stored | accepted semantics preserved; `no_record` counts these requests after successful response writes | validation |
| M5 | The receiver neither logs nor exposes rejections; the exporter does not read a 4xx body | repaired visibility: receiver-local fixed outcome counts and independent UI diagnostics; exporter body handling unchanged | observability |
| M6 | Native delivery has no retry; a failed sample is lost | `NX:97-99`, documented | transport |

Clock, asset and fetch-scheduling repairs are summarized above. M2/M3 retain the
pinned exporter's original behavior; this work does not install an automatic
restart or change the checkpoint failure ledger. M6 remains best-effort native
delivery.

## Original 0.5.0 reproduction

Synthetic fixture namespace `fixture-research-async`, temporary journal, ephemeral loopback port. One valid record committed. These baseline results predate additive diagnostic fields and are retained as defect provenance, not the current response contract. See the [HTTP API](../reference/api.md) for implemented responses.

| Request | Result |
| --- | --- |
| valid | 200 `{}` |
| malformed JSON, namespace mismatch, changed instance, unsupported log | 400 `{"error":"unsupported or malformed telemetry batch"}` |
| empty resource list | 200 `{}` |
| `Sec-Fetch-Site: same-site` | 403 |
| pinned `sendOtlpSignalBatch`, valid | `exported` 200 |
| pinned `sendOtlpSignalBatch`, namespace mismatch | `otlp_permanent_rejection`, `nonRetryableBlock` set |
| pinned `sendOtlpSignalBatch`, receiver down | `otlp_retry_exhausted`, no block |
