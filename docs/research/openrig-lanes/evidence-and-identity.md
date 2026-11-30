# OpenRig evidence, project binding, and identity research

Research date: 2026-11-30. Research and proposed contract only; no adapter, daemon, configuration, credential, or live-session changes made by this lane.

## Decision for the compatibility plan

**Project-bound mission indexing and current proof readiness are feasible on the installed OpenRig 0.7.21.** The earlier blanket conclusion that there is no usable mission producer is too broad. `GET /api/proof?project=<catalog-id>&projectRoot=<expected-root>` resolves an explicit catalog project and returns its mission/slice/item readiness. It does not establish mission outcome acceptance, publication, or a generic CI/build verdict. The existing Sentinel native 1.0 configuration and payload cannot safely acquire new fields: introduce an optional separately versioned project-proof scope, configuration digest, storage projection, and read endpoint.

**The reviewed message producers do not establish immutable identity at both endpoints.** They support retained address-level dispatch/delivery records and mailbox custody, not verified seat-to-seat history or a cross-pod traffic matrix. Keep these precise evidence gaps visible while implementing the proof reader; changing titles or hiding placeholders alone does not implement an evidence source.

Installed package metadata is `@openrig/cli 0.7.21`; the handoff records build `255fa708`. The current published execution-platform reference identifies itself as 0.7.26. Website documentation is discovery and design evidence; the installed route/type/implementation is the compatibility authority for this consumer. No 0.7.26 binary/source interoperability campaign was performed.

## Exact source references

`D` below means `daemon/dist/` within the installed `@openrig/cli@0.7.21` package. `S` means the Sentinel repository root. Line ranges identify the reviewed implementation, not a promise that future package versions have identical lines. Installed JavaScript citations remain package-relative because their upstream TypeScript source-line mappings were not verified.

| Ref | Installed source and reviewed lines | Relevant fact |
| --- | --- | --- |
| P1 | `D/routes/proof.js:68–134,165–201` | Explicit project selection, qualified scope conflict checks, root guard, read response, and selected-project bounds. |
| P2 | `D/domain/workspace/project-read.js:14–74,88–147,149–168` | Realpath containment, declared project-ID conflict, custom missions-root containment, catalog lookup, expected-root conflict, bounded scope resolution. |
| P3 | `D/domain/workspace/project-catalog.js:24–77` | Catalog requires IDs and roots; duplicate IDs fail; optional `projects[].rigs` is an explicit unique association of **rig names**, not immutable rig IDs. |
| P4 | `D/domain/proof/judgments.js:192–270` | Evidence hashes, current item/policy revisions, authorized judges, accept/reject/withdraw evaluation, and readiness states. |
| P5 | `D/domain/proof/judgments.js:385–452,488–507` | Mission composition/dependencies, active-project calculation, authored status separation, non-atomic asynchronous read. |
| P6 | `D/domain/proof/judgments.d.ts` (Judgment, ItemReadiness, ScopeReadiness, MissionReadiness and project-read declarations) | Typed judgment subject and evidence references; item/readiness vocabulary; project read is not an atomic snapshot. |
| P7 | `D/routes/scopes.js:45–54,79–169` | Project list, explicit project-bound mission/slice indexes; do not borrow global watcher freshness. |
| P8 | `D/routes/missions.js:34–146` | Generic mission read uses selected workspace indexer; complete operation writes authored status. Neither proves catalog-project binding or acceptance. |
| M1 | `D/routes/queue.js:1768–1824` | Inbox list is destination-address scoped; outbox read accepts sender address or rig name; writer derives sender from transport. |
| M2 | `D/domain/outbox-handler.d.ts:31–51`; `D/domain/outbox-handler.js:769–787` | Public outbox includes sender/destination addresses and optional destination guard, but no immutable sender identity pair or public provenance principal. |
| M3 | `D/domain/outbox-handler.js:431–442,700–755` | Private persistence contains provenance; retained-list selection; ambiguous sending recovery remains indeterminate, not safely unsent. |
| M4 | `D/domain/inbox-handler.d.ts:4–31` | Inbox states pending/absorbed/denied; absorbed queue-item reference; address endpoints, no immutable node/generation pair. |
| M5 | `D/domain/queue-repository.d.ts:134–164,292–351,1048–1055` | Queue delivery, pickup and permission-origin facts are distinct; source/destination session labels do not establish historical immutable endpoint custody. |
| M6 | `D/domain/finite-telemetry.js:13–17,75–76`; `D/domain/seat-identity-store.d.ts` (identity-store declarations) | Finite events/tenures use distinct fields; current identity observation cannot retrospectively identify a message sender/recipient. |
| S1 | `S/exporter/native-evidence.mjs:20–25,51–103` | Exact native-config fields, pinned 0.7.21 boundary, disabled mission projection, unchanged original checkpoint transaction, native best-effort path. |
| S2 | `S/tools/native_evidence.py:52–78,112–114` | Exact native 1.0 payload validation and immutable first native-config digest. |
| S3 | `S/web/assets/live-adapter.js:85–114` | Current build placeholder, no verified mesh/matrix edges, and mission coverage presentation. |

Useful installed-package entry points in `@openrig/cli@0.7.21`: proof route `daemon/dist/routes/proof.js:165`, proof semantics `daemon/dist/domain/proof/judgments.js:192`, project aggregate `daemon/dist/domain/proof/judgments.js:505`, and public outbox projection `daemon/dist/domain/outbox-handler.js:769`. Sentinel's [native evidence implementation](https://github.com/OOOffsite/sentinel/blob/eb74d06/tools/native_evidence.py#L112) contains config admission at line 112; the [native evidence reference](../../reference/native-evidence.md) describes the existing compatibility boundary.

## What the existing UI can truthfully display

| Surface | Producer and response fields | Implementable presentation | What it does not establish |
| --- | --- | --- | --- |
| Mission coverage | Explicit-project proof response `missions[].name`; optionally project-bound `/api/scopes` listing | Configured scope count, scopes successfully read, unknown/missing scopes, and selection basis | Whole-project coverage when an allowlist or read budget selects a subset; immutable mission identity across a directory rename |
| Mission readiness | `missions[].state`, `.historicalStatus`, `.revision`, `.slices[]`; scoped mission read returns the same mission object directly | Current active missions grouped ready/not-ready/unknown/legacy; explicitly report authored active/release-candidate/planned status separately | Accepted or completed mission outcomes; release or publication success |
| Proof requirements | `missions[].slices[].readiness.items[].state`, `.revision`, `.configured`; slice `.id`, `.scope`, `.eligible`, `.dependsOnBasis` | Current accepted/pending/rejected/withdrawn/unknown requirement counts, with full denominators for successfully read scopes | A generic build/CI result; the number of missions accepted |
| Retained mission chart | Successive Sentinel samples of these counts and revisions | A chart named **Mission readiness over observed samples** or **Accepted proof requirements**; holes on missing samples; allow decreases | A cumulative completion curve, continuous source history, time of acceptance between samples, or past values before collection |
| Build verdict | No generic producer found in the reviewed installed routes/types, targeted build/CI-verdict source searches, or reviewed pages | Keep an explicit unsupported build state until a specific producer and subject mapping are validated | A PASS artifact attachment, workflow step closure, queue `done`, or generic accepted requirement is not proof a specific CI run passed |
| Directed message mesh / cross-pod matrix | `/api/queue/outbox/list` supplies addresses and optional destination `guardBinding`; inbox supplies address-level custody | Existing retained dispatch/delivery histogram; optionally a separately labeled address graph after review | Verified seat-to-seat or occupant-to-occupant edges, historical team membership, complete traffic totals |

The native project aggregate deliberately includes only missions whose `historicalStatus` is `active` or `release-candidate` (P5). It returns all indexed missions alongside that aggregate, so a consumer must explain its denominator. Empty active composition is `not-ready`, not a fabricated pass. Missing manifest returns mission `legacy`; dependency errors and unknown/legacy slice readiness make mission readiness unknown. Preserve these distinctions instead of converting all non-ready values to failure or zero.

The actual nested path for accepted requirements is `missions[].slices[].readiness.items[].state === "accepted"`. For a `scope=<mission>` request, start at `slices[]` instead. Slice readiness is ready only when configured, without issues, with nonempty all-accepted current items. Acceptance becomes unknown when evidence bytes, policy revision, or item revision no longer match; reject and withdraw remain distinct; an `everyJudge` policy must satisfy all required judges (P4). A count can decrease without data corruption.

Published [work-tree guidance](https://openrig.dev/docs/work-tree#keep-the-check-with-the-change) explicitly separates attaching a result from accepting a requirement and publishing a change. `rig proof add --artifact-type qa --verdict PASS --candidate-sha ...` is a supplied evidence artifact. A future build card may show a **build-specific proof requirement accepted** only when an explicit reviewed binding identifies that requirement and its exact subject; it must not silently relabel generic proof acceptance as CI success. A genuine CI adapter needs repository identity, commit SHA, workflow/job or build identity, run ID/attempt, status/conclusion, observation time and producer provenance. No such generic native response was verified in this lane.

## Proposed additive project-proof contract

The following names and bounds are a concrete **proposal**, not existing flags or APIs.

### Local configuration and binding

Add `project-proof-config` schema `1.0.0`, selected through a new explicit exporter option such as `--proof-config`. Keep the existing `--native-config` bytes, digest calculation and schema `1.0.0` unchanged. Proposed strict fields:

| Field | Contract |
| --- | --- |
| `schema_version` | Literal `1.0.0` for this separate contract. |
| `source_namespace` | Must equal the already configured original exporter/Sentinel namespace; not an alternate source. |
| `rig_id` | Exact immutable rig ID, validated against the existing exporter rig filter and current daemon inventory. |
| `rig_name` | Current name required for the inventory equality check; not a durable identity on its own. A rename requires reviewed new binding, not silent adoption. |
| `project_id` | Explicit catalog identifier, validated by installed project grammar. Never infer it from Sentinel title, cwd, mission name, or first catalog entry. |
| `project_root` | Expected canonical project root. Local configuration only; use `projectRoot` query guard and verify returned canonical root. |
| `missions_root` | Expected canonical missions root, including an authored nested root; compare response to configuration. No raw root appears in public API or OTLP projection. |
| `mission_selection` | Discriminated `{"mode":"allowlist","scopes":[...]}` or `{"mode":"project"}`. Scopes are mission **directory scope names** supported by this API, not presumed immutable UUIDs. Reject duplicates and traversal. |

The reviewed `workspace.yaml` association is `projects[].rigs: [<rig-name>, ...]` (P3). Multiple matches fail; absent association is not an implicit binding. The public project listing does not supply an immutable rig-ID association. Therefore the consumer configuration is an explicit operator-reviewed mapping of source namespace + immutable rig ID to catalog project/root. If catalog rig-name associations are separately reviewed, record that as supporting evidence; do not require new daemon filesystem scraping or equate it to immutable historical custody.

Pin the normalized new configuration under its own journal metadata key, e.g. `project_proof_config_v1`. The existing `native_config` must not be rewritten or broadened. A changed project/root/selection needs a deliberate new projection/configuration lifecycle; retain prior samples under their original digest. Use a keyed pseudonymous public binding identifier if the config digest contains filesystem-derived material; keep the raw normalized config and root strings local.

### Collection and source validation

1. Reuse the existing exporter process, source namespace, exporter instance, HMAC salt, original collection and checkpoint writer. The original pinned exporter transaction remains authoritative. No second exporter, private database reader, new per-seat hook, queue mutation or proof judgment operation.
2. Feature negotiation accepts only the actually tested OpenRig version, initially exact `0.7.21`. Read the existing version/rig/boot boundary and validate immutable rig ID plus unique current rig-name match. A 0.7.26 documentation page does not qualify a 0.7.26 daemon.
3. Verify catalog project selection with bounded `/api/scopes/projects` metadata; resolve the configured ID and roots. For data call `/api/proof?project=<id>&projectRoot=<expected-root>`, adding `scope=<mission-directory>` for allowlisted reads. Always send explicit project; never use transport-session default selection or configured workspace fallback. Returned `project.id/root/missionsRoot/selectedBy` must match. P1 returns `409 project_changed` on root mismatch; P2 rejects missing roots, identity conflicts and missions-root escapes.
4. Prefer a small explicit allowlist for initial deployment. A project-wide read evaluates all missions and evidence. P5 explicitly says the yielding read is **not atomic and not a hard time bound**; a request timeout does not prove daemon work ceased. Begin with a proposed 1 MiB response cap, at most 16 configured mission scopes and a strict per-cycle optional budget; mark unsampled scopes partial. Final limits require measured fixtures and daemon interoperability, not this research report. Do not silently lengthen or replace the current native collector's 1.5-second budget.
5. Recheck source version, boot and rig identity after collection, and recheck project/root association. A changed boundary rejects that sample and produces a named unavailable reason. These checks prevent mixed identity; they do **not** turn file-based proof evaluation into an atomic snapshot. Record collection start/end and `consistency: "non_atomic_read"`.
6. Catalog project responses intentionally set `sourceObservation: {state:"unavailable",revision:"unverified"}` because the watcher only covers the selected workspace (P1:176–178). Preserve it separately from successful synchronous read time and receiver receipt time. Do not substitute `/api/scopes` global watcher state or claim source revision freshness.
7. GET proof returns a preparation receipt used by mutation workflows. Discard this receipt and all capabilities, `preparedEvidence`, reasons, item text, raw actor identity, filesystem references and evidence bytes. Do not request evidence preparation. Read-only here means no work/proof mutation; the existing read route may mint its own transient preparation receipt.
8. Emit allowlisted metadata only. Reject malformed enums, duplicate identities, excess rows, unbound roots and invalid timestamps before persistence. A timeout, response-size limit, unavailable source or failed subset is not a successful empty project. Preserve known absence, unknown and zero separately.

### Envelope, persistence, and replay

Use a new OTLP scope such as `sentinel.openrig.project-proof`, scope version `1`, alongside unchanged old scopes. A strict new payload includes schema version, new config digest/binding identifier, source version/boot, observed time, collection window, named domain state/reason, selection basis, per-scope current readiness/authored state, hashed revision tokens, bounded requirement counts, returned/selected counts, and coverage gaps. No build verdict field is populated from generic readiness.

Raw project/mission directory names need not be published. Derive pseudonyms using the existing private HMAC salt and domain separation over source binding + project identity + mission scope + slice identity. Explicitly label directory-based mission identity as rename-sensitive. Do not pretend a renamed folder is the same immutable mission without another verified ID producer.

Add separate projection/sample tables and independent digest pinning. Anchor samples to the existing journal receipt progression using the same persisted admission and replay principles as native evidence; retain the original records/cursors untouched. An optional new endpoint such as `/api/v3/project-proof` serves this projection; do not add fields or new enum members to existing strict v1/v2 responses. Feed notification must advance when this domain commits even if no legacy observation changes. A native-only/proof-only update must become visible to the browser without fabricating a legacy record.

The new notification contract must separately represent a persisted `project_proof_revision` (or an equivalent explicitly versioned journal revision covering this domain). The existing pair `observation_cursor` + `native_sample_id` is insufficient: a project-proof-only commit can leave both unchanged. Advance the proof revision transactionally with each new proof projection, and include it in the new endpoint's snapshot and notification/resume token. On reconnect, the client compares that revision and reads the committed projection; a lost notification cannot strand it at an old proof view. Preserve the original cursor meanings and v1/v2 response shapes rather than encoding proof progress as a fabricated observation or native sample.

Store actual sample order, received time and observed time separately. Deduplicate exact normalized envelopes. Persist acceptance/admission outcomes so clock rollback, daemon boot change and replay cannot reinterpret history. Current cards become stale when their observation ages; retained graphs still show the recorded historical samples. Sampling gaps remain gaps. Each chart specifies whether it covers all selected scopes or only the successfully observed subset; never graph a failed read as zero accepted requirements.

## Identity and custody: what remains unavailable

An immutable observed seat uses the actual source/host context, immutable rig ID and node ID. A particular occupant/execution also needs the producer's actual generation/tenure identity. Native conversation UUID, stable seat identity, process generation, environment binding and viewer connection are distinct; a new process can resume the same conversation. See [execution/platform identity distinctions](https://openrig.dev/specs/execution-platform-contract#keep-the-identities-and-responsibilities-separate).

Outbox writing derives `senderSession` from transport identity, but the public read projection exposes only its address plus destination address, delivery metadata and optional destination `guardBinding {nodeId,session,occupant,pane}` (M1/M2). Private writer provenance is not public immutable endpoint proof. Inbox adds absorbed/denied/pending custody and an optional absorbed queue-item reference, not sender/recipient immutable generations (M4). Neither delivery nor absorption proves comprehension or task success.

Queue transition, queue row, outbox ID, inbox ID, native session ID and occupant-generation ID are different record identities. A shared timestamp or address is not permission to merge them. Present task dependencies/hand-offs only when a source records that exact relationship. Keep name changes and occupant swaps from retroactively rewriting retained message history. Present-day node/pod membership cannot classify old messages into historical pods.

To enable a verified directed mesh, require a source projection recording **both** endpoint immutable node/rig identity and relevant occupant generation at the message event, an opaque message/relationship identity, stage and timestamp, source host/boot or durable store context, identity basis, and explicit retained coverage. Per-endpoint unknown must remain unknown. Do not scrape the daemon database for private provenance or add global hooks to obtain it. No qualifying public both-endpoint projection was found in this installed review.

Current published [recorded queue lineage](https://openrig.dev/docs/daemon-http-clients#recorded-lineage-for-a-queue-row) describes `/api/queue/<qitemId>/lineage`: typed reply-to/handed-off-from/blocked-on edges; limits and unresolved references; same-daemon scope; overall `completion.status: unknown`. The installed 0.7.21 queue route inventory reviewed here does not contain that GET endpoint. Even after separate version qualification, a work-lineage graph is not immutable transport traffic, and closed-as-recorded is not successful goal completion.

Finite telemetry [history/error semantics](https://openrig.dev/docs/telemetry#unknown-history-and-errors) explicitly retain unknown history completeness and distinguish host identity, boot epoch and null durable sequence-space identity. A boot epoch is not proof of durable database identity. Cross-boot overlap or cursor recovery must not manufacture continuity. The telemetry [exporter mapping section](https://openrig.dev/docs/telemetry#independent-exporter-mapping-and-limits) explicitly rejects queue-transition joins to current owner/seat/tenure and distinguishes sampled seat inventory from an activity event stream.

## Acceptance and rollback cases

These are implementation acceptance requirements, not tests claimed to have run for an unimplemented adapter.

- A catalog with two projects containing the same mission folder returns only the explicitly selected project. Duplicate project IDs, mismatched declared project IDs, moved catalog roots, symlink escapes and changed nested missions roots produce named unavailable/conflict outcomes, with no fallback to another project.
- A missing or ambiguous rig-name association cannot silently establish immutable binding. A changed rig ID, duplicate name, daemon boot or source version invalidates a mixed sample. Changing only the proof configuration cannot rewrite native 1.0 digest or original exporter checkpoint.
- An authored complete mission with unaccepted requirements does not increment accepted/ready counts. Planned versus active/release-candidate composition is visible. Empty, legacy, unknown, withdrawn, rejected and ready states retain distinct semantics.
- Evidence-byte changes, item/policy revision changes, unauthorized judges and `everyJudge` requirements produce the installed readiness results. Missing/cyclic dependencies yield unknown eligibility. Current counts may decrease and replay retains previous samples.
- A PASS artifact, queue done, workflow handoff or workflow done cannot fill a CI success counter. Only an explicitly bound producer and exact build subject can populate a future build-specific surface.
- Reused sender address, rig rename, occupant replacement, missing destination guard and unknown pod membership do not generate verified mesh/matrix edges. Partial transport windows never become fleet totals.
- Missing/capped/slow proof reads create partial/unavailable observations without zeroing accepted counts. A proof-only commit advances its separately represented notification revision while `observation_cursor` and `native_sample_id` remain unchanged; the browser refreshes the proof projection. Reconnect after a lost notification detects that revision change and uses committed receiver state. Replay preserves its domain revision and historical sample selection. Last known state is visibly stale after its TTL.
- The exact pinned exporter interoperability fixture verifies that unchanged legacy input/output, instance, namespace, checkpoint ownership, retry behavior and v1/v2 API schemas survive with the new feature disabled and enabled. Bound time/size limits and any schema bump are recorded.
- Rollback disables only the optional proof feature, stops the relevant Sentinel/exporter process through the existing owner, and retains old and new journal evidence plus checkpoint. Older binaries may use a validated compatible additive database or an online-backup restore; verify that before claiming downgrade support. Never delete a live checkpoint, rewrite old digests, restart OpenRig, or lose retained history to make a UI pass.

## Review inventory and limitations

The shared corpus was downloaded by the parent research coordinator; this lane did not duplicate downloads. The parent reports 1,503 fetched documents from 1,503 corrected discovered URLs, with no unresolved failures. The original matrix 404 was resolved to the indexed Markdown URL and is preserved in the collection receipt. **Fetched is not reviewed.** This lane's exact page-content review is five HTML-derived text documents below. Index/manifest discovery, source searches and local source excerpts are separate coverage; no claim of full-site review is made.

| Page reviewed | Coverage actually read | Corpus text file | HTML SHA256 |
| --- | --- | --- | --- |
| [Work tree](https://openrig.dev/docs/work-tree) | Entire normalized page; especially `#keep-the-check-with-the-change`, `#see-which-work-counts` | `3c4e883a40e36704a1695da2.txt` | `a8ccf5532986d1e4c79dca64344f8fcd6ad89d48abc5a67ac3189fb94f9726fc` |
| [Workflows](https://openrig.dev/docs/workflows) | Entire normalized page; especially `#finish-a-step-and-hand-on-the-work`, `#change-a-running-plan` | `b64b1bf4c4b0c9899d847d19.txt` | `0ca8425d829287f42cea49f1300ef3ed1e6923b997ba35cdf61f04af9d2f2de2` |
| [Finite telemetry](https://openrig.dev/docs/telemetry) | `#unknown-history-and-errors` and `#independent-exporter-mapping-and-limits` | `70c67a5c45c59f26f1883460.txt` | `e6bb03a49f3e56613e9a514714f38f809b8f00629126911d6468c5ea7a66818e` |
| [Daemon HTTP clients](https://openrig.dev/docs/daemon-http-clients) | `#recorded-lineage-for-a-queue-row` only | `50d8fcd6a6fb6fa9d9598f23.txt` | `ee507fd8b0b497df80e556aab05e25ba17fe2cb2d8a17a39479c45e7e225959a` |
| [Execution/platform contract](https://openrig.dev/specs/execution-platform-contract) | `#keep-the-identities-and-responsibilities-separate`, `#proposed-generic-platform-seam-not-implemented`, version footer | `32adb329076252045392203f.txt` | `c879ff90aed3c6280cc09dbd3ee02165045aa37657973e39347d168208bbc2e0` |

Corpus root in the authoritative Sentinel checkout: `build/openrig-docs-research/20261130/corpus`; retrieval/provenance resides in the adjacent `ledger.json`. These local research artifacts are not assumed to ship with the public documentation. These five entries were fetched 2026-11-30 approximately 08:23:40–08:23:52 UTC. `llms.txt`, discovery manifest, and seed/index material were used to find relevant pages, not counted as comprehensive content review. Messaging, rosters and author-contracts appeared in index searches but their full content was not reviewed in this lane. Installed source review covers the specific references above, not the whole daemon.

A provider rate-limit interruption required a resumed research turn. Findings were preserved, then checked with bounded targeted reads; supplementary site review was curtailed to finish the implementable contract. UltraCode was requested, but no matching tool is exposed in this session's tool metadata, and the parent reports no local executable. The actual fallback was direct installed-source review, `rg`, and the coordinator's cached corpus; no UltraCode analysis is claimed.

Validation: required `tests/test_module.py` ran with the existing Harbor tool environment's Python interpreter: **12 tests passed**. Earlier attempts with system Python and the checkout `.venv` failed at import because `jsonschema` was absent; no dependencies were installed. This is baseline module validation for a research-only document, not validation of the proposed adapter or a live 0.7.26 deployment. No daemon reads requiring credentials, mutation calls, upstream changes, live source capture, releases or deployments were performed by this lane.
