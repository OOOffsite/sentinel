# OpenRig dependency, identity and remote-access analysis

Reviewed **2026-12-02**. Status: source-backed research for the shared-server pilot;
recommendations are not implemented authentication, release qualification or a
live deployment. The companion [Gate 3 DRTW comparison](DRTW-gate3-agent-auth.md)
evaluates reusable identity solutions. [Pilot acceptance](../wiki/namespace-pilot-acceptance.md)
remains the requirements record.

## Decision in brief

Keep OpenRig as the agent execution and work-coordination authority. Use its
supported metadata contracts for observation and its scoped MCP grant design as
a reference for bounded access. Sentinel must enforce its own human, producer
and observation-client permissions for every namespace.

OpenRig already implements scoped MCP credentials. Its general daemon bearer
token has a much broader trust model, however, and neither credential model
automatically grants access to a Sentinel namespace. A common identity provider
could eventually serve both applications, with separate audiences and grants.

The first shared-server candidate is **not yet directly compatible with the
pinned exporter's destination URL requirements**. It also lacks authentication,
and its source queue stream cannot establish per-project confidentiality.
Those are concrete implementation requirements before admitting LAN viewers.

## Review basis and evidence limits

| Component | Evidence inspected | Interpretation |
| --- | --- | --- |
| OpenRig installed distribution | `@openrig/cli` 0.7.21; daemon build stamp `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, clean build, timestamp `2026-11-20T19:47:25Z` | Identifies inspected package bytes; does not attest a running process. |
| Matching OpenRig source | Immutable commit [255fa708][rig-pin] | Existing local companion edits were excluded from baseline claims by reading committed source where necessary. |
| Available OpenRig release | npm `latest` returned **0.7.26** at review time | Registry availability is not an upgrade recommendation or compatibility result. |
| Indexed OpenRig documentation | Context7 requested 0.7.21 but supplied nearest 0.7.26 | Later documentation is comparative research only. |
| Exporter | [1beecce96befec880a93f60b11d83b44d7347620][exporter]; inspected module SHA-256 `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7` | Exact pinned transport and normalization assumptions. |
| Sentinel source | `993a97529a5dc5cabe293d4d5c811209912750ec`, package candidate 0.8.0a0 | Shared receiver and local MCP source; not a published remote service. |

This review inspected source and existing test definitions. It did not run
OpenRig's full test suite, probe private data, reproduce an attack, start a
daemon, install an identity provider, or attest an active fleet. Prior fixture
test results must retain their original scope. They do not establish real
exporter interoperability or authenticated multi-user isolation.

## What OpenRig actually owns

OpenRig is a TypeScript control system. The CLI, native terminal UI and MCP
adapter call a Hono HTTP daemon. The daemon owns SQLite state, runtime adapters,
tmux sessions, queue operations, resource projection and continuity. SQLite is
opened in WAL mode with foreign keys enabled. The published CLI bundles the
daemon, terminal UI and React web assets; package names are not separate running
services. The repository describes the older React web UI as maintenance-mode
and the CLI/TUI as its supported interaction surfaces.

The source layout gives Sentinel several distinct integration seams:

| OpenRig area | Responsibility | Appropriate Sentinel use |
| --- | --- | --- |
| `packages/daemon/src/routes` and `domain/finite-telemetry.ts` | Public metadata projections and bounded telemetry pages | Versioned reads through the existing exporter. |
| `domain/rigspec-instantiator.ts` | Materializes rig/pod/member declarations and launches configured runtimes | Observe verified identities; keep materialization and launch with OpenRig. |
| `domain/agent-resolver.ts` and runtime projection | Resolves AgentSpecs, validates imports and resource references, prepares startup content | Generate compatible specifications and reuse the projection system. |
| `domain/runtime-adapter.ts` | Harness projection, startup delivery, launch and readiness | Preserve each runtime's actual capability and evidence limits. |
| `domain/queue-repository.ts` | Durable owned work, transitions and handoff | Observe admitted metadata; retain native custody and closure semantics. |
| CLI `mcp-http.ts` and `mcp-server.ts` | Authenticated callers and per-tool scope enforcement | Reuse principles; keep Sentinel's permissions and resource audience separate. |
| UI/TUI | Operator interaction, including native controls | Optional reviewed companion view; a browser viewer does not inherit operator powers. |

Source: [architecture map][architecture], [database connection][db],
[runtime adapter][runtime], [agent resolver][resolver]. The architecture map
contains older source-count stamps; this report does not repeat those counts as
current measurements.

## Team classes, models and resource composition

RigSpec composes teams: pods contain members, and members select AgentSpecs,
profiles, runtime, model, effort and working directory. AgentSpec separates
reusable resources—skills, guidance, plugins, subagents and runtime fragments—from
the profiles that select them. The resolver validates resources and imports,
detects collisions/cycles and hashes the authored specification.

This already fits specialist team classes. Define reusable implementer,
reviewer, integration and evidence roles as AgentSpecs; compose actual seats in
RigSpec; keep Sentinel's project declaration as the observation/onboarding
contract. Creating a second runtime roster or scheduler in Sentinel would
duplicate OpenRig's authority and create identity drift.

The inspected built-in runtime set is `claude-code`, `codex`, `pi`, `omp`,
`terminal` and `stub`. Community runners have their own contract. `stub` is a
deterministic test harness and cannot establish behavior of a real model.
Model/effort declarations select requested launch configuration; they are not
proof of the provider account, model actually executing, billing route or
successful output.

Two particularly relevant limits are explicit in code:

- Declared pod edges in `rigspec-instantiator.ts` describe topology intent; the
  reviewed edge path does not execute routing and cannot prove message traffic.
- Roster `lead_of` is descriptive team context. `rosters.ts` explicitly says it
  confers no routing, escalation or ownership of another member's work.

Source: [RigSpec][rigspec], [AgentSpec][agentspec], [resolver][resolver],
[built-in runtimes][runtimes], [instantiator][instantiate], [rosters][rosters].

## Lifecycle, task custody and observation

The runtime contract has separate operations for listing projected resources,
projecting them, delivering startup files, launching the harness and checking
readiness. Startup actions execute after readiness in the orchestrator. Resume,
fresh launch and fork are distinct; resume and fork inputs are mutually exclusive,
and a fork must establish its new conversation identity. Readiness can report
login, trust, hook, MCP or other attention gates.

The queue records eight states: pending, in-progress, done, blocked, failed,
denied, canceled and handed-off. A handoff retains a durable link and transaction
semantics; waking a destination is a separate operation with its own result.
OpenRig separately represents retained, failed, indeterminate or confirmed wake
outcomes. A claim is not proof the entire body was read, and closure is not a
new delivery receipt or independent review acceptance.

Hosted members are another participant class. They use MCP grants and can own
queue work without owning a tmux pane. The reference explicitly distinguishes
last authenticated call, check-in, wake acceptance and claim. Sentinel should
represent them as hosted participants if a supported collector is added, rather
than inventing native node/process activity from their names or recent calls.

Source: [runtime contract][runtime], [queue implementation][queue],
[hosted members][hosted]. These are capabilities of OpenRig; the current Sentinel
exporter does not automatically carry all of them into its journal.

## The separate trust boundaries

| Boundary | What the inspected code establishes | What Sentinel must not infer |
| --- | --- | --- |
| Native harness permission policy | Per-seat execution posture, sandbox/tool choices and human prompt ownership | A user's right to read another project's telemetry. |
| Daemon bearer | A static, broadly privileged operator credential on gated routes | A named viewer role, a producer-only role or namespace authorization. |
| Browser Host/Origin guard | Rejects malformed/untrusted browser request origins and hosts | Authentication of a human or non-browser client. |
| Session/provenance headers | Attribution quality under the daemon's trust boundary | A cryptographically authenticated Sentinel account. |
| MCP caller grant | A caller bound to a seat and allowed work/resources | Sentinel read access merely because the caller can operate OpenRig. |
| Host pairing | Approved transfer of a daemon credential to a peer | Per-user federation or a narrowly scoped telemetry capability. |
| LAN/tailnet reachability | A network route to the service | Application-level authorization or verified source attribution. |

### General daemon authentication

The bearer middleware explicitly documents fully privileged token holders and
the absence of SSO/per-user routing. A null expected token permits the request.
Its bind invariant allows loopback and recognized Tailscale address ranges
without a bearer; other non-loopback binds require a configured token. Startup
can bind both loopback and a detected tailnet interface.

The global browser guard and route-specific bearer checks serve different
purposes. Mission-control reads are intentionally outside its write-token gate;
finite telemetry handlers do not add user/namespace authorization. This is a
trusted operator/network model. It cannot be reused as Sentinel's viewer access
model by placing a login page in front of the same daemon.

Sources: [bearer middleware][bearer], [daemon startup][entry],
[browser boundary][browser], [server route registration][server].

### Terminal and browser operator capabilities

The terminal WebSocket handler accepts the configured token via Authorization
or query parameter, and its input frames can send keys/text to the terminal
broker. At the inspected pin, the operator web UI's HTML path can inject the
configured terminal token into browser local storage. This is source evidence
of an operator-oriented trust model, not a claim of a reproduced exploit.

Sentinel should expose its own permitted observation projections. Viewer
sessions must not receive an OpenRig terminal/admin credential or a transparent
proxy to native terminal/file/control routes.

Sources: [terminal WebSocket][terminal], [server UI fallback][server].

### Attribution is not a reusable login credential

`X-OpenRig-Session` is explicitly documented in source as an attribution header,
not authentication. The helper distinguishes transport, claimed and relay
provenance. MCP principal attribution has additional loopback/no-forwarder
checks and an instance binding, but the principal string itself is not a secret.

Preserve these fields as source evidence. Bind a Sentinel producer to its own
verified account/grant before accepting its namespace, instance and source
claims. A matching string in a payload is insufficient.

Source: [sender identity and principal locality][identity].

## The strongest reuse seam: OpenRig's MCP grants

OpenRig's HTTP MCP service is separate from the broad daemon interface. The file
grant model stores token hashes, a seat, allowed rigs/roots and access flags.
The implementation generates 32 random bytes, stores SHA-256, compares in
constant time, supports explicit rotation/revocation and revalidates credentials
per request. Invalid or missing configured grants fail closed. Caller identity
belongs to the individual request/client rather than shared process environment.

This is a useful design reference for Sentinel's machine credentials. However:

- The file grant has no expiry field; rotation/revocation do not make it short-lived.
- A native `work` grant can mutate queues or deliver work. It is not synonymous
  with observation access. Some telemetry tools are owner-class.
- The external `openrig.grant/v1` resolver checks the configured authority per
  request, including active/instance/seat/object-action constraints and optional
  expiry. Its advertised OAuth scope is `openrig.work`.
- The protocol is OpenRig-specific. No arbitrary Sentinel namespace resource
  service was found in the reviewed implementation.
- HTTP MCP hosting uses a plain HTTP listener with TLS expected from a separate
  transport. The hosted-member guide labels Internet exposure experimental.

**Reuse recommendation:** adopt the principles of immutable request identity,
hash-only opaque credential storage, revocation, scope filtering and explicit
failure. Reuse a common IdP where appropriate, while giving Sentinel its own
audience and observation/ingestion scopes. Do not accept an OpenRig token simply
because both applications know the same seat name.

Sources: [MCP HTTP grants and external resolver][mcp-http],
[MCP tool access enforcement][mcp-server], [hosted-member contract][hosted].

## What the telemetry path can actually tell Sentinel

The finite telemetry reader bounds each read to 128 rows, 128 KiB response,
4 KiB record and 2 KiB cursor. Its SQL excludes event payloads, queue bodies,
notes and current-owner joins. Reads run in one transaction and do not add a
subscription or catch-up loop. Cursors bind stream, filter and boot; restart or
watermark regression produces discontinuity. History completeness remains
unknown, and the source reports no stable global sequence space.

| Native source | Current export/retention result | Product consequence |
| --- | --- | --- |
| Rig/node inventory | Bounded sampled presence, activity, needs-input and observed tenure changes | Freshness-aware seat status; no proof of task acceptance. |
| Queue transitions | Daemon-wide transitions and derived metrics; rig/node filters rejected | Per-project attribution is not established. |
| Finite event history | Native wrapper reads an envelope to check source boot; event rows are not projected | No full OpenRig event timeline in Sentinel. |
| Node tenure history | Source endpoint exists; current exporter does not collect it | Observed swap changes cannot reconstruct every past occupant. |
| Queue duration histogram | Sentinel retains count, discarding sum/buckets/bounds | No reliable mean, duration percentile or histogram can be derived. |
| Queue item identity | Optional exported qitem IDs are discarded by normalizer; actor/closure target not exported | Retained logs cannot reconstruct a complete custody or messaging graph. |
| Native outbox/health | Separate bounded, pseudonymized, explicitly partial evidence | Addresses are not verified native-node communication edges. |
| Native mission acceptance | No mission endpoint called | Mission scope/acceptance stays unsupported. |
| Hook and independent sources | Separate source configuration/contracts in legacy mode | They do not become native rig nodes or authenticate producer identities. |

The fuller field-by-field inventory is [source coverage](../reference/source-coverage.md).
Sources: [finite reader][finite], [exporter][exporter],
[Sentinel normalizer][sentinel-code], [native wrapper][native-wrapper].

## Concrete gaps before the LAN pilot

| Gap | Evidence and required response | Classification |
| --- | --- | --- |
| Exporter destination shape | `deriveSignalEndpoints` requires a suffix `/v1/logs`; shared receiver accepts `/v1/namespaces/ID/logs`. Add a reviewed compatible route prefix/alias or transport adapter and exercise the exact exporter. | Logic and documentation |
| Exporter credentials | Source/destination fetches do not expose Authorization-header configuration. Do not assume standard OTLP environment variables work. Qualify a supported adapter or exporter change. | Logic and deployment |
| Checkpoint migration | Destination, source, namespace, rig/filter/signal choices participate in exporter config identity. Changing the endpoint can reject an existing checkpoint. Preserve instance/salt/pending data through an explicit migration. | Logic and operations |
| Global queue data | `--rig` scopes seat sampling, not queue transitions or queue-derived metrics. Withhold unbound queue data from restricted namespaces, retain it in an explicitly owner-only source scope, or qualify trustworthy attribution. | Logic and privacy model |
| Registry enumeration | Shared registry returns all namespaces; no authenticated principal exists. Filter enumeration and every projection by effective grants. | Logic |
| LAN transport | Current server binds loopback and accepts only local Host/Origin values; no TLS/session middleware exists. LAN credentials require protected transport in the pilot, not only in a future Internet release. | Logic and deployment |
| Source parity | Shared mode has v1 reads plus v2 snapshot/v3 coverage, but no shared independent-source configuration, hook reads or intake diagnostics. Add only the required capabilities with explicit limits. | Logic and documentation |
| Live dashboard | Shared UI currently reads registry/status on selection; shared SSE returns one bounded event. This is not a complete sustained live namespace dashboard. | Logic and UX |
| Remote MCP | Sentinel adapter is stdio with exact loopback URL, response identity checks and no auth header. Remote HTTP MCP requires a distinct standards-compliant access boundary. | Logic and deployment |
| Doctor target mismatch | Installed `doctor` resolves host/port from configuration, while `status` honors `OPENRIG_URL`. `healthy` accepts WARN/SKIP when no check fails. Inspect exact target/results; do not interpret it as full live conformance. | Upstream logic and documentation |

Shared receiver source at the reviewed Sentinel commit: `tools/namespaces.py`;
MCP: `tools/mcp_adapter.py`. See the published-source
[namespace design](../design/namespace-vertical-slice.md) for their contract.
The doctor discrepancy is confirmed in inspected
source, not freshly reproduced against an active daemon: [doctor][doctor] and
[daemon URL resolution][daemon-client].

## Gate decisions and recommended access model

The selected deployment direction is authenticated LAN access, with optional
direct Tailscale connectivity and **no Tailscale Serve**. Broader Internet/hosted
operation is staged separately. Initial users are the owner across devices and
named collaborators; invitations require a separate explicit operator decision.
Personal contact details do not belong in public documentation.

Setup must support both direct per-user namespace grants and team-based namespace
grants, adjustable through an administration surface. A compact implementation
can use one permission evaluation model with direct and team-derived grants,
rather than separate authorization engines. Whether both modes combine, and how
conversion affects existing access, must be explicit in the setup/admin design.

Recommended design rules for that surface:

- Deny access unless an applicable grant exists; namespace discovery is filtered too.
- Bind external users by verified issuer and subject; email is onboarding context,
  not the sole durable key or an automatic domain-wide access rule.
- Show effective permissions and their source before an admin applies a change.
- Preserve access during mode migration unless a reviewed diff changes it; no
  implicit broadening on a switch from individual to team mode.
- Keep at least one recoverable owner, with auditable membership/grant changes
  and defined session/token revocation behavior.
- Use separate identities and operations for ingestion and observation; a
  telemetry producer needs no human viewing or OpenRig control credential.

The DRTW report evaluates human OIDC login with a server session, scoped machine
credentials, remote MCP OAuth and the appropriate off-the-shelf components.
The earlier viewer/operator/admin bearer-token menu was too coarse for these
different principals and the newly selected administration requirements.

## Concurrent implementation plan after the identity decision

| Independent track | Concrete deliverable | Join condition |
| --- | --- | --- |
| Identity and grants | Principal/namespace permission model, OIDC/session integration, direct/team admin changes, revocation and audit | Every read/list/stream/archive path uses the same grants. |
| Exporter compatibility | Endpoint adapter, credential transport, queue-attribution policy and checkpoint migration | Exact pinned-exporter-to-shared-receiver evidence. |
| Namespace UI | Real dashboard projections, grant-filtered selector, login/logout/denial UX and late-response isolation | No stale data after namespace/user changes. |
| Operations and verification | LAN TLS/bind declaration, independent adversarial fixtures, resource budgets, rollback and documentation | Real project registration and remote-device verification only after the joined candidate passes. |

Stage 3 adds hosted deployment, federation/remote-client qualification, remote
MCP when needed, certificate/key rotation, failure recovery and Internet-facing
operational controls. TLS and correct authorization are already required for
the authenticated LAN pilot. A physical LAN does not protect bearer credentials
from other hosts by itself.

## Verification that would close the gaps

Use OpenRig's existing MCP tests as regression references for concurrent callers,
hash-only credential storage, revoke/rotate, missing/malformed grants, external
resolver failures and principal locality. Reuse its browser-boundary HTTP/WS
fixtures for hostile origins and forwarding behavior. Test definitions inspected
here were not rerun, and copying their shape is not proof of Sentinel security.

For Sentinel, independently test unauthorized registry/history/coverage/stream
reads, producer namespace substitution, direct/team grant conversion, revocation
of existing sessions, issuer/subject mismatch, safe unknown-data behavior,
global queue signal suppression, TLS failure, and exporter checkpoint continuity.
The proof must include the actual pinned exporter, not solely hand-authored HTTP
payloads. Resource targets and deployment readiness remain the pilot's existing
acceptance criteria.

This research introduces no control methods, invitations, real accounts,
credentials, listener changes or upstream patches. PM issue/PR and release
evidence for the proposed fixes remain pending. Publication of the research is
separate from implementation and pilot acceptance.

[rig-pin]: https://github.com/mvschwarz/openrig/tree/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc
[architecture]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/ARCHITECTURE.md
[db]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/db/connection.ts
[runtime]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/runtime-adapter.ts
[resolver]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/agent-resolver.ts
[rigspec]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/docs/reference/rig-spec.md
[agentspec]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/docs/reference/agent-spec.md
[runtimes]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/built-in-runtimes.ts
[instantiate]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/rigspec-instantiator.ts
[rosters]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/rosters.ts
[queue]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/queue-repository.ts
[hosted]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/docs/reference/hosted-members.md
[bearer]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/middleware/auth-bearer-token.ts
[entry]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/index.ts
[browser]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/middleware/browser-boundary.ts
[server]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/server.ts
[terminal]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/terminal-ws.ts
[identity]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/routes/require-sender-identity.ts
[mcp-http]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/cli/src/mcp-http.ts
[mcp-server]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/cli/src/mcp-server.ts
[finite]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/daemon/src/domain/finite-telemetry.ts
[exporter]: https://github.com/smota/openrig-telemetry/blob/1beecce96befec880a93f60b11d83b44d7347620/telemetry-otlp.mjs
[sentinel-code]: https://github.com/OOOffsite/sentinel/blob/main/tools/sentinel.py
[native-wrapper]: https://github.com/OOOffsite/sentinel/blob/main/exporter/native-evidence.mjs
[doctor]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/cli/src/commands/doctor.ts
[daemon-client]: https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/cli/src/daemon-lifecycle.ts
