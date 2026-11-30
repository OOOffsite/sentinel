# OpenRig specs and guides: reviewed evidence and Sentinel implications

Research date: 2026-11-30. This is a read-only follow-up to [evidence and identity](evidence-and-identity.md). No code, runtime, configuration, credentials, upstream files, services or releases changed. The cached assignment contains 19 pages: **15 fully read and four section-reviewed**. Exact files, hashes, ranges and unread portions appear below. No refetch or agent launch occurred.

## Findings that change or sharpen the plan

### A declared-relationship layer has an installed producer

The earlier absence finding applies to **observed communication with immutable endpoints**, not every graph. Installed `@openrig/cli@0.7.21` already has a concrete read-only source for declared local-node relationships:

- `GET /api/rigs/:id` returns the persisted rig, nodes and edges. Source: `daemon/dist/routes/rigs.js:212–219`; `daemon/dist/domain/rig-repository.js:906–931`.
- Each edge includes `id`, `rigId`, `sourceId`, `targetId`, `kind`, `createdAt` and optional `targetRef`. Crucially, `rowToEdge` assigns `targetId = row.target_ref ?? row.target_id`; a string in `targetId` alone therefore does not prove immutable node identity. Source: `daemon/dist/domain/rig-repository.js:1165–1174`.
- `GET /api/rigs/:id/graph` projects local edges as `{id, source, target, label}` and explicitly omits edges with `targetRef`. Source: `daemon/dist/routes/rigs.js:221–265`; `daemon/dist/domain/graph-projection.js:130–137`. It also adds inventory/activity overlays; prefer the simpler persisted rig read for an adapter that only needs declared relationships.
- `rig whoami` emits local `edges.incoming/outgoing`, but the peer projection is `logicalId` and `sessionName`, not immutable peer node ID. Source: `daemon/dist/domain/whoami-service.js:145–169`. It is useful orientation, not the strongest collector identity surface.

Concrete adapter conditions: bind the immutable rig ID and source namespace, validate returned `rig.id`, require each local endpoint in returned `nodes[].id`, reject or separately mark `targetRef`, allowlist known edge kinds, and project only IDs/kind/coverage. Discard raw binding/session/path fields from the broad source response. Use the established HMAC and identity rules, a separately versioned optional projection, its own persisted notification revision, and the unchanged legacy checkpoint writer. Retain a sampled relationship revision; a later changed graph must not rewrite historical topology. An empty successful snapshot differs from a failed read.

The UI can call this **Declared relationships**, with explicit static direction and edge labels. It cannot call the edges messages, deliveries, custody, granted permissions, or activity; no traffic thickness, pulse, or count follows from them. A cross-pod **relationship count** could be a separately labeled derived view after pod identity is qualified, but would not implement the existing traffic matrix. This provides real data without relabeling missing traffic as available.

The [edge reference](https://openrig.dev/specs/edge-types#what-edges-actually-do-today) says `delegates_to` and `spawned_by` constrain launch order; `delegates_to` also selects queue escalation; `escalates_to` supports specific same-daemon fallback escalation. It expressly [does not imply message routing, permissions, or transport](https://openrig.dev/specs/edge-types#what-edges-do-not-do-today). Deferred cross-rig addresses can remain unresolved. The installed graph implementation confirms that deferred targets are excluded. No new transport identity producer was found here.

### Bundle compatibility records exist, but their subject is narrow

The [bundle formats contract](https://openrig.dev/specs/rigbundle/formats#run-records-and-status) defines private `openrig.run-record/v1` records and generated `bundle-status.v1` public labels. Installed 0.7.21 ships these schema files under `daemon/docs/reference/schemas/`:

- `run-record.v1.schema.json:25–70`: `subject` is either a closed team identity (`source`, `configurationId`, `packageDigest`, `assembler`) or a harness check. A harness check explicitly cannot upgrade a team label.
- `run-record.v1.schema.json:212–270`: `outcome.steps[]` has `id` and `result` (`PASS`, `FAIL`, `BLOCKED`, `NOT_RUN`), plus assistance count, recorder and time; only bounded `publicNote` is intended to reach public status.
- `fixtures/valid/run-record/team-pass.json` illustrates a native-workflow record with receipt hash and source/configuration/package/environment. It is a schema fixture, not an observed passing run in this research.

Public status is generated with `openrig.status-rule/v1`, per configuration and platform: `known_problem`, `tested`, `tested_with_help`, `partly_tested`, `not_tested`, or `status_unavailable`. Withdraw/supersede/resolve relations and explicit evidence reuse matter. Empty evidence is not tested; unreadable records are unavailable. A `bodyDigest` protects canonical status-file consistency, not independently authenticated authorship. Private paths, accounts, hosts and receipt text must not leak through a consumer.

This is a genuine reusable compatibility format, not evidence that the Sentinel user's current application build passed. The reviewed daemon source search did not locate an automatic `run-record/v1` writer or `status-rule/v1` runtime route. The documentation names Fleet, Dev QA and maintainers as record authors and the registry status generator as publisher. Consequently a future **Bundle compatibility** card requires an explicitly selected record/status producer, exact subject match, source/version provenance, privacy filtering and freshness policy. No live registry status or private run record was fetched here.

A bundle build itself also produces a concrete identity result: installed `daemon/dist/routes/bundles.js:668–674,804–807,892–895` returns source/configuration/package/archive/assembler fields and emits `bundle.created`. Its inspect response includes `digestValid`, `integrityResult` and `behaviour` (`:1041–1058`), and install audit has a history route (`:1072`). These facts describe packaging, self-consistency and installation. They do not certify application tests or mission completion. A package digest excludes manifest metadata and host-resolved resources; it cannot replace an execution binding.

The original finding therefore stands precisely: **no generic application CI/build-verdict producer was verified**. A typed, subject-bound bundle or runner compatibility adapter is a different optional domain, not a reason to populate the existing build-success placeholder from unrelated PASS values.

### Runner receipts refine evidence vocabulary, not generic success

Current published [runner contract](https://openrig.dev/specs/harness-runner-contract#optional-run-bound-native-input-and-wake-version-1) describes a run-bound channel with `runId`, `requestId`, sequence and saved acceptance/submission/result stages. Its native-delivery section distinguishes retained receiver custody, native submission and actual model-work result. Receiver-map loss can yield `receiver_state_lost`/indeterminate; uncertain work is never retried through typed fallback. A dedicated wake's completed answer requires the correct invocation; unknown ownership cannot be replaced with old output. Managed Pi/dsh turn reports have their own sequence family.

These are valuable **destination run/custody** distinctions. They do not independently establish a source node/generation for every message, nor authorize Sentinel to read credentials, submit work, or join public address records to current seat identities. The transport lane is qualifying any exact native receipt read separately. The existing same-host declared graph cannot fill this missing historical sender/recipient proof.

The [identity section](https://openrig.dev/specs/harness-runner-contract#3-identity-report-the-conversation-once-in-the-launch-record) uses one attempt-bound launch result with harness/native reference and free-text producer. It is launcher-reported, not independently observed. Per-launch credentials identify the reporting run; generation metadata alone is attribution, not authentication. Community preset documentation describes both the legacy install-token path and optional run-bound behavior: do not collapse them into one assurance level.

The [conformance checker](https://openrig.dev/specs/runner-conformance) has `--json` output and exit 0/1/2 with advisory cases that do not affect pass/fail. It uses a fake ACP agent without a real daemon, model or credentials. Its full case list checks prompt framing, generation, ordering, permission paths, resume and exact first input. It expressly does not qualify the real agent/model or OpenRig's interpretation of reports. This can justify **runner compatibility evidence for named versions**, never generic readiness or application-build success. No conformance campaign was run by this research lane.

### Guides reinforce project and host boundaries

The [multi-machine guide](https://openrig.dev/guides/multiple-machines#keep-files-and-access-explicit) explicitly says pairing does not synchronize repositories, missions, credentials or agent context. Host aliases are local routing names; every remote queue operation selects a host. Delivery is not pickup. Queue handoff across databases requires reconciliation rather than an assumed global atomic transaction. Thus retain source host/namespace, remote-vs-local custody and project scope separately; a common mission folder name across hosts is not identity.

The growing-team examples are labeled illustrative terminal simulations. They separate creating a mission/slice, assigning queue work, handing implementation to QA, conducting separate code review and recording findings. Do not use their example output or screenshots as evidence for runtime activity or automatic mission acceptance. The HA-pair guide explicitly calls its pattern coordination through externalized records, not lossless automatic restoration. The factory guide describes a starting three-pod topology, not evidence that every configured role ran.

## Version and contradiction handling

The author/runner pages mark parts as draft even while documenting released interfaces: declarations/identity/activity originated in 0.7.6, selected activity/permission interfaces in 0.7.8, and later optional behavior appears in current source. Draft vocabulary such as a generic HarnessSpec/DeploySpec loader and a generic execution-platform seam remains unimplemented. A page's presence in release documentation is not capability support.

The inspected spec footers identify OpenRig 0.7.26; installed package qualification in this report is only 0.7.21. The edge and bundle pages additionally retain historical whole-document validation dates/commits from the 0.6.6 cut. Older guides are explicitly dated April 2026. Treat each as its stated evidence, not a universal compatibility claim.

One visible documentation disagreement matters: taxonomy calls `escalates_to` informational today, while the more specific edge page documents fallback escalation, and installed source has deferred-target handling. Prefer the exact source/operation contract; do not repeat the broad taxonomy statement as the current implementation. Similarly, taxonomy's portable-bundle analogy does not override the author contract's warning that declarations do not hydrate external runtimes, credentials, images or live sessions. Neither contradiction changes the boundary between declared relationships and observed traffic.

## Exact review inventory

The source assignment is `build/openrig-docs-research/20261130/specs-and-guides-assignment.json`; cached text files below are under its adjacent `corpus/`. These are local research artifacts, not assumed published assets. Hashes are the assignment's HTML SHA256 values. Full means the complete cached normalized text was read, not that every linked page, interactive UI or executable example was inspected. Section ranges below are zero-based, half-open Python character offsets in that exact cached text, allowing the partial review and unread remainder to be reproduced. All 19 assigned pages have a receipt; four retain explicit unread sections.

### 01. guides — FULL

[Source page](https://openrig.dev/guides) · Corpus `c79ea1a73bb3ad8fcd214cf8.txt` · HTML SHA256 `0a497e7e824536af21530b8d9f56ecfbf04b09503c753f3d461727049dae9aa1`.

Read: [0,183) of 183 characters. Unread: none in cached text.

Index copy only; the cached page says Loading guides. Its linked guide content is covered separately, not inferred from the index.

### 02. guides/after-conductor-cloud — FULL

[Source page](https://openrig.dev/guides/after-conductor-cloud) · Corpus `494edb5576fd3cde03651f70.txt` · HTML SHA256 `601782d666882c35b8dad9b5e2b096dfba282b28d263ca2e717bf290ffe464f3`.

Read: [0,2191) of 2191 characters. Unread: none in cached text.

Manual project migration example, explicitly not tested migration and not conversation/worktree/settings transfer. Setup reference points to v0.7.26; no Sentinel migration proof.

### 03. guides/claude-vs-codex — FULL

[Source page](https://openrig.dev/guides/claude-vs-codex) · Corpus `fcb055509c361c5c57088ee3.txt` · HTML SHA256 `498f41bb092606118fd03e211faf0806428a8097047112d97f5e43eaf669bad3`.

Read: [0,1411) of 1411 characters. Unread: none in cached text.

April 2026 model/harness observations, explicitly historical. Do not hard-code performance or compaction judgments into current telemetry.

### 04. guides/factory-topology — FULL

[Source page](https://openrig.dev/guides/factory-topology) · Corpus `6441c4fd84d2e61a038ab073.txt` · HTML SHA256 `d87b4e2c1bac37dca77b3414bedaa45c74f0695ce16df69adbc316211fa4ddd8`.

Read: [0,1746) of 1746 characters. Unread: none in cached text.

Factory is a three-pod, seven-agent declared arrangement. Role and edge intent do not establish activity or observed handoffs.

### 05. guides/growing-organically — FULL

[Source page](https://openrig.dev/guides/growing-organically) · Corpus `aae6e87066ae2df740ba0107.txt` · HTML SHA256 `7f0ffa1c2d771c96e10175e9bc3ce99d2fddc7a47f9ffda4b5389aa12cff16ea`.

Read: [0,1264) of 1264 characters. Unread: none in cached text.

Organic topology/discover draft is proposed desired state requiring inspection. Discovery is not verified identity adoption.

### 06. guides/growing-your-team — SECTION REVIEW

[Source page](https://openrig.dev/guides/growing-your-team) · Corpus `a287a70ef4f22de39e19d587.txt` · HTML SHA256 `59071f12e11c0cb8371e9361b980cd748797126834ce390289593ebc40903d34`.

Read: [0,694), [11295,14680), [17174,20887), [23878,28180) of 28180 characters. Unread: [694,11295), [14680,17174), [20887,23878).

Read introduction, Turn the request into a plan, Hand the next step to QA, When work has a specific blocker, Ask for the result, and Rough edges. The terminal demos are expressly illustrative; queue closure and reviewer findings remain distinct evidence.

### 07. guides/ha-pair — FULL

[Source page](https://openrig.dev/guides/ha-pair) · Corpus `3d60af8c769e7c250b6ee5b7.txt` · HTML SHA256 `48b7599e52505e3c2b2c8e4d642b2a6120acc0f64b0e619c1e97f85cf11e681e`.

Read: [0,1293) of 1293 characters. Unread: none in cached text.

HA pair is a coordination pattern using externalized state, expressly not automatic lossless restoration. No continuity guarantee from having two seats.

### 08. guides/model-diversity — FULL

[Source page](https://openrig.dev/guides/model-diversity) · Corpus `a88ef5728b0f50e3d8610144.txt` · HTML SHA256 `eb7f1e856cd977103fc62cd4a86b3d4dff2c36dbdfc330f8b44c7272d78926c8`.

Read: [0,1358) of 1358 characters. Unread: none in cached text.

Historical April model-diversity advice, not current producer or quantitative benchmark.

### 09. guides/multiple-machines — FULL

[Source page](https://openrig.dev/guides/multiple-machines) · Corpus `1c0c71775c4425436e7114b7.txt` · HTML SHA256 `1f5ac58f1bed10228ee461b45602ea174bd7c0e0e4dd08c547b527bde85cdffc`.

Read: [0,11952) of 11952 characters. Unread: none in cached text.

Each host has its own rigs/tasks; local host aliases are routing names. Pairing does not synchronize missions/files/context, schedule work, or establish remote pickup. Cross-host writes require reconciliation after uncertainty.

### 10. guides/pod-vs-single — FULL

[Source page](https://openrig.dev/guides/pod-vs-single) · Corpus `75ad609779ac2dc05edca81a.txt` · HTML SHA256 `7c3c0055898d2cde3f871fe429521bccf1c4dda462ec4bbb81a9a890d888bd82`.

Read: [0,1212) of 1212 characters. Unread: none in cached text.

Pod membership expresses a shared-context design choice; it does not demonstrate actual communication or message counts.

### 11. specs — FULL

[Source page](https://openrig.dev/specs) · Corpus `90ec1e14fcca8dfd9a53473e.txt` · HTML SHA256 `e854d515333ee058866d4792e8e4d5b31b442e9dc51e852c2d6d7ffa581a8e64`.

Read: [0,1577) of 1577 characters. Unread: none in cached text.

Specification index says code wins over conflicting documentation; format versions are independent.

### 12. specs/author-contracts — FULL

[Source page](https://openrig.dev/specs/author-contracts) · Corpus `49910ec5401eb83f794df0d3.txt` · HTML SHA256 `a9f70e803deb3086e5dd520b9091fa3c16fdaf4c1fbe1649adef2b5c30da25cf`.

Read: [0,9419) of 9419 characters. Unread: none in cached text.

Draft responsibilities distinguish implemented interfaces from proposed vocabulary and unqualified native behavior. Queue ownership does not prove stopped execution, resumed history or returned bytes.

### 13. specs/community-harnesses — SECTION REVIEW

[Source page](https://openrig.dev/specs/community-harnesses) · Corpus `ce4504fef3290a38631ce895.txt` · HTML SHA256 `021ee681a4bfb65d5c23b7dd1e8a1deba686c6c5a8776ef20758ecab5072d45f`.

Read: [0,5672), [8578,20766), [47364,51289) of 58155 characters. Unread: [5672,8578), [20766,47364), [51289,58155).

Read capability overview; launch-result identity, named conversation, resume, runner presets, hook-reporting, model catalog and model handoff. Preserve reported/named/observed identity and requested/passed/effective model distinctions; missing hook evidence is unknown.

### 14. specs/edge-types — FULL

[Source page](https://openrig.dev/specs/edge-types) · Corpus `2f5e5e5a3fc67bcf65fe070e.txt` · HTML SHA256 `9936782999ccbd133f88594fd080accc4957549496660f65ad5c9ac809ee9663`.

Read: [0,8648) of 8648 characters. Unread: none in cached text.

Declared edges have a real local topology producer; limited launch/escalation semantics do not imply traffic, permissions or transport. Deferred addresses are not graph nodes.

### 15. specs/harness-runner-contract — SECTION REVIEW

[Source page](https://openrig.dev/specs/harness-runner-contract) · Corpus `cd383142595917c245b8b7a1.txt` · HTML SHA256 `ddca30d6f45404f527d8ff735b37d1969473d919c0d26eee25b9e68c0c8b7c32`.

Read: [0,5640), [8340,12500), [27787,40437), [70175,77333) of 77333 characters. Unread: [5640,8340), [12500,27787), [40437,70175).

Read status and runner-type overview, identity, opening activity paragraphs, full optional native-input/wake and native-delivery sections, resume, context/model/shutdown, evidence/checklist/questions. Actual run and custody evidence exists, but program qualification and work success do not follow from it.

### 16. specs/rigbundle — SECTION REVIEW

[Source page](https://openrig.dev/specs/rigbundle) · Corpus `27fff7697dd0dcea58c7e886.txt` · HTML SHA256 `436033680538674bbc77acc8acfedde8b90e561a82d7ecf6507a806ee9c17fe2`.

Read: [0,7756), [11595,15219), [20984,24283), [36976,41135) of 43424 characters. Unread: [7756,11595), [15219,20984), [24283,36976), [41135,43424).

Read version/source intro, GitHub links, author check, archive format/layout, login-file/integrity/security/safety, inspect, install history, assembly/validation and legacy-bundle sections. Archive/package/declared identity is separate from execution; diagnostic integrity failure is not tested status.

### 17. specs/rigbundle/formats — FULL

[Source page](https://openrig.dev/specs/rigbundle/formats) · Corpus `fa00232686470cdfe8130f59.txt` · HTML SHA256 `d205289ac4c2cdca33cb8072c372530ab1a7668c9edaeae44718664eb85cdeb8`.

Read: [0,14294) of 14294 characters. Unread: none in cached text.

Full identity/format/status contract: package digest, configuration ID and execution binding differ. Typed run records and generated compatibility labels are available formats, not a generic application CI producer.

### 18. specs/runner-conformance — FULL

[Source page](https://openrig.dev/specs/runner-conformance) · Corpus `0a7417403a32b5dd09949b8b.txt` · HTML SHA256 `60308101b0975d5e4b30b3e2204300527cf37996a77429594d22f5cf1e2fd660`.

Read: [0,10072) of 10072 characters. Unread: none in cached text.

Full fake-agent conformance procedure and cases. Machine-readable runner compatibility report is a scoped producer; passing it is not real-agent/model qualification or a product build result.

### 19. specs/taxonomy — FULL

[Source page](https://openrig.dev/specs/taxonomy) · Corpus `2265b15812c68190d0fa3e6b.txt` · HTML SHA256 `05ecd2362c0bc869c042dff25a11a7ef84b1f1aa9e9cf90302a0fa765cff8359`.

Read: [0,17744) of 17744 characters. Unread: none in cached text.

Full vocabulary reference. Helpful distinctions, but escalates_to informational-today statement lags the more specific edge reference; continuity assertions must be qualified against installed code.

## Acceptance and follow-up boundaries

For the declared-relationship candidate, test a normal local edge, a deferred targetRef masquerading in targetId, an absent endpoint, rig mismatch, duplicate edge identity, source boot change, topology removal and replay. Failures remain unknown; a removed relation is not evidence a message stopped. Verify that the relationship-only commit advances its own notification revision while legacy cursors stay unchanged. No traffic counts or execution phases can be derived from this domain.

For any bundle/runner compatibility candidate, test wrong subject kind, configuration mismatch, changed package digest, record withdrawal, nonzero assistance count, unreadable status and invalid body digest. Never let a harness-check pass upgrade a team's status, and never let either upgrade mission outcome or CI build status. Public projection excludes private record content and command strings.

No generic build-verdict or both-endpoint immutable traffic correction is justified by this additional review. The newly concrete source is declared topology; the additional scoped formats are bundle and runner compatibility. The project-proof adapter in the earlier report remains the feasible mission-readiness path.

This lane changed only this report. It reused the cached corpus and targeted installed source/schema reads, without HTTP calls, downloads, runtime probes or credentials. The baseline module suite already passed 12 tests in the preceding research turn; this documentation-only follow-up did not rerun it and does not claim adapter implementation or live interoperability validation. UltraCode remains unavailable in the exposed tools; actual methods were cached text, rg and installed-package source inspection.
