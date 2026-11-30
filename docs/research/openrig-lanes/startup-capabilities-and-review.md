# OpenRig startup, capabilities, routing and independent review

Research receipt, 2026-11-30. Owner: `minor_release_review`. This report changes no runtime, source adapter, installed package, credentials, services, startup specification or live session. It is a scoped contribution to the parent documentation review, not a claim that every discovered OpenRig page was reviewed.

## Decision

Keep Sentinel a read-only metadata consumer. Preserve its existing pinned exporter and strict admission checks until compatibility fixtures justify a versioned extension. Negotiate each upstream contract independently: the installed CLI version, MCP protocol revision, Core app job version, operation-correlation contract and member connection capabilities answer different questions.

The local `rig --version` returns **0.7.21 (255fa708)**; the installed `@openrig/cli/package.json` also declares 0.7.21. The current published human-answer page explicitly identifies its source as **OpenRig v0.7.26**. Installed source already contains the human-answer facade and both documented MCP protocol modes. Do not label those features “0.7.26 only.” Conversely, current published commands must not be assumed to exist in the installed CLI. No daemon version or live feature availability was probed in this lane.

Human-answer and native control adoption require a separate product/security decision and authorization. Even read access through the Core app facade introduces question bodies and instance-wide linked results, beyond Sentinel's current metadata boundary. This research request authorizes neither credential provisioning nor answer submission.

## Evidence method and coverage

Read the scoped `HANDOFF.md`, retained seeds/`llms.txt`, shared collector output and selected installed reference/compiled-source sections. **No duplicate HTTP fetching was performed.** The ignored collector receipt is rooted at repository-relative `build/openrig-docs-research/20261130/`; its ledger preserves URLs, retrieval times and hashes. Machine-specific evidence locations remain with the main review receipt. Collection finished with 1,503 fetched documents from 1,503 corrected discovered URLs and no unresolved retrieval failures. The original `/integrations/matrix` 404 is preserved as resolved by `/integrations/matrix.md` (HTTP 200), linked from `/integrations#matrix`; that corrected document remains unreviewed by this lane. Retrieval is not review; the main report owns ledger reconciliation.

UltraCode was absent from this lane's exposed tool metadata and `command -v ultracode` returned no executable. Fallback was bounded `rg`, numbered file reads, shared corpus review, installed `--version`/`--help`, and direct compiled-source inspection. This is not a claim about other hosts or interfaces. No live MCP server, daemon health call, startup command, install, upstream modification or control operation was run.

Reviewed published pages/sections:

| Published source | Shared corpus text | Reviewed scope |
|---|---|---|
| [CLI](https://openrig.dev/docs/cli#find-the-command-you-need) | `corpus/db0778ce412bed99a977074d.txt` | Entire guide, especially local help versus current-site reference |
| [MCP](https://openrig.dev/docs/mcp#find-a-tool-s-inputs) | `corpus/26b2f49618a3a49940fb92a3.txt` | Entire guide, identity, remote exposure and protocol modes |
| [Daemon clients](https://openrig.dev/docs/daemon-http-clients) | `corpus/50d8fcd6a6fb6fa9d9598f23.txt` | Discovery, liveness, auth, event streams, remote attention, team-operations and member-connection; not every route section |
| [Human-answer v1](https://openrig.dev/docs/human-answer-interface) | `corpus/b1113b994e0a7acad0c39933.txt` | Entire page, lines 1–278 |
| [RigSpec](https://openrig.dev/specs/rigspec#startup-block) | `corpus/cbdae12b7685b67b85f99543.txt` | Startup/proof, materialized first start, continuity fields, validation; not exhaustive runtime settings |
| [AgentSpec](https://openrig.dev/specs/agentspec#resources) | `corpus/a6173497e0bbf8d7536d5dc3.txt` | Top-level fields, resource selection, runtime precedence, startup; installed reference used for detailed semantics |
| [Startup guide](https://openrig.dev/specs/agent-startup-guide#readiness-startup-proof-and-failure) | `corpus/65c134c48fcb8344f116f07e.txt` | Consent continuation, late fork identity, layering, readiness, proof, resume, current saved-startup controls |
| [Execution/platform draft](https://openrig.dev/specs/execution-platform-contract#proposed-generic-platform-seam-not-implemented) | `corpus/32adb329076252045392203f.txt` | Status, identity boundaries, honest resume outcomes, result export and unimplemented generic seam; cross-checked installed reference |

The published RigSpec, AgentSpec, human-answer and daemon-client content hashes in the collection ledger are respectively `ade5238c9b52fbe9ea5510323385f7d6cd68502c2068743b2eae726931ae4dcd`, `d8f7b7314d5091fe84215cf5ccbb7aa9027ac0d25886088aa9f2df67ca495c3e`, `f075bffeed482b650ff5bc67947037473939bb2dbcd0deaa51f658269f4162e4`, and `ee507fd8b0b497df80e556aab05e25ba17fe2cb2d8a17a39479c45e7e225959a`. These are the ledger's source hashes, not hashes of this report or a claim of full semantic review.

Installed references below are package-relative to `@openrig/cli@0.7.21`: `daemon/docs/reference/`, `daemon/dist/` and `dist/`. The installed and operator reference copies of RigSpec/AgentSpec matched byte-for-byte at review: SHA256 `9a0f006ebd2aaf912d9699087d205449ab9ff8e60243c7afeda90994fa4946f4` and `90987f6b854616ccf1618d860eaecb37d7f58920686740e0388e772c3867d211`. The installed package label does not independently prove every file equals a clean upstream release artifact. Compiled-source line numbers below belong to the installed package, not guessed upstream TypeScript line numbers.

## Contract and version matrix

| Contract | Installed 0.7.21 evidence | Published current contract / limits | Sentinel implication |
|---|---|---|---|
| RigSpec / AgentSpec | RigSpec materialized startup [I1]; AgentSpec fields/resources [I2] | [RigSpec](https://openrig.dev/specs/rigspec), [AgentSpec](https://openrig.dev/specs/agentspec): closed validation, resource projection, retained launch recipe | Keep native declarations; validate generated specs against each explicitly supported installed release. A declaration is not runtime adoption. |
| HTTP operation correlation | `operation-correlation.v1`, kinds `rig.create`, `rig.import`, `rig.materialize`, `member.add` [I3] | Explicit UUID, exact request-text/target/options binding; replay reports committed IDs/current DB state, never repeats launch | Relevant to future owner-authorized preparation only. An empty receipt or HTTP 200 replay cannot be called a successful launch. |
| CLI discovery | Local `--help`; commands compiled under installed package | [CLI guide](https://openrig.dev/docs/cli#find-the-command-you-need), lines 7–14, explicitly distinguishes current site from local help | Record CLI and daemon build separately. Do not copy current examples without local option validation. |
| MCP protocol | Both 2025 initialization and `2026-07-28` per-request discovery are implemented [I4] | [MCP guide](https://openrig.dev/docs/mcp#find-a-tool-s-inputs), lines 68–70; use client tool discovery for actual inputs | Protocol negotiation does not prove a particular tool is offered, granted, safe for this caller or operational. Sentinel does not need an MCP process for metadata ingestion. |
| Core app job | `/api/apps/v1/capabilities` implemented; `openrig.core-app`, version 1, human-answer [I5] | Page is sourced from v0.7.26; ordinary older-daemon 404 means unavailable; unsupported version returns `unsupported_contract_version` | Already present locally; do not require 0.7.26 by name alone. Future use must verify job, forms, assurance, actor scope and refresh contract. No current adoption. |
| Team operations | Registered in installed `server.js:479` [I6] | `team-operations.v1`; support/unsupported/unknown by named job. Missing key is unknown; legacy 404 keeps existing reads | `needs-me.answer: not-supported` here does not contradict Core app answer support: these are separate interfaces. |
| Member connection | Registered in installed `server.js:482` [I6] | `member-connection.v1`: observe/control/nativeIdentity/continuity; supported/not-supported/unavailable/not-applicable/unknown, absent means unknown | A declared capability, `armed:true`, delivery acceptance, claim and native effect are distinct evidence. |
| Health | Installed `openrig.health/v0alpha1`, `openrig.health-list/v0alpha1` [I7] | Bounded projection, explicit coverage, source failure and freshness; not an event history or universal health score | Preserve source coverage and unknown states. `/healthz` proves control-plane response, not seat health or mission success. |

The newer-release review below verifies 22 targeted change pages, including v0.7.22 `rig start --concurrency`, v0.7.24 workflow instantiation operation-key behavior and v0.7.26 `rig seat set-startup-text`/Claude startup fixes. Neither `set-startup-text` nor `start --concurrency` was found in installed command source; `--operation-key` already exists in several installed workflow subcommands, so the flag name alone cannot establish the later subcommand contract. At an intermediate checkpoint, newer releases were still pending because collection processed core pages first and supplementary pages alphabetically; final collection includes them. This was a pending-coverage issue, not an excluded-version finding.

## Startup and specification findings

1. **Native resource projection already fits Sentinel.** AgentSpec `resources` is a pool; the active profile's `uses` selects what reaches the seat, with documented managed-catalog/project additions. Runtime precedence is member → profile → defaults → `claude-code` [I2]. Sentinel's [`tools/bootstrap.py:67`](https://github.com/OOOffsite/sentinel/blob/eb74d06/tools/bootstrap.py#L67) already declares `sentinel-monitor` in both `resources.skills` and `profiles.default.uses.skills`. [`tools/project_skill.py:7`](https://github.com/OOOffsite/sentinel/blob/eb74d06/tools/project_skill.py#L7) preserves the same native path and defaults to plan-only. Keep this rather than adding per-seat hooks or another plugin loader.

2. **Guidance, text and proof are separate.** Startup order combines agent/profile/culture/rig/pod/member/operator layers. `guidance_merge` and `skill_install` are projected before boot; `send_text` waits for the harness. Allowed actions are `slash_command`, `send_text`, `startup_proof`; shell actions are explicitly rejected. Proof requires explicit `authenticated` and `idempotent:true`; later applicable selection wins and omission selects `none` [I1, I2]. A configured skill being on disk does not prove the agent read it; selected proof is stronger, but still does not prove useful work or ongoing compliance.

3. **Never collapse startup evidence.** Published guide lines 490–505 explicitly allows `ready` with staged/unverified prompt submission, and a previously failed seat can later look ready without its post-launch files. The v0.7.26 change note narrows this for **new Claude Code seats running Claude activity hooks**: prompt-sent evidence waits for Claude reporting acceptance, otherwise submission remains unverified or the exact staged prompt gets a bounded retry. This conditional fix must not be generalized to every runtime or existing occupant. The installed guide documents consent attention and same-occupant `seat continue` separately [I8]. UI fields should distinguish declaration/materialization, process/readiness, delivery status, authenticated orientation and work observation. Absent producer fields remain unknown. Do not infer them from timestamps, a port, visible terminal text, the CLI exiting, or the installed skill.

4. **Materialization is not a launch receipt.** `rig import --materialize-only --operation-id ... --json` checks the advertised `rig.materialize` kind before a write [I3]. First `rig launch` uses the retained declaration/source root and never-started seat; an occupied seat requires the normal restore path. `--plan` requires a snapshot and is not a generic first-start preflight. Source-relative files must still exist. Current saved permission/model/effort settings can override retained launch choices [I1]. Sentinel should surface declarations as planned roster data until immutable observed identity is explicitly bound.

5. **Resume and rebuild must stay explicit.** Exact native resume ordinarily replays neither startup text nor actions; managed guidance has documented refresh exceptions (published startup guide lines 618–631). Fork child identity must be evidenced before pending context is delivered. A timeout may leave the original or a replacement process active; it is an unknown outcome, not safe permission to retry. The draft execution contract separates resumed/rebuilt/fresh/refused/unsupported/unconfirmed and environment continuity [I9]. No automatic successor creation, handover recovery or prompt response belongs in this documentation change.

6. **Schema acceptance is not implemented behavior.** Installed RigSpec lines 1689–1717 and published RigSpec lines 3156–3157 say continuity policy fields are stored/exported, but nothing acts on `sync_triggers`, `artifacts` or `restore_protocol`. The execution-platform seam remains design pseudocode [I9]. A plan that maps these declarations directly to automatic continuity or generic cross-host restore would be incorrect.

## Remote routing, health and recovery boundaries

Use the selected host/daemon as part of every record's origin. Published [daemon discovery](https://openrig.dev/docs/daemon-http-clients#finding-the-daemon) recommends `rig status --json`; `daemon.json` is an internal state file and can be missing/stale during startup. Reachable can be null. Keep stable host identity, rig/node identity, native session identity and execution generation separate; a display name or identical native UUID is insufficient.

Published [attention from one host](https://openrig.dev/docs/daemon-http-clients#attention-from-one-host), lines 270–281, resolves registry ID before declared host ID, uses existing remote HTTP credentials and a 5-second read/body deadline after credential resolution. Unknown target never falls back to all hosts. Status may be `ok`, `auth-failed`, `unsupported-transport` or unreachable. An `ok` remote response can lack pagination coverage, and successful non-array responses can appear empty. Therefore preserve selected origin and explicit partial/unavailable states rather than treating empty as settled or fleet-complete.

Installed `dist/remote-host-ops.js:10` classifies timeouts and ambiguous connection failures as requests that may have arrived. `dist/remote-host-ops.js:30` rejects HTTP `--host` for SSH transports. `dist/remote-host-ops.js:67` distinguishes unreadable rig lists, duplicate active names and exact IDs. Preserve these dispositions; never retarget by a similar name or blindly repeat an uncertain write. Current Sentinel remains loopback/local; remote collection would require its own approved broker/scope design, not direct UI forwarding.

Health is an on-demand bounded finding projection [I7], not remediation authority. Preserve finding ID, policy version, observation window, freshness, status, evidence/coverage and thresholds as required by the chosen allowlist. Cleared findings are normally excluded; 404 does not prove resolution; empty results do not mean healthy. The native Sentinel exporter deliberately keeps rig-scoped rows alongside source-global coverage. Do not relabel this as a fleet-wide score. Automatic diagnosis can create queue obligations and notifications under configured policy; do not enable it as a side effect of monitoring.

The three event boundaries must not be confused:

| Stream | Contract | Appropriate Sentinel behavior |
|---|---|---|
| `/api/events` | Stored event replay with explicit omissions; installed source excludes detailed transport delivery/prompt evidence and transient events. `Last-Event-ID` is persisted sequence; absent replay parameter can replay the whole log | Keep the reviewed exporter/projection boundary. Forwarding raw events to the browser would broaden payload/privacy scope and still omit delivery facts. |
| Activity/views streams | Live invalidations; view IDs can repeat and are not replay cursors | Treat as refresh hints, with snapshot/coverage recovery; never journal them as exact source activity events. |
| `/api/apps/v1/events` | App-scoped invalidations only, process epoch cursor, bounded replay/buffer, resets | Relevant only to a separately authorized Core app; it is not a general event or telemetry API. |

## Human-answer interface: evaluate, do not adopt here

Published [access and identity](https://openrig.dev/docs/human-answer-interface#access-and-identity), lines 11–60, and installed [I5] establish these boundaries:

- An `orapp_` credential is required for app reads and writes. Operator/runner/activity tokens do not authenticate this job; sender headers are not authentication. Host/Origin checks still apply. Issuance/revocation are separate owner actions.
- Scope is **instance-wide human questions and linked results**, with allowed actor identities. It is not a per-person private-read credential or independent human login. Assurance is `app-attributed`, explicitly `independentHumanAuthentication:false`; disable use if independent authentication is required.
- Answer forms are actual structured options or typed reply. Do not infer asks from text. Unknown occupant authority preserves the ask while positive replacement/absence fences stale writes; installed `core-app-job.js:71–104` already implements this distinction.
- Before a future authorized POST, persist a stable answer ID and exact actor/request/question/episode/revision/form binding. Uncertain responses retry that binding, never mint a fresh ID automatically. The API distinguishes unsaved, unknown, incomplete, committed and conflict. A reservation is not an answer; an immutable committed receipt is not proof of native effect.
- `answered` can mean retained or handed-off permission work. It never proves permission was granted, a tool ran, or the task completed. Track `replyQitemId`, owner message, immutable submission receipt, permission decision and linked-work state separately.
- Result traversal follows actual `replyTo`, `handedOffFrom`, `blockedOn` and recorded dependency edges, capped at 100 nodes/20 handoff hops. Remote, cyclic, missing or bounded links are partial/unknown. A session address is not a queue ID. Closure is closed-as-recorded, not product success.
- Recovery requires buffering invalidations, reading discovery/needs-me/tracked IDs, coalescing refresh and polling at the advertised 5 seconds even with a healthy stream. Reset/restart/rotation/uncertain continuity forces re-read. Tracked IDs must survive a card disappearing. No offline answer inference.

This interface is a possible future **separate app** surface, not a license to add answer buttons to Sentinel's current read-only dashboard. MCP person-grant answer tools have their own narrower rules; the app facade's instance-wide read scope must not be generalized to every MCP client.

## Reuse candidates for this lane

Scores are review judgment from the sources above, not external popularity measurements. Weights follow the parent brief: security .30, adoption .25, compatibility .25, maintenance .15, bundle .05. Each dimension is 1–5; “adoption” means fit with the existing Sentinel architecture.

| Candidate | Security | Adoption | Compatibility | Maintenance | Bundle | Weighted | Decision |
|---|---:|---:|---:|---:|---:|---:|---|
| Existing pinned exporter + bounded native projection | 5 | 5 | 4 | 4 | 5 | 4.60 | Keep; evolve through fixtures and allowlisted schemas |
| Existing AgentSpec resource/profile projection | 5 | 5 | 5 | 4 | 5 | 4.85 | Keep for explicit startup preparation |
| Existing documented capability reads in the existing exporter process | 5 | 4 | 4 | 4 | 5 | 4.35 | Candidate for phased read-only compatibility evidence |
| CLI JSON wrapper as an additional monitoring poller | 4 | 2 | 3 | 3 | 4 | 3.10 | Defer: duplicates source work and adds process/version/output handling |
| MCP client as Sentinel's new collection path | 3 | 2 | 3 | 2 | 2 | 2.55 | Defer: broad control interface and new process/credential model unnecessary |
| Core app human-answer job embedded in current Sentinel | 2 | 1 | 3 | 2 | 3 | 2.05 | Separate proposal only; changes read/privacy and write authority boundaries |
| New generic DeploySpec / continuation controller | 1 | 1 | 1 | 1 | 1 | 1.00 | Reject in this scope; upstream draft is not an implemented seam |

This is a scoped reuse comparison, not completion of the parent brief's six-layer ecosystem search. No new dependency is necessary for the recommended first phase. OpenRig remains an external runtime dependency; the separately pinned Node exporter is not a Python install requirement or a reason to treat arbitrary OpenRig source as npm-installable.

## Sentinel mapping and recommended phases

| Concern | Existing Sentinel owner / boundary | Proposed evidence and acceptance | Rollback |
|---|---|---|---|
| Startup declaration vs observation | `tools/bootstrap.py:57–68`, `tools/project_skill.py:7–18`, roster and `web/assets/live-adapter.js:103` | Keep generated AgentSpec resource + uses; add fixture validation for supported OpenRig releases. No launch/config side effects. Show unobserved until binding; never infer orientation from projection. | Restore only backed-up generated files/copied resources, no daemon restart. |
| Source capabilities/version | `exporter/native-evidence.mjs:49–79` currently permits exactly 0.7.21 | Phase 1: read-only fixtures for separate version/capability contracts and missing/404/unknown states. Keep old gate until new source validated. Record candidate build/contract/fixture provenance. | Disable new optional reads; preserve existing exporter/checkpoint and journal. |
| New metadata domain | `contracts/native-evidence*.json`, `tools/native_evidence.py:52`, immutable native config digest and replay anchors | Phase 2: separate versioned scope/config digest/projection, preserving strict existing native schemas and v1/v2 responses. Explicit host/project/rig and epoch; allowlist only necessary metadata, no body/path/token/unverified joins. Test old replay, domain-only commits and boot changes. | Stop optional domain, retain prior journal and schema; never rewrite historical scope. |
| Startup/continuity inspector | `web/assets/live-adapter.js:91–108`, shared components | Phase 3 only after producer mapping: separate planned, ready, delivered, oriented, observed; unsupported fields remain unknown. All filters honor selected project/origin; no simulated fallback. | Hide optional fields and retain existing snapshots; no source/control effects. |
| Remote observation | Current integration explicitly local-only (`docs/INTEGRATION.md:9`) | Separate scoped broker/TLS/auth review; test origin confusion, duplicate names, failed auth, unsupported transport, partial lists and stale cache. No direct privileged daemon UI exposure. | Disable broker/source and retain last view marked stale, preserving local path. |
| Human answers / recovery actions | No current product authority | Phase 4 is a separate proposal and authorization, with credential lifecycle, instance-wide read disclosure, durable submission journal, revision conflicts and effect-vs-receipt presentation. Do not implement under this research request. | Disable writes first; preserve submission IDs/receipts; revoke through owner when authorized; do not auto-replay pending answers. |

Acceptance before any new OpenRig version is admitted: exact installed/candidate exporter interoperability; supported API shape fixtures; 404 and malformed capability reads; unavailable/partial versus empty; daemon epoch change during a sample; unknown enum handling; no prompt/body/path/token persistence; origin and project-scope rejection; dedupe and replay anchors; bounded payload/deadline/retry behavior; old journal compatibility; browser stale/reconnect behavior. Do not add a startup probe or launch to the test matrix without explicit isolated runtime authorization.

## Independent contradictions and blockers

1. **Version gate vs capability support:** existing `exporter/native-evidence.mjs:61` deliberately rejects versions other than 0.7.21. That is a conservative compatibility boundary, not evidence that those upstream capabilities are absent. Keep it until candidate fixtures pass; do not widen it from website text alone.
2. **Mission blanket unsupported claim:** parent evidence lane found installed `GET /api/proof?project=<catalog-id>` and `/api/scopes/projects`. This contradicts a blanket claim that installed OpenRig has no project-scoped proof source. It does not validate Sentinel's current mission IDs or its project-root/missionsRoot binding. Parent report should narrow `docs/INTEGRATION.md:50` to current adapter admission, then require explicit project binding/schema/privacy tests before collection. This lane did not independently execute those endpoints.
3. **Raw stream versus notification stream:** parent transport finding is consistent with the published contracts above. A raw event forwarder could disclose data deliberately omitted by Sentinel and cannot reuse view-change IDs as replay cursors. Local journal-change invalidations should remain separate from upstream raw event delivery.
4. **Human-answer capability already installed:** [I5] directly disproves “0.7.26 required because its docs describe the interface.” Job presence still does not authorize use, establish actor assurance beyond app attribution, or prove live availability.
5. **Stale startup guide version header:** published and installed guide header says last validated 2026-10-05 / applies to 0.6.8, while the current body contains later controls and the page is current-site documentation. Use exact source/installed behavior per feature; the header is not a comprehensive compatibility promise.
6. **False continuity guarantee:** schema-valid continuity policy and the generic execution draft do not implement a continuation manager or cross-host native resume. Any plan asserting that needs correction before implementation.
7. **Readiness as delivery/orientation:** published guide explicitly denies this equivalence. A single green startup dot would overstate evidence unless its precise meaning is constrained.
8. **Health and remote completeness:** `/healthz status:ok`, empty findings, successful remote attention and row closure are insufficient for “healthy,” “all work seen,” or “completed.” Acceptance tests must preserve partial/unknown states.

### Cross-lane contradiction pass

Reviewed the [transport/auth report](transport-and-auth.md) and [evidence/identity report](evidence-and-identity.md). Their recommended finite collection, local invalidation and separately bound proof projection are compatible with this lane. The following distinctions must survive integration:

- **Detailed delivery omissions:** the transport lane's installed `daemon/dist/routes/events.js:5–8` adds an implementation restriction to the public “stored events” description. Do not claim that raw event SSE includes all stored delivery evidence.
- **Readiness is a new proof domain:** the evidence lane found a feasible explicit-project reader; it did not establish a generic build verdict, immutable mission IDs or atomic source revision. Preserve directory-rename sensitivity, non-atomic collection window and unknown watcher freshness. Do not enlarge the existing native 1.0 config/digest to add project roots.
- **Notifications must cover new domains:** the currently proposed journal notification has observation cursor and native-sample identity. A future proof-only commit needs an independently advancing domain revision or a deliberately versioned notification extension, without fabricating a legacy observation/native sample.
- **Linked-result facade is not a general route promise:** installed Core app result traversal does not imply that the standalone current-site `GET /api/queue/:id/lineage` route exists in 0.7.21. Keep route-specific capability/fixture qualification.
- **Source effect, projection and UI transport remain separate:** a successful stream, prepared proof receipt or HTTP read does not grant write authority or prove source completeness. The proof reader may mint a transient preparation receipt internally; discard that capability and do not describe it as a proof/work mutation.
- **Read-only proposal versus authorization:** all startup/recovery, human-answer, remote exposure and upstream upgrade recommendations remain proposals. Existing user authorization for bounded Sentinel repairs must not be interpreted as authority to apply unrelated upstream controls.

No additional source-level blocker was found in the peer plans under those conditions. This pass reviewed their reports and compared interface boundaries; it did not rerun their source investigations or test proposed adapters.

Unreviewed: full generated CLI/MCP tool catalog; post-0.7.21 release pages outside the exact list below; supplementary release/marketing pages outside this lane; every runtime/native permission variant; clean upstream release artifact equivalence; active daemon support; remote host/network behavior; live credentials/actor registries; actual continuation routing; production resource limits. **The 1,503 fetched documents are not 1,503 reviewed documents.** Source inspection establishes code presence, not operational qualification. No runtime adoption or test-pass claim is made by this research receipt.

## Targeted newer-release review

These are published release claims, not live qualification of an upgraded daemon. An OpenRig upgrade is outside this research change. Sentinel rollback and OpenRig downgrade are different operations.

- **0.7.22:** restore concurrency defaults to one; `up --timeout` changes CLI wait only, not the daemon's start budget, and a remote timeout remains unknown. `rig_team` adds remote participant labeling. The Codex restart-preview fix reports that earlier preview behavior could write `config.toml`; do not assume every older `--plan`/preview command is read-only without inspecting its implementation.
- **0.7.23:** MCP/ACP instruction/resource support is additional to protocol negotiation. Node minimum is documented as 22.14. Native resumed-conversation proof tightens beyond a foreground process. `keep_alive` is opt-in; seat-pool paths existing does not mean a pool is armed. Twelve additive DB migrations are described, with downgrade after migration explicitly unestablished.
- **0.7.24:** workflow instantiation gains durable operation-key recovery/readback and watch catch-up; MCP grants gain tool allowlists. Do not confuse the workflow key with HTTP `operation-correlation.v1` or promise exactly-once native effects.
- **0.7.25:** community presets may declare `activity_hooks` and `first_input`; these declarations apply only to supporting presets. Recovery notices report whether a capable recipient was found, not that recovery succeeded.
- **0.7.26 startup:** new Claude seats using activity hooks obtain stronger prompt-submission evidence. Managed-restore Read allowances require seats launched on this version; an already running seat is not silently upgraded. Saved startup text can be changed without relaunch, which is still a configuration write and does not prove the running conversation consumed it.
- **0.7.26 routing/security:** default scoped launches exclude daemon Slack tokens/notification target and host bearer variables named by a readable `hosts.yaml`. Reviewed `bearer_file` references are required for cross-host clients that previously inherited those variables. `terminal.inherit_tmux_environment` can bypass that scoped environment. Never put token values in exported/bundled spec `env`. Account labels/applied status do not prove which Claude account a token belongs to.
- **0.7.26 failure/operations:** JSON daemon failures gain a coded envelope; stopped-daemon `ps --json` now emits it on stdout. Clients must handle both versions. A timed-out daemon start can be reconciled by the next start, but this does not authorize Sentinel to start it. Native receipt indexing improves responsiveness, while a new large backlog can still stall requests for seconds; timeouts remain unavailable/unknown rather than empty.
- **0.7.26 rollback:** older OpenRig rejects permission rules containing `ask`; two new additive migrations do not establish database downgrade safety. Published upgrade guidance requires confirmed daemon stop and a backup of the actual database (including its WAL when present), preserving home/DB selection; this lane ran none of those operations. An adapter rollback must preserve data and optional-domain disablement without promising a safe OpenRig package downgrade.

The exact 22 change pages below were read in full from collected text. Their change bodies are at line 4; the upgrade page additionally has lines 5–13 with an example command sequence, reviewed as documentation only.

| Version | Change page | Collected text |
|---|---|---|
| 0.7.22 | [Fixed: A Codex restart preview no longer writes config.toml, Pi and OMP seats read recovered only when their checks agree, and snapshots find a rig by name](https://openrig.dev/whats-new/v0-7-22-codex-restart-preview-longer-writes-config) | `corpus/e2c8cfab54b8ee22b7ed3bde.txt:4` |
| 0.7.22 | [Changed: rig_team marks remote participants, the project list includes declared rigs, and an ESM host can import @openrig/cli/mcp.js](https://openrig.dev/whats-new/v0-7-22-rig-team-shows-network-participants-remote) | `corpus/6d9bbc51b76ca90a2cb95692.txt:4` |
| 0.7.22 | [Added: rig start --concurrency N restores several rigs at once, rig up --timeout sets how long the CLI waits, and daemon.identity_poll_interval_ms sets how often the daemon checks identity](https://openrig.dev/whats-new/v0-7-22-rig-up-timeout-seconds-sets-cli) | `corpus/92ae43e15df4b77214356e9b.txt:4` |
| 0.7.23 | [Added: MCP and ACP endpoints carry instructions and static resources, and explicit ACP agent commands run](https://openrig.dev/whats-new/v0-7-23-mcp-acp-endpoints-carry-instructions-static) | `corpus/f446a2cf7867a7749f7ccd5b.txt:4` |
| 0.7.23 | [Fixed: A fresh install pins a compatible @hono/node-ws, the CLI reports the Node 22.14 minimum consistently, and transcripts and the event stream recover from partial lines and rollbacks](https://openrig.dev/whats-new/v0-7-23-install-data-fresh-install-pins-compatible) | `corpus/9f49c5e6aaecfe4d876addbe.txt:4` |
| 0.7.23 | [Changed: Twelve database updates apply at the first start, and going back after them isn't established, so keep the backup](https://openrig.dev/whats-new/v0-7-23-release-adds-twelve-additive-database-migrations) | `corpus/db52e43c1f71509ff431f402.txt:4` |
| 0.7.23 | [Fixed: A Claude seat's resumed conversation has to be confirmed, not just its process running, a paste submits when a notice shares the line under the input, and auth and billing stops raise attention with typed reasons](https://openrig.dev/whats-new/v0-7-23-claude-foreground-process-alone-longer-proves) | `corpus/08043008e2f34806ad222552.txt:4` |
| 0.7.23 | [Added: Opt-in keep_alive relaunches a seat whose terminal session is lost, and a seat you stopped stays stopped](https://openrig.dev/whats-new/v0-7-23-seat-pool-s-add-whole-rig-hold) | `corpus/f02048ae677a37b88ed713dd.txt:4` |
| 0.7.24 | [Added: rig workflow instantiate --operation-key lets a retried start recover what it created, rig workflow watch catches up on outcomes it missed, and rig mcp token add --allow issues a token limited to the tools it names](https://openrig.dev/whats-new/v0-7-24-rig-workflow-instantiate-operation-key-key-recor) | `corpus/b8a9b992972ab91a3797faba.txt:4` |
| 0.7.25 | [Added: Community harness presets can declare their own activity hooks and take their restore packet as the first input on a fresh handover, and compaction recovery notices reach an agent able to act, or say no one could](https://openrig.dev/whats-new/v0-7-25-community-presets-declare-own-activity-hooks) | `corpus/97bde5ef02a6f1cc8f40da37.txt:4` |
| 0.7.26 | [Added: A Claude seat launched on 0.7.26 no longer stops at Read prompts for its own work files during a managed restore, its permission rules can include ask, and rig seat set-startup-text changes one seat's saved startup text without relaunching it](https://openrig.dev/whats-new/v0-7-26-claude-seat-managed-restore-longer-stops) | `corpus/38afa3b36312da59e12431c6.txt:4` |
| 0.7.26 | [Fixed: A new Claude Code seat that runs Claude's activity hooks counts its startup prompt as sent only when Claude reports taking it, so it no longer shows ready while the prompt sits unsent](https://openrig.dev/whats-new/v0-7-26-new-claude-code-seat-runs-claude) | `corpus/ac966aef2f399b23da724699.txt:4` |
| 0.7.26 | [Changed: If a seat runs cross-host rig commands, point that host's entry in hosts.yaml at a bearer_file before you upgrade: seats started the default way no longer inherit the daemon's bearer variables or Slack tokens](https://openrig.dev/whats-new/v0-7-26-default-scoped-launch-longer-inherits-daemon) | `corpus/3fee61cd984405c02a038ceb.txt:4` |
| 0.7.26 | [Changed: Seats started the default way no longer inherit the daemon's Slack tokens, its notification target or the host bearer variables named in hosts.yaml](https://openrig.dev/whats-new/v0-7-26-default-scoped-launch-longer-inherits-daemon-2) | `corpus/64229aaaf54b765786daf609.txt:4` |
| 0.7.26 | [Changed: An older OpenRig refuses to launch a seat whose permission rules include ask, so record that seat's rules without ask before downgrading](https://openrig.dev/whats-new/v0-7-26-older-openrig-refuses-launch-seat-whose) | `corpus/b868f074c2f9dbd8fc653b1d.txt:4` |
| 0.7.26 | [Changed: Two database updates apply at the first start, both only adding columns or indexes; going back after them isn't established, so keep the backup](https://openrig.dev/whats-new/v0-7-26-release-adds-two-database-migrations-which) | `corpus/7d87564cb685e867eb751515.txt:4` |
| 0.7.26 | [Changed: A --json command whose request to the daemon fails prints one coded error; with the daemon stopped, rig ps --json now prints it on stdout](https://openrig.dev/whats-new/v0-7-26--json-command-whose-request-daemon-fails) | `corpus/67bcc39ddda8b8f129ff0142.txt:4` |
| 0.7.26 | [Fixed: A busy daemon keeps answering while native runners read their receipts, though a large backlog can still hold it for several seconds when it first arrives, and its watchdog and other background passes let other requests run in between](https://openrig.dev/whats-new/v0-7-26-native-runners-receipt-reads-use-index) | `corpus/9df698479204c274eac9c243.txt:4` |
| 0.7.26 | [Fixed: A second rig daemon start finishes a start that ran out of its wait instead of refusing, a member's cwd can name a registered project, and rig auth sign-out removes one person's Codex login files locally](https://openrig.dev/whats-new/v0-7-26-if-rig-daemon-start-ran-out) | `corpus/d63fedd020cd705ed9dbf311.txt:4` |
| 0.7.26 | [Changed: Correction to 0.7.24's notes: after rig provider switch --token-file, OpenRig shows the token's label and whether it was applied, but not which account it belongs to, because Claude doesn't report that](https://openrig.dev/whats-new/v0-7-26-correction-0-7-24-s-notes) | `corpus/8b62bab1f3c76fe884bed5e3.txt:4` |
| 0.7.26 | [Changed: Stop the daemon, back up its database, install 0.7.26, then restart it; your agents keep running](https://openrig.dev/whats-new/v0-7-26-run-upgrade-environment-owns-daemon-keeping) | `corpus/5f9102e031e2ca3e210cc093.txt:4` |
| 0.7.26 | [Changed: Experimental and unsupported, as before: smaller rig network and seat-pool pieces; nothing arms a pool yet](https://openrig.dev/whats-new/v0-7-26-experimental-unsupported-before-smaller-rig-netw) | `corpus/c038c560fa08006a71b95b5c.txt:4` |

## Installed source references

All paths and line numbers in this table refer to the inspected **installed `@openrig/cli@0.7.21` package**. Public documentation URLs above identify the corresponding current contracts; compiled JavaScript line numbers are not mapped to unverified upstream TypeScript revisions.

| Ref | Package-relative file and line |
|---|---|
| I1 | `daemon/docs/reference/rig-spec.md:193` |
| I2 | `daemon/docs/reference/agent-spec.md:147` |
| I3 | `daemon/docs/reference/operation-correlation.md:3` |
| I4 | `dist/commands/mcp.js:30` |
| I5 | `daemon/dist/routes/core-app.js:58` |
| I6 | `daemon/dist/server.js:478` |
| I7 | `daemon/docs/reference/health-diagnosis.md:381` |
| I8 | `daemon/docs/reference/agent-startup-guide.md:12` |
| I9 | `daemon/docs/reference/execution-platform-contract.md:105` |

[I1]: #installed-source-references
[I2]: #installed-source-references
[I3]: #installed-source-references
[I4]: #installed-source-references
[I5]: #installed-source-references
[I6]: #installed-source-references
[I7]: #installed-source-references
[I8]: #installed-source-references
[I9]: #installed-source-references
