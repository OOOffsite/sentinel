# OpenRig analysis: gap-to-delivery ledger

Reviewed **2026-12-05** against the integration branch
`codex/complete-openrig-gaps`, integrated in commit `77ba401` and [PR #6](https://github.com/OOOffsite/sentinel/pull/6). This is a delivery
snapshot, not a declaration that every pilot gate is complete. The latest
verified published package remains **0.8.0a0**. Additional implementation is
integrated in the **0.8.1a0** candidate; final package and hosted checks are recorded in its [release guide](../guides/release-0.8.1a0.md). It has not yet been published as that version.

The ledger answers two different questions: which source change addresses each
finding, and which release or qualification checkpoint carries its remaining
work. Code can arrive before its original planned checkpoint. That does not
move live-provider, consumer-adoption or full-workload acceptance into an earlier
release without its own evidence.

## Evidence and status conventions

| State | Meaning in this ledger |
| --- | --- |
| Published | The named release has distribution and artifact readback evidence. |
| Committed candidate | The implementation exists in the named Git commit. Publication, installation and live adoption are separate. |
| Integrated candidate | Receiver/exporter/UI/CLI wiring is committed; final artifact and hosted qualification are recorded separately. No release claim follows. |
| Prepared | A design, configuration template or operator procedure exists; its deployment has not been established. |
| Open source or acceptance gate | The required authority, supported source contract or live qualification evidence is absent. A nearby implementation does not close it. |

The underlying requirements are the [Gate 3 source analysis](../research/openrig-gate3-analysis.md),
[integration upgrade plan](../design/integration-upgrade-plan.md),
[OpenRig UI incorporation plan](../wiki/openrig-ui-integration.md) and
[shared-server pilot acceptance matrix](../wiki/namespace-pilot-acceptance.md).
`G3-*` labels below identify this ledger's ten original findings. `SU-*`, `OI-*`
and `SA-*` are existing local planning/acceptance keys, **not external PM issue
IDs**. The implementation is [PR #6](https://github.com/OOOffsite/sentinel/pull/6); no external issue identifiers are invented.

The exact compatibility basis is:

- OpenRig **0.7.21**, source commit
  `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`.
- `openrig-telemetry` commit
  `1beecce96befec880a93f60b11d83b44d7347620`, module SHA-256
  `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
- Published Sentinel **0.8.0a0**, source
  `ec4994b57e029694dcae4b89d01e0ba115764332`.
- This integration branch's base is
  `3c919c84cbe577af624d41c942ec97bafbe877f7`, the UI incorporation planning
  change in [PR #5](https://github.com/OOOffsite/sentinel/pull/5).
  That base is not a claim about the current tip of `main`.

The published package's receipts are in [status](../STATUS.md) and the
[0.8.0a0 release guide](../guides/release-0.8.0a0.md). Reading source, passing a
fixture, publishing a wheel, receiving an upgrade notice and observing a live
consumer are independent evidence steps.

## The ten original Gate 3 findings

| Finding | Implemented response and source commit | Delivery state and version target | Remaining qualification or limit |
| --- | --- | --- | --- |
| **G3-01 Exporter destination suffix** — shared ingest paths did not end in `/v1/logs` as the pinned exporter requires | `6455f29` added exporter-compatible namespace ingest aliases, preserving the existing receiver routes. | **Published in 0.8.0a0.** SU-02; bounded evidence toward SA-01/03/08. | Exact pinned sender tests used isolated journals. Existing producers still need the explicit checkpoint transition when their endpoint changes. |
| **G3-02 Exporter credentials** — source/destination calls had no configurable authorization headers | `c5ea446` adds a process-local credential transport adapter around the byte-pinned exporter; `8885103` hardens private-file/custody checks. Separate source and destination credentials are bound to exact permitted origins, methods and paths. [Transition guide](../guides/exporter-transitions.md). | **Committed candidate**, proposed 0.8.1a0 source delivery; remote deployment acceptance remains the **0.8.3a0** gate. SU-07/13. | Combined security review fixes and package qualification must be recorded before publication. The adapter does not create credentials, configure a real provider or authorize arbitrary upstream routes. |
| **G3-03 Checkpoint identity transition** — a changed endpoint or filter can invalidate an existing exporter checkpoint | `c5ea446` adds explicit offline prepare/commit to a new checkpoint; `8885103` adds stronger custody and epoch-reset validation. Endpoint-only transitions retain identity/salt/cursors; changed scope requires a new epoch. Original files remain recoverable. | **Committed candidate**, proposed 0.8.1a0. SU-03; SA-13. | Pending batches are refused. This is separate from released binding-only journal migration, and it does not authorize changes to a live writer. Each real transition needs exact source/destination configuration and owner custody. |
| **G3-04 Daemon-wide queue exposure** — `--rig` does not establish project-confidential queue data | `44e0c73` withholds raw queue/native/history projections from project-only access; `154330b` rechecks grants around asynchronous reads. `c39238a` and `b5ed793` add explicit admitted task roots and handoff-successor scope; `eb079db` supplies restricted remote task projections. | **Committed candidate**, proposed 0.8.1a0 source delivery; scoped-work acceptance **0.8.2a0**, remote isolation **0.8.3a0**. SU-05/07; OI-02. | Raw aggregates and rig-scoped finite events/tenures remain source-global or rig-scoped and require the separate daemon-wide grant remotely. A namespace name or rig ID is not proof of project exclusivity. |
| **G3-05 Registry enumeration and principal grants** — every client could enumerate all registered namespaces | `44e0c73` adds an explicit access policy, admitted provider/subject identities, direct and team grants, filtered namespace enumeration, hashed producer tokens, revocation and a policy administration surface. `154330b` adds post-await revalidation. | **Committed candidate**, proposed 0.8.1a0 source delivery; multi-user qualification **0.8.3a0**. SU-07; SA-07. | Policy changes, invitation/admission and provider account ownership remain explicit operations. No collaborator account or actual access grant is created by publishing this package. |
| **G3-06 Protected LAN transport and browser sessions** — the released server had only local account/Host/Origin trust | `44e0c73` adds a distinct HTTPS gateway with Authlib OIDC, PKCE/state/nonce/issuer/audience checks, opaque server sessions, CSRF protection, exact loopback backend and bounded requests/streams. `154330b` qualifies combined optional dependencies. [Gateway guide](../guides/authenticated-gateway.md). | **Committed candidate**, proposed 0.8.1a0 source delivery; authenticated LAN/live-provider qualification **0.8.3a0**. SU-07/13. | Actual DNS/TLS, organization realm, clients, Google sign-in/recovery and cross-device sessions have not been established by these fixtures. Prepared Keycloak artifacts are not a running identity service. |
| **G3-07 Shared source parity** — shared mode omitted independent-source collection, hooks and intake detail | `26623e8` adds registry 1.1 source/hook configuration, per-namespace coordinators, v2 intake and v3 evidence/hooks reads, sustained source-aware notifications and corresponding local MCP/UI behavior. Registry 1.0 remains preserved. | **Committed candidate**, proposed 0.8.1a0; full selected-integration journeys **0.8.2a0**. SU-06/08; OI-05; SA-05/06. | Optional sources stay explicitly configured. Real source-to-screen paths for all selected integrations and consumer adoption still require their own receipts. |
| **G3-08 Sustained shared dashboard updates** — the earlier shared SSE endpoint sent a single event | The rich shared shell already shipped in **0.8.0a0**. `26623e8` adds bounded sustained v2/v3 invalidation streams, refresh/reconciliation, scoped readers and disposal; legacy one-shot behavior is preserved. `b5ed793` adds independent task revisions and work views. | **0.8.0a0 published shell; committed candidate sustained/source parity**, proposed 0.8.1a0. Cohesive full UI acceptance **0.8.2a0**. SU-04/06; OI-04. | Notifications are invalidations, not durable event delivery. Final combined browser, keyboard and narrow-screen verification must cover every newly mounted domain. |
| **G3-09 Remote MCP** — the released adapter was a loopback stdio reader | `eb079db` adds a distinct standards-based HTTP MCP resource server using the official MCP SDK, protected-resource metadata/challenges and externally issued OAuth token introspection. Every read checks exact issuer/audience/scope, expiry, admitted identity and current namespace grants. [Remote MCP guide](../guides/remote-mcp.md). | **Committed candidate**, proposed 0.8.1a0 source delivery; real provider/client and remote-mode qualification **0.8.3a0**. SU-07/13. | It does not issue tokens, register accounts or expose OpenRig control. Its tools use restricted project projections; SDK request/deadline and revocation regression checks must remain in combined release qualification. |
| **G3-10 Doctor target mismatch** — the inspected native `doctor` and `status` could choose different source targets | `c5ea446` adds Sentinel's read-only explicit-target diagnostics in `tools/openrig_diagnostics.py`; `--source` or `OPENRIG_URL` selects the source and version/health/finite-queue checks report their own outcomes. | **Committed candidate**, proposed 0.8.1a0. SU-01; OI-07. | This avoids relying on ambiguous aggregate native `healthy` output. It does **not** patch upstream OpenRig or make WARN/SKIP mean live conformance. |

## Broader gaps revealed by the source and UI review

These rows prevent the ten transport/access fixes from being mistaken for the
entire OpenRig incorporation plan.

| Domain and planning keys | Concrete source delivery | Status, version gate and unfinished portion |
| --- | --- | --- |
| **Binding identity and native owner lineage** — SU-01/03, OI-01 | `64d1d61` adds an atomic current receiver binding read with per-field provenance. `b5f7ccc` proposes an owner-acquisition witness; `086d4ad` validates witness content and bounded single-use comparison contexts. [Binding](../design/receiver-binding-state.md), [proposal](../design/owner-witness-proposal.md), [validation](../design/owner-witness-validation.md). | **Committed candidate** foundations for proposed 0.8.1a0. The native owner protocol remains unaccepted and no qualified acquisition witness is available. Validation deliberately does not promote imported candidates into native ownership. OI-01/SA-14 stay open. |
| **Task identity, custody and finite source history** — SU-05, OI-02/05 | `c39238a` adds separate task/finite-history contracts, explicit root membership and authoritative `handedOffFrom` successor traversal. `b5ed793` integrates atomic ingestion, private cursor state, v4 reads, local MCP and a scoped work UI. [Task design](../design/task-evidence.md). | **Committed candidate**, proposed 0.8.1a0; full work-domain acceptance **0.8.2a0**. This is handoff succession, not arbitrary subtask ancestry. Bounded newest-source windows may omit roots; missing/partial/stale/boot changes remain visible. |
| **Histogram and failure dimensions** — OI-05, SA-09/10 | `b5ed793` integrates explicit metric-detail retention for counts, sums, bucket counts/bounds, units, intervals and failure categories without changing legacy normalized rows. | **Committed candidate**, proposed 0.8.1a0. Optional details remain `source_global`; no project-only percentile or queue ownership claim follows. Full workload/storage qualification remains **0.8.4a0**. |
| **Mission/slice hierarchy, artifacts, proof and acceptance** — OI-02 | Task views preserve queue state and custody separately from proof. Compact queue evidence reports `unsupported_by_compact_source`; no acceptance is fabricated. | **Open source/authority gate**, no completed release assigned. The pinned compact source omits proof references; full queue bodies are private. Mission reads lack a proved project binding, and the inspected proof GET has a preparation side effect. A passive, project-bound metadata/proof contract and independent acceptance are prerequisites for the planned **0.8.2a0 / 0.8.5a0** exits. |
| **Fleet hierarchy, runtime/context and declared topology** — OI-03 | `d23d6e1` adds the passive graph collector, strict fleet contracts, independent journal/replay and safe-text graph/table data. Source and boot/rig/checkpoint identity are bracketed; private bindings, resume tokens, body excerpts and paths are excluded. [Fleet design](../design/fleet-evidence.md). | **Committed component; integration underway**, proposed 0.8.1a0 source delivery and **0.8.2a0** end-to-end gate. Edges mean declared topology, not observed traffic. Context has no source timestamp at this pin, so its age stays unknown. Raw rig evidence is daemon-wide remotely. |
| **Resources and effective configuration** — OI-03 | `d23d6e1` collects only explicitly admitted skill/plugin catalog IDs and safe metadata. | **Committed component; integration underway.** Catalog presence, version and manifest mtime do not prove seat installation, effective configuration or use. Workflow/spec-library GET is not passive at this pin; the full specification/import/service-dependency browser remains outside the completed component. **0.8.2a0** remains the qualification target. |
| **Native action paths** — OI-06 | `d23d6e1` constructs fixed rig/pod/seat/specs routes only from the configured origin and current qualified graph identity; replay, expiry, missing or ambiguous targets disable links. | **Committed navigation component; integration underway.** A native link is a handoff, not command execution or readback of a completed action. A command adapter needs its own authorization/result contract; no source change here claims such control or a release date. |
| **Attention, audit and unified navigation** — OI-04/05 | Existing needs-input/native incident evidence plus the new task/fleet components provide bounded data. Shared source revisions and scoped readers are integrated in `26623e8` and `b5ed793`. | **Partial**, with further UI qualification planned for **0.8.2a0**. The complete typed obligation inbox, independent acceptance, native action audit/search and every mission/resource detail journey are not equivalent to these components. Unknown source values and disabled/empty/partial/unavailable states must remain distinct. |
| **Recovery continuity** — SU-08, OI-05 | Released 0.8.0a0 has a one-shot inspector. `8a205dc` adds a persistent recovery journal, independent history, original-receipt freshness, boot/manager/sequence/rotation guards and bounded jobs in the existing coordinator. [Recovery retention](../design/recovery-retention.md). | **Committed store/coordinator component; receiver/UI integration underway**, proposed 0.8.1a0. Recovery receipt observation does not establish process liveness, advancing telemetry or authorization to restart a service. Actual UNH source-contract and consumer ownership verification remain open. |
| **Seven-day hot data and queryable cold archive** — SU-10, OI-05, SA-16 | `0b9a049` adds optional DuckDB/Parquet archive objects, hashes/manifests, verified parity before hot eviction, durable dedupe identities, bounded cold reconstruction and offline migration to a new directory. [Archive guide](../guides/tiered-archive.md). | **Committed engine; CLI/receiver integration and review fixes underway**, proposed 0.8.1a0 source delivery. Raw ordinary observations move tiers; optional evidence domains and configuration anchors remain hot. No automatic cold deletion. Full retention/failure/capacity acceptance stays **0.8.4a0**. The bounded local engine is not a qualified shared PostgreSQL/cache deployment or proof of a seven-day production-scale workload. |
| **Capacity, backpressure and resource limits** — SU-11, OI-07, SA-09 | `8885103` adds an isolated repeatable capacity qualifier; `26623e8` adds bounded request/stream admission and slow-client limits; `b5ed793` updates the shared workload. | **Committed fixture**, with final measurements pending the integrated candidate. A short synthetic run is not the complete 8-project/256-declared/64-active/8-viewer sustained pilot. Record duration, payload mix, loss/dedupe, latency, CPU/RSS and storage together before **0.8.4a0** acceptance. |
| **Real integrations, consumer adoption and release parity** — SU-08/09/12, OI-07/08, SA-04/05/11/12/13/15 | Released setup, resources-only projection, hook installation/removal, identity receipts and bindings-only epochs provide foundations. This branch assembles the missing source/access domains and this ledger. | **Partial; full pilot open.** Two owner-approved real projects, all four selected integration journeys, exact deployed source/config/process receipts, installed artifacts, supported Python matrix, public wiki parity and actual release readback remain the **0.8.5a0** exit. Publication never implies adoption. |

## Version checkpoints and dependencies

The [existing version plan](../wiki/namespace-pilot-acceptance.md#proposed-version-checkpoints)
remains a sequence of acceptance gates, not an automatic release calendar.
Independent source, security, storage and UI work has proceeded concurrently.

| Version | What is established or intended | What must not be inferred |
| --- | --- | --- |
| **0.8.0a0** | Published local namespace/setup/MCP/identity/binding checkpoint; compatible exporter routes and shared shell have release evidence. | Authenticated remote deployment, new task/fleet/archive domains and full pilot completion are not in this release. |
| **0.8.1a0 — proposed next candidate** | Intended delivery vehicle for the validated source slice on `codex/complete-openrig-gaps`, including applicable new foundations once integrated. The original onboarding qualification gate remains. | This ledger does not assert a version bump, reviewed tag, artifact build, publication or all later gates passed. |
| **0.8.2a0 — planned qualification** | Selected real integrations, scoped work/fleet/resources and cohesive accessible evidence UI. | Passive catalog or queue fixtures alone do not satisfy proof, effective resource use or complete operator journeys. |
| **0.8.3a0 — planned qualification** | Authenticated LAN/remote transport, real provider/client behavior, TLS, reconnection, revocation and bounded resource isolation. | Prepared identity configuration and mocked OIDC/introspection tests are not live identity/TLS qualification. |
| **0.8.4a0 — planned qualification** | Retention/archive recovery/parity and the measured workload/resource envelope. | The local archive implementation and a short metric-only benchmark do not establish production capacity. |
| **0.8.5a0 — planned complete pilot** | Two reviewed adoptions, all required source-to-screen paths, accepted artifacts/compatibility and documentation/publication evidence. | No missing native authority or unsupported source signal can be filled by inference to meet the version number. |

## Commit and worktree custody

Checkout names below identify the actual Git worktrees without publishing
workstation paths. The canonical library checkout remains `sentinel-openrig`;
the integration and specialist worktrees are derived locations. Local commits
are named as source evidence; a Git hash alone is not proof that a remote branch
or release contains it.

| Checkout | Branch | Relevant source custody |
| --- | --- | --- |
| `sentinel-complete-openrig-gaps` | `codex/complete-openrig-gaps` | Integration owner; imports the component commits below. This ledger is based through `d23d6e1`. |
| `sentinel-gap-security` | `codex/gap-security` | Gateway/OAuth MCP and fleet component development. Fleet source `c0824af` is imported as `d23d6e1`. |
| `sentinel-gap-source-parity` | `codex/gap-source-parity` | Shared source parity `2ac34a9` → integration `26623e8`; archive `cf85488` → `0b9a049`. |
| `sentinel-gap-task-evidence` | `codex/gap-task-evidence` | Task domain `75f505e` → `c39238a`; recovery `8b27c2e` → `8a205dc`. |
| `sentinel-openrig-remote-ready-stage` | `codex/sentinel-gate3-research` | Original analysis `6ba7410` → integration `a2816c0`; identity deployment and Google/recovery preparation are carried into the integration ancestry. |
| `sentinel-identity-receipt` | `codex/owner-witness-semantics` | Witness proposal `92d0b9b` → `b5f7ccc`; validation `822a177` → `086d4ad`. No native owner acceptance is implied. |

The principal integration hashes are exact and immutable:

| Short ID | Full commit | Delivery content |
| --- | --- | --- |
| `6455f29` | `6455f29f82eb3bc7004c19c91e2a30867ac042e9` | Released exporter-compatible namespace routes |
| `64d1d61` | `64d1d61dfad9f120294f98a142448dc91dcbe85c` | Atomic receiver binding projection |
| `b5f7ccc` | `b5f7ccce5b8fe05613d70d7edf0a15fefcb737ad` | Proposed owner witness |
| `086d4ad` | `086d4ad3eeadcb513b93bb859a8281626c8097a3` | Witness validation |
| `a2816c0` | `a2816c025acfd796796824b2fdea38f5c6d62f1c` | Gate 3 analysis |
| `7599897` | `7599897c0c8fdcb47d1c8b89d1580c8cf5db7a3c` | Reusable self-hosted identity preparation |
| `d54768f` | `d54768f10b24c3b4d08facb9fb57964a063391bf` | Separate organization realms |
| `3a2b753` | `3a2b753ccc52515d8f8fa6810f5a08b89d6ce2fa` | Google sign-in/local recovery preparation |
| `c5ea446` | `c5ea44675919557abdca1f4bc612fa9c06544644` | Exporter credentials, checkpoint transition and diagnostics |
| `44e0c73` | `44e0c734a57b5bd667c225af65b9e6852d677665` | Scoped authenticated gateway |
| `8885103` | `88851038841433614a5405665e27d661324ecdd1` | Transition custody and capacity fixture |
| `26623e8` | `26623e854cf8b04214653277e2088e2434f6a412` | Shared source/stream parity |
| `154330b` | `154330b24e078bccbfe6b62e99b7092029e63d3c` | Async authorization and dependency checks |
| `c39238a` | `c39238ad827985780032175874bab5e993f5e656` | Task and finite-history domain |
| `b5ed793` | `b5ed793d6c268e1a52ff18bdace52367f479fc9d` | Task/metric details, receiver/API/MCP/UI integration |
| `8a205dc` | `8a205dc6dff50fc5ee027d390c8470560ad8a2c6` | Persistent recovery/coordinator foundation |
| `eb079db` | `eb079db8bae0189e34ece4e0f31e84208907b9ff` | Remote OAuth MCP and restricted task projections |
| `0b9a049` | `0b9a0492ea2432f4604d26efb4ac589759c8fd67` | Verified local archive engine |
| `d23d6e1` | `d23d6e1ade2d3a5997b01950eb468ae302c519d4` | Passive fleet/resources/native navigation component |

## Verification references and next receipt

The source contains focused regression suites for each new boundary:

| Boundary | Test/source evidence to retain in release qualification |
| --- | --- |
| Credentials, checkpoint and target selection | `tests/test_credential_transport.mjs`, `tests/test_checkpoint_migration.mjs`, `tests/test_openrig_diagnostics.py` |
| Principal/session/OAuth isolation | `tests/test_remote_gateway.py`, `tests/test_remote_mcp.py`; review logout/expiry races, request cancellation, grant revocation and exact routing |
| Shared namespace source lifecycle | `tests/test_namespace_sources.py`, namespace MCP/browser suites; bounded slow clients, canceled readers and late-response isolation |
| Task/finite data and atomicity | `tests/test_task_evidence.py`, `tests/test_task_exporter.mjs`, `tests/test_task_integration.py`, `tests/test_task_view.mjs` |
| Fleet projection and navigation | `tests/test_fleet_evidence.py`, `tests/test_fleet_exporter.mjs`, `tests/test_fleet_view.mjs`; exact pinned exporter bytes and unchanged checkpoint |
| Recovery continuity | `tests/test_recovery_store.py`, `tests/test_recovery_evidence.py`; receipt aging and retired/rotated identity cannot revive old success |
| Archive durability and bounded reads | `tests/test_tiered_archive.py`; verified object/catalog before eviction, crash/retry with intervening ingestion, no-overwrite publication and bounded query failure |
| Package and capacity | `tests/test_module.py`, installed-wheel/source parity checks, supported Python matrix and `tools/qualify_capacity.py` with the final workload/configuration |

These references identify the checks; their presence is not a statement that
the final combined candidate has passed all of them. Before changing this
ledger to **published**, add the final integration commit, review/PR, exact tag,
installed-artifact verification, GitHub/PyPI asset readback and wiki deployment
receipt. Consumer application, any required migration and actual observation
must then be recorded independently by the owning project.


## Integration receipt: 0.8.1a0 candidate

`77ba4011406c7f938f9ab2f85f03a4c7252548a3` connects recovery/fleet/archive
configuration, atomic intake, v4 reads, local/remote MCP boundaries and the
dashboard, and contains the reviewed session/deadline/credential/archive fixes.
`cb14079` adds the explicit offline archive CLI; `4657345` and `b877883`
exercise combined ingestion, legacy compatibility, migration custody and replay.
[PR #6](https://github.com/OOOffsite/sentinel/pull/6) carries final qualification
fixes and package/publication receipts. All ten findings have a concrete source
response; the first shipped in0.8.0a0 and the remaining scoped implementations
are integrated for0.8.1a0. Real provider/consumer/mission-owner and larger storage
acceptance retain the separately named0.8.2–0.8.5 gates.

The local canonical `main` also contains an independent topology-preview track
(`1d7b9a9`, `5672b0a`, `ba5b0c8`) beyond published remote `main` at the time of
this review. Those source changes are not silently included in this package
release. Their owner and checkout remain intact; they have their own delivery
and live-input verification responsibility.
