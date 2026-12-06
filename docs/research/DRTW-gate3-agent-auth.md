# DRTW: Gate 3 — identity and authorization for the shared Sentinel service

Reviewed **2026-12-02**. Status: **identity direction selected; implementation pending**.
Source baseline: Sentinel `993a97529a5dc5cabe293d4d5c811209912750ec`, candidate
`0.8.0a0`. This report does not establish an installation, remote deployment,
security certification, live identity integration, or release.

Decision update: the selected direction is a reusable self-hosted IdP, with
Google available as an optional upstream identity provider and no new paid cloud
resources needed at this stage. The [follow-on comparison](DRTW-self-hosted-identity.md)
recommends Keycloak. See the [deployment design](../design/identity-service.md)
for preparation, organization isolation and redundancy boundaries. The ranking
below records the original broader comparison; its existing-IdP assumption does
not override this selected hosting direction.

Consumer: Sentinel shared-server architecture. Question: which existing identity
mechanisms should protect browser users, telemetry producers, and agent clients
on a LAN, with a later remote deployment? Tailscale Serve is excluded. Direct
tailnet connectivity remains an optional network path, not application identity.

The accepted pilot audience is the owner across multiple devices plus two named
collaborators. Setup must offer both direct per-user namespace grants and team
grants, and the administrative UI must support later changes. Personal names and
addresses are intentionally excluded from this public research document.

## Recommendation

**Adapt established OIDC/OAuth components and keep Sentinel's namespace policy
small and explicit.** Prefer an already operated identity provider, an Authlib
OIDC client for browser sign-in, server-side browser sessions, and separate
namespace-scoped producer credentials. Keep the existing stdio MCP adapter for
local clients; add standards-based HTTP MCP authorization only when remote MCP
is actually required.

This revises the earlier suggestion to use one family of `viewer`, `operator`
and `admin` bearer tokens as the entire pilot's login system. A machine bearer
credential can be appropriate, but it is a poor default browser experience and
does not supply user lifecycle, MFA, or a reliable distinction between an agent
and the person it represents. No Sentinel role should silently grant OpenRig
execution or permission-prompt authority.

The recommendation assumes an OIDC provider can be reused. If there is none,
choose a supported self-hosted or managed provider. Individually issued opaque
credentials with session exchange can also identify multiple collaborators, but
Sentinel would then own account enrollment, recovery and credential lifecycle.
A single shared owner credential would not satisfy that requirement. These are
deployment tradeoffs, not reasons to implement a new OAuth authorization server.

## Six-layer discovery

| Layer | Evidence reviewed | Reuse outcome |
| --- | --- | --- |
| 1 — project dependencies and source | `pyproject.toml` has no core dependencies; extras pin `mcp==2.3.0`, JSON Schema, and Textual. `tools/namespaces.py` uses `ThreadingHTTPServer`; `tools/mcp_server.py` uses the official SDK over stdio. | Preserve schemas, journals, projections, and official SDK. There is no installed project OIDC/session layer to extend. |
| 2 — platform/stdlib | Python supplies TLS, secure randomness, constant-time comparison and hashing. Its HTTP server documentation explicitly limits its production suitability. | Reuse primitives, but do not treat wrapping the existing listener in TLS as a complete remote service. Qualify a maintained HTTP/session integration for the optional service mode. |
| 3 — skills and existing patterns | Existing Sentinel MCP/transport research and local auth-related skill inventory. The older AgentLock material describes tool execution approval, a different responsibility from browser login. | Reuse existing observation semantics and permissions boundaries; do not import another project's approval system or user-scope configuration. |
| 4 — community registries and maintained implementations | PyPI Authlib metadata; release/repository metadata for OAuth2 Proxy, Keycloak, authentik and SPIRE; official FastMCP documentation. | Mature implementations exist. No new credential protocol or general agent identity framework is needed. |
| 5 — standards | OIDC, OAuth security BCP, resource indicators, token exchange, mTLS, MCP `2026-07-28`, A2A `1.0.1`, SPIFFE. | Use established identity, audience, delegation and discovery contracts. Protocol compatibility and application authorization remain distinct. |
| 6 — product-specific code | Namespace-to-principal policy, protected namespace discovery, credential-to-source attribution and auditable decisions. | This is the narrow custom layer Sentinel owns. It is application policy over reused protocols, not a custom identity provider. |

The report lives with the consuming project's research, rather than changing a
shared skill installation. A public wiki entry can publish this sanitized
document through the repository's existing publication process.

## Current baseline and concrete gaps

At the reviewed source commit:

- The namespace service binds only `127.0.0.1`. Host, Origin and Fetch Metadata
  checks guard that local browser boundary. None authenticate a remote user.
- Namespace routes and separate journals isolate data by requested namespace;
  there is no mapping from an authenticated principal to permitted namespaces.
  The registry endpoint currently describes all registered namespaces.
- The MCP process is stdio-only. Its receiver URL must be an explicit numeric
  loopback URL. Reads have fixed paths, schema validation, deadlines, byte limits,
  and receiver identity/epoch checks; they send no authentication credential.
- The SDK's read-only annotations describe tool behavior; an annotation is not
  an authorization enforcement point. Coverage identity checks detect accidental
  retargeting/restart, not a malicious process sharing local account authority.
- No login, session store, token issuer/validator, namespace permissions, or TLS
  configuration is present. Network exposure therefore requires an implementation
  increment, not a bind-address switch.

Source pointers at the reviewed commit: `tools/namespaces.py`,
`tools/mcp_server.py`, `tools/mcp_adapter.py`,
[namespace design](../design/namespace-vertical-slice.md), and
[existing MCP reuse decision](DRTW-mcp-server.md).

## What the agentic landscape changes

The useful shift is from an undifferentiated API key to separately attributable
human, workload and delegated-agent access. Existing standards already cover
most of that shift:

| Surface | Current reusable approach | Consequence for Sentinel |
| --- | --- | --- |
| Browser operator/viewer | OIDC sign-in, optionally MFA at the provider, followed by an application session | Use `(issuer, subject)` as the stable identity. Map membership to namespace permissions server-side. |
| Autonomous collector | Dedicated service identity, OAuth client credentials where an existing issuer supports it, or an opaque scoped credential for the limited pilot | Bind the authenticated producer to an explicit namespace and allowed signal/source scope. A claimed seat ID remains evidence, not its credential. |
| Agent acting for a person | Audience-scoped delegated token; token exchange where needed and supported | Preserve subject and actor. An agent should not receive an owner's refresh token or the OpenRig daemon's administrative credential. |
| Local MCP | Official SDK over stdio, with credentials provisioned to the local process only if its downstream service requires them | Keep the current local route. No browser OAuth ceremony is needed merely because a local process speaks MCP. |
| Remote MCP | HTTP resource server using MCP authorization and compatible issuer/client discovery | Qualify the actual client/server protocol versions, audience enforcement and scope challenges. Ordinary website login alone does not make a remote MCP endpoint interoperable. |
| Agent-to-agent protocol | A2A advertises standard security schemes and uses external authentication | A2A discovery is not an identity provider. Sentinel does not need an A2A server just to observe OpenRig. |
| Fleet workload identity | SPIFFE/SPIRE short-lived workload identities and mTLS | Valuable when several hosts and independent workloads need automatic attestation/rotation; disproportionate for the first small desktop/LAN deployment. |

MCP's reviewed `2026-07-28` specification treats stdio and HTTP differently. For
authorized HTTP implementations it specifies protected-resource metadata,
authorization-server discovery, audience validation, and per-request access
tokens. It now favors Client ID Metadata Documents or pre-registration; dynamic
client registration is retained for compatibility and marked deprecated. This
must be checked against each real client before implementation. Tokens for
another resource must not be passed through the Sentinel MCP server.
[MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
[MCP token binding](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/security-considerations)

The A2A `1.0.1` schema supports API keys, HTTP authentication, OAuth2, OIDC and
mTLS declarations. It reuses web security; it does not turn an agent card's
claims into permissions. [A2A specification](https://a2a-protocol.org/v1.0.1/specification/)

Agent-specific products are adding governance and delegation above those
standards. Microsoft Entra Agent ID documents agent identities, blueprints,
application permissions and user-delegated tokens; Auth0's agent offering
includes delegated third-party credentials and human approvals. These are
plausible integrations when an organization already operates that platform.
Neither is necessary merely to read Sentinel telemetry, and their current
entitlements, costs and tenant availability were not established here.
[Entra agent identity](https://learn.microsoft.com/en-us/entra/agent-id/agent-identities)
[Auth0 agent architecture](https://auth0.com/architectural-playbook/get-ai-agents-into-production)

FastMCP now documents OAuth integrations, provider-neutral checks and agent
authentication extensions; its August 2026 release announcement labels identity
assertion support beta. It is a credible future implementation alternative,
but Sentinel already uses the official SDK. Replacing that tested adapter or
adding a hosted MCP gateway needs a concrete capability requirement and a new
comparison, not a general preference for an agent-branded product.
[FastMCP](https://gofastmcp.com/)
[FastMCP 4 announcement](https://blog.gofastmcp.com/3mufbh2vcv22o)

## Candidate comparison

These are architecture candidates, not interchangeable libraries. Machine
credentials and mTLS can complement the first three browser/login candidates.
Every candidate still needs Sentinel's namespace policy and TLS for ordinary LAN
access. None allows a browser to call privileged OpenRig daemon endpoints.

| Candidate | Layer | Benefits | Costs/limits | Proposed disposition |
| --- | --- | --- | --- | --- |
| Existing OIDC provider + Authlib client + server-side session | 4/5 | Reuses account/MFA lifecycle; native application UX; standard identity available to namespace checks | Optional maintained web/session stack required; exact callbacks, issuer validation, session expiry and logout need tests | **First choice if a provider exists** |
| Existing OIDC provider + OAuth2 Proxy + application policy | 4/5 | Offloads sign-in and cookie handling to a maintained component | Adds a service and trusted-header boundary; backend must not accept forged headers or bypass traffic; remote MCP requires separate handling | **Second choice if proxy operation is already standard**; does not use Tailscale Serve |
| Self-hosted Keycloak + standard OIDC client | 4/5 | Unified human/service identities; mature protocol surface and token exchange | Separate identity service, storage, backups, updates and operator responsibilities | **Third choice if no provider exists and identity should be shared across products** |
| Self-hosted authentik + standard OIDC client | 4/5 | OIDC and machine flows, policy mappings, expiry and rotation | Same additional identity-service burden; product licensing and exact feature set need qualification | Viable alternative if it is already operated or its administration model is preferred |
| Expiring opaque scoped credentials with a small session exchange | 2/5 | Smallest initial dependency footprint; explicit revocation, namespace/source binding possible | Product must own issuance, storage, recovery and auditing; no built-in user/MFA lifecycle; poor fit as the permanent multi-user browser login | Limited pilot fallback or producer credential mechanism; not a homegrown OAuth server |
| mTLS using existing organizational PKI | 4/5 | Strong device/client authentication and optional certificate-bound OAuth tokens | Certificate enrollment/revocation/recovery; device identity is not automatically a human identity; awkward browser onboarding | Optional collector/device hardening when PKI already exists |
| SPIFFE/SPIRE workload identity | 4/5 | Short-lived workload credentials, attestation, automatic rotation and cross-host identity | Additional server/agent operations; no human login UX; not a direct drop-in for this Python desktop receiver | Defer until multi-host workload scale justifies it |

### DRTW scores and limits

Weights: security 0.30, adoption 0.25, compatibility 0.25, maintenance 0.15,
bundle/operational footprint 0.05. Scores use 1–5; higher is more favorable.
Security and compatibility are **engineering assessments**, not penetration-test
or CVE scores. No candidate was audited or installed for this report. Adoption
uses the public repository evidence below as a rough proxy: 2,000–9,999 stars
scores 3 and 10,000–49,999 scores 4. Standards/patterns without one comparable
repository receive a neutral 3, not an invented user count. Maintenance scores
reflect visible maintained documentation/recent releases and are not support
guarantees. Footprint includes operational cost, not just wheel bytes.

| Candidate | Security | Adoption | Compatibility | Maintenance | Footprint | Weighted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing OIDC + Authlib | 4 | 3 | 5 | 4 | 4 | **4.00** |
| Existing OIDC + OAuth2 Proxy | 4 | 4 | 3 | 4 | 3 | **3.70** |
| Keycloak + standard client | 4 | 4 | 3 | 4 | 1 | **3.60** |
| authentik + standard client | 4 | 4 | 3 | 4 | 1 | **3.60** |
| Opaque scoped credentials/session exchange | 3 | 3 | 4 | 3 | 5 | **3.35** |
| Existing PKI/mTLS | 4 | 3 | 2 | 4 | 2 | **3.15** |
| SPIFFE/SPIRE | 4 | 3 | 1 | 4 | 1 | **2.85** |

The first candidate's compatibility 5 measures architectural fit with the
requested application-owned login and Python stack, **not existing drop-in
compatibility**. Absence of an existing OIDC provider materially lowers its
operational advantage. The numerical ranking should not hide that dependency.
Keycloak and authentik tie as the third solution archetype, a separately operated
identity provider; this review does not establish a winner between them. Exact
feature licensing and operations need qualification before that choice.

Registry/release snapshot retrieved 2026-12-02:

| Project | Observed version/release | Evidence |
| --- | --- | --- |
| Authlib | `1.9.11`, uploaded 2026-12-02; Python `>=3.10`; repository 5,468 stars | [PyPI JSON](https://pypi.org/pypi/Authlib/1.9.11/json), [repository](https://github.com/authlib/authlib) |
| OAuth2 Proxy | `v7.15.6`, released 2026-11-05; 15,424 stars | [release](https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.6) |
| Keycloak | `26.8.2`, released 2026-11-05; 38,188 stars | [release](https://github.com/keycloak/keycloak/releases/tag/26.8.2) |
| authentik | `2026.8.7`, released 2026-11-25; 26,548 stars | [release](https://github.com/goauthentik/authentik/releases/tag/version/2026.8.7) |
| SPIRE | Repository 2,648 stars; no release selected | [repository](https://github.com/spiffe/spire) |

Versions are observations, not recommended pins. The newly uploaded Authlib
version especially requires normal release/advisory review before adoption.
No download counts, costs, operational benchmarks, vulnerability clearance, or
commercial support promises were inferred from these metadata.

## Concrete authorization model

Use one server-side policy entry point before a namespace store or resource is
selected. Its inputs should be a verified principal, requested action, exact
namespace, and relevant source binding. A namespace identifier supplied by a
request or displayed in the dropdown is never permission to access it.

Represent the accepted setup choices as direct user grants and team membership
grants over the same actions and namespace IDs. The effective permission set can
be their union, bounded by principal disablement, credential scope/expiry and
source restrictions; absent grants deny access. An administrator must be able to
inspect why access is allowed, change either grant path, and revoke access
without restarting the collector. Record grant/membership changes in the audit
trail. A new relationship-authorization service is unnecessary for this small
membership model; reevaluate one if nested teams, resource sharing or complex
policy rules become actual requirements.

| Proposed principal | Initial capabilities | Explicit exclusions |
| --- | --- | --- |
| Human viewer | List permitted namespaces; read permitted status, roster, snapshot, history and coverage | Telemetry writes; credential issuance; agent control |
| Telemetry producer | Submit an allowlisted signal for a fixed namespace/source binding | Read other projects; choose an arbitrary namespace; impersonate another source |
| MCP reader | Read the configured namespace subset through the bounded adapter | Collector credentials; arbitrary URLs/files; execution or harness approvals |
| Sentinel maintainer | Manage Sentinel registrations/access grants through an explicitly reviewed administrative path | OpenRig daemon administration or answering native harness prompts merely by holding this role |

Proposed grant record: stable principal ID, issuer/type, allowed actions,
namespace IDs, source binding if applicable, issued/expiry times, revocation
version, and an audit-safe credential identifier. Keep secret values out of the
project registry and source files. The collector's authenticated identity must
be recorded separately from node/seat/instance claims in its telemetry. A
well-authenticated producer can still send incorrect observations.

Filter namespace enumeration as well as individual reads. Enforce the same
decision on history, replay, coverage and event subscriptions. On expiry or
revocation, prevent a long-lived stream or cached response from retaining access.
Cache keys must include namespace and the effective principal/policy version;
authorization results need bounded lifetime. A Redis cache would not replace
the durable grant registry, journal or policy.

Browser sessions should use an opaque session ID in a `Secure`, `HttpOnly`
cookie, with a deliberate SameSite setting, CSRF protection on state-changing
requests, and idle/absolute expiry. Store OIDC tokens server-side and validate
issuer, client/audience, state/nonce and exact callbacks using maintained code.
Use authorization code with PKCE S256. TLS is part of the LAN pilot because
credentials and browser sessions cross the network; it cannot all be deferred
to the later remote stage. The user may choose an existing certificate service
or a trusted internal CA. [OAuth security BCP](https://www.rfc-editor.org/rfc/rfc9700.html)
[Authlib PKCE](https://docs.authlib.org/en/stable/oauth2/client/http/index.html)

For opaque machine credentials, generate independent high-entropy secrets,
retain only verification hashes, compare in constant time, constrain scope and
expiry, support rotation/revocation, and never place tokens in URLs. Reuse a
secret manager for delivery where one is already operated. This is distinct
from building JWT signing, refresh-token grants, or a custom OAuth issuer.

## OpenRig integration boundary

The [detailed OpenRig source analysis](openrig-gate3-analysis.md) reports scoped HTTP MCP grants in the
installed `0.7.21` distribution, alongside a separate administrative daemon
credential. Its MCP grant path can provide a seat, rig/root restrictions,
ownership and revocation, with an external `openrig.grant/v1` contract and
optional OAuth metadata for the `openrig.work` resource scope. Those mechanisms
are relevant reuse precedents and should inform the adapter contract.

At OpenRig source pin `255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`,
`packages/cli/src/mcp-http.ts` defines file grants and their validation at lines
28–71, token mint/revoke/rotate/match at 107–155, OAuth discovery at 214–236,
and external grant validation at 262–314. File grants have a creation timestamp
but no expiry field/enforcement; external grants support expiry. The resource
scope is explicitly `openrig.work`, and the external validator requires work
access-class semantics. No generic Sentinel grant extension was established.
[Pinned MCP grant implementation](https://github.com/mvschwarz/openrig/blob/255fa70888fbcb8f62df3b31c7d3b5e81e2447dc/packages/cli/src/mcp-http.ts)

They do **not** by themselves authenticate Sentinel browser users, express
Sentinel namespace permissions, or authorize telemetry intake. An OpenRig
`openrig.work` grant is not a Sentinel audience. Reuse an issuer or identity
mapping only through an explicit supported resource contract; do not copy an
administrative daemon bearer into a browser, collector configuration, or model
context. The exact source functions and broader runtime findings belong to the
companion OpenRig analysis, rather than an unverified compatibility claim here.

The companion telemetry inspection found two integration prerequisites at the
existing exporter pin. Its endpoint builder expects the legacy `/v1/logs`
suffix, while the new shared service uses `/v1/namespaces/<id>/logs` and the
matching metrics path. Its source/export requests do not expose a general
credential-header configuration. Therefore authenticated shared ingestion needs
an explicit compatible transport change and end-to-end exporter qualification.

More seriously, a rig filter scopes seat inventory but the finite queue stream
is daemon-wide at the inspected baseline. Putting that stream into a
namespace-specific journal does not make its records project-specific. Source
attribution/filtering must be verified before the first multi-project deployment;
request authorization cannot repair already misattributed observations. This is
a separate acceptance gate from login and storage isolation. Exact exporter
function/source references are in the companion OpenRig analysis and
[source coverage reference](../reference/source-coverage.md).

Keep three questions separate: who is the caller (authentication), which
Sentinel data/action is allowed (authorization), and whether a specific harness
tool execution was approved. OIDC consent or Sentinel admin status does not
answer a Claude Code/Codex native permission prompt. If future delegated actions
are added, preserve the actor and subject via an existing issuer's supported
token-exchange mechanism and maintain a distinct approval record.
[OAuth token exchange](https://www.rfc-editor.org/rfc/rfc8693.html)

## Delivery order with independent work tracks

The pilot can progress in three parallel source tracks after identity direction
is chosen: (A) browser login/session and TLS integration, (B) namespace/source
authorization and credential lifecycle, and (C) adversarial compatibility tests,
documentation and migration. Integrate at the shared principal/action/namespace
contract before exposing a listener.

The later remote stage adds multi-host deployment, remote MCP interoperability,
delegated-user flows if required, operational recovery and revocation across
replicas. Evaluate mTLS/SPIFFE and an external policy engine only when workload
attestation or cross-product policy is a real requirement. Remote internet
exposure, choosing a managed identity vendor, and joining a tailnet remain
deployment decisions.

Acceptance should cover wrong audience/issuer/namespace, producer attempting a
read, viewer attempting ingestion, forged proxy headers, expired/revoked tokens,
session logout, stream invalidation, list filtering, restart/key rotation,
cross-namespace cache/replay, and denial audit records without leaked secrets.
Run the existing OpenRig telemetry wire fixtures with the authenticated transport
to ensure an auth change does not discard or misattribute observations.

## Resolved provider gate and remaining deployment choices

The self-hosted direction is selected; initial sign-in uses Google with a
protected local recovery administrator.
The accepted audience requires individually identified viewers, direct user
grants and team grants. A stable hostname and separate identity realm per
organization are now selected. Remaining choices are certificate/ingress
configuration, enrollment/recovery and the verified host resource budget.
Source work can prepare deployment configuration and the
principal/namespace contracts while these choices are resolved.

## Decision status and follow-ups

- **Recommended:** existing OIDC provider + maintained Python client/session
  integration; distinct scoped producer and reader identities.
- **Alternative:** OAuth2 Proxy when an existing proxy deployment makes it the
  simpler supported path; application namespace authorization remains required.
- **Selected hosting direction:** self-hosted service; the follow-on DRTW
  recommends Keycloak with PostgreSQL and optional Google brokering.
- **Rejected for this scope:** custom OAuth server; a shared administrator token
  as browser login; interpreting Tailscale membership or telemetry seat names
  as sufficient namespace authorization.
- **Deferred:** remote HTTP MCP, mTLS/SPIFFE, delegated control and centralized
  relationship-policy engines until their specific requirements are accepted.
- **Adopted/installed:** none by this research.

Follow-ups: qualify the selected provider; pin and audit selected dependencies;
validate SDK/provider/client compatibility; review TLS/session implementation;
qualify the concrete producer credential delivery path; implement and test
namespace authorization; publish this sanitized research through the established
wiki after integration. No credentials, users, services, runtime settings or
source implementation were changed for this report.

## Additional primary references

- [Authlib documentation](https://docs.authlib.org/en/stable/)
- [OAuth2 Proxy configuration, 7.15.x](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/)
- [Keycloak OIDC](https://www.keycloak.org/securing-apps/oidc-layers)
- [Keycloak token exchange](https://www.keycloak.org/securing-apps/token-exchange)
- [authentik OAuth/OIDC provider](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/)
- [SPIFFE overview](https://spiffe.io/docs/latest/spiffe-about/overview/)
- [OAuth mTLS/certificate-bound tokens, RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html)
- [Python HTTP server limitations](https://docs.python.org/3/library/http.server.html)
