# Self-hosted identity service

Reviewed: **2026-12-02**. Status: deployment preparation and proposed application
integration. No identity service has been activated by this work. Sentinel's
released receiver remains local-only; preparing an identity provider does not
add authentication to that receiver.

## Selected direction

Use a reusable **Keycloak service with PostgreSQL**, deployed separately from
Sentinel, with **one identity realm per organization**. The initial policy uses
Google sign-in with a protected local recovery administrator. Applications use
OIDC against Keycloak, so adding another upstream provider does not require each
application to implement that provider's authentication flow.

The [self-hosted provider comparison](../research/DRTW-self-hosted-identity.md)
explains this recommendation. Keycloak is an established Apache-2.0 identity
provider with supported containers, Google brokering and organization features.
Its use does not require a managed identity subscription. Existing hosting,
storage, backups and operator time still have costs; available host capacity
must be checked before deployment.

The initial deployment is one identity node and a dedicated database. Additional
cloud projects, replicas, managed databases and paid identity products are not
needed for the initial preparation. This is a cost boundary, not a claim of free
production operation or high availability.

![Proposed identity, authorization and entitlement boundaries.](../../site/assets/diagrams/identity-service-boundaries.svg)

## Three separate responsibilities

| Layer | Responsibility | Must not imply |
| --- | --- | --- |
| Identity provider | Authenticate a person, MFA, sessions, upstream identity links and organization membership | Permission to read every project or operate OpenRig |
| Sentinel | Authorize each namespace/action, manage direct and team grants, revoke application sessions and credentials | That organization membership or a selected dropdown grants access |
| Future subscription service | Track customer subscription state and product entitlements | That a payment event proves identity or replaces namespace authorization |

Keep the provider integration standards-based. Each application and environment
has its own client and exact redirect URIs; credentials and resource audiences
are not shared with OpenRig. Bind people to `(issuer, subject)` rather than using
an email address as the permanent account key.

### Organization model

The selected default is **a separate realm for every organization**, hosted on
the shared identity service. This replaces the earlier proposed shared-realm
model. Each realm has its own users, credentials, roles/groups, application
clients, signing-key configuration, sessions and upstream identity-provider
configuration. Platform operators use the separate `master` administration
realm; customer applications do not authenticate against it.

The shared HTTPS hostname is selected in the private deployment record. The
issuer includes the realm path, for example
`https://identity.example.net/realms/org-example`. The hostname alone is not an
OIDC issuer. Give each organization an immutable internal tenant ID and a stable
realm identifier; changing a display name must not rename the realm or issuer.

Maintain an explicit server-owned mapping from tenant ID to exact issuer,
client ID and permitted namespace IDs. Use only allowlisted issuer discovery
and key endpoints. A URL parameter, submitted email domain, token `iss` field
or browser selection cannot register a new trusted issuer. Never fetch metadata
from an arbitrary issuer or try every realm's keys until a token validates.
Cache discovery and signing keys by full issuer, including realm, not just host
or key ID.

Bind the chosen tenant, expected issuer and client to the login transaction
along with state, nonce and PKCE. Validate the callback and resulting tokens
against that same binding. Login transactions must expire and be single-use;
exchange each authorization code only at the transaction's bound issuer token
endpoint. The authenticated `(issuer, subject)` must map to the
requested tenant before evaluating direct or team namespace grants. Identical
emails, subject strings, client names or key IDs in two realms do not merge
their identities or permissions.

A person participating in multiple organizations has separate realm identities.
Organization switching must establish the target realm's authenticated session
and permissions, cancel previous streams and invalidate tenant-specific cached
results. An upstream Google session may make the next login convenient, but
cross-realm SSO, account linking and logout are not automatic application
guarantees. Define logout/revocation behavior per realm and application session.

Keycloak's separate Organizations feature is not required to implement this
one-realm-per-customer boundary. Realms still share the server, database,
infrastructure administrators and failure/resource limits. Customers requiring
stronger infrastructure or administrator isolation need a separately qualified
dedicated deployment. Realm-per-organization provisioning also increases client,
broker, policy and key-rotation configuration; keep a versioned baseline and
review tenant-specific overrides rather than copying secrets between realms.

Do not promise customer isolation from a group claim alone. Prove server-side
tenant scoping across registry, snapshots, history, streams, search, archives,
administration and service credentials. Global source evidence must retain its
actual scope; the [OpenRig analysis](../research/openrig-gate3-analysis.md)
documents why daemon-wide queue data cannot be placed in restricted project
namespaces merely by changing its label.

### Human sign-in and invitations

The selected initial policy is [Google sign-in plus local administrative recovery](../guides/identity-google-login.md).
Google remains replaceable through standard brokering for future organizations.

Use the maintained OIDC authorization-code flow with PKCE, state and nonce
validation, exact issuer/audience checks and bounded callbacks. Keep tokens
server-side; use Secure, HttpOnly session cookies and CSRF protection. Require
MFA for administrative access and retain a separately protected recovery path
that does not depend on the same upstream Google account.

Google Workspace accounts and explicitly admitted external Google accounts are
both possible sign-in sources. The OAuth application's audience and test versus
production state must match the intended users. A Workspace-only audience will
not admit every external collaborator. Request only the identity scopes needed
for sign-in; Gmail, Drive and organization-directory access are separate needs.

Configure and qualify Google brokering separately in each organization's realm,
using its exact broker callback URI and scoped client-secret references.
Avoid automatic account linking or organization admission merely because an
email or domain matches. Linking existing accounts requires proof of control;
organization admission and project grants remain explicit administrative acts.
Sending invitations is a separate operator action. Preparing this deployment
does not create accounts, contact collaborators or send email.

Google OAuth project/client preparation is required for this selected initial
policy. Reuse an appropriate
existing project if available; creating a project is distinct from enabling
billable cloud services. No project, client, billing attachment or Google
Identity Platform resource is created by these files.

Explicitly review broker first-login admission: disabling realm self-registration
does not disable automatic broker user creation. Google Testing status is not
an application allowlist. Closed namespace access, proof-of-control linking and
the local MFA recovery path require separate verification.

### Machine access

Collectors have independent, revocable credentials bound to namespace, source
and ingestion action. A browser cookie, Google access token or OpenRig control
token must not authorize ingestion. Browser login must not grant native harness
control. Local MCP stays on stdio; remote MCP needs separate resource metadata,
audience validation and client qualification.

The pinned exporter currently lacks configurable authentication headers and
requires a different URL suffix from the shared receiver. Resolve and verify
that transport compatibility before enabling authenticated collection. Preserve
checkpoint-bound identity and pending delivery during any migration.

## Container and ingress boundary

The [deployment guide](../guides/identity-deployment.md) explains the reusable
files in the repository's `deployments/identity/` directory. It uses an optimized official Keycloak image, PostgreSQL persistence,
external secret files and explicit resource limits. Image identities and actual
host bindings must be supplied and reviewed before activation.

Expose only the login/application endpoint through the existing HTTPS proxy.
Keep the database and management/health interfaces off public host ports. The
proxy must overwrite forwarded headers, and Keycloak must trust only the exact
proxy addresses. A container proxy cannot use another container's loopback as
its upstream; its deployment needs a reviewed private network attachment or
host gateway configuration rather than broadening the bind address silently.

Restrict identity administration at the ingress boundary to a reviewed trusted
route, in addition to administrator MFA. A separate admin hostname changes URL
generation; it does not by itself prevent access to `/admin` on another host.
Review the vendor's public path allowlist for realm, resource and discovery
endpoints, and keep management, metrics and administration off the general
public route. Restrict `/realms/master` and its descendants to the operator route
before applying any broader public `/realms/` rule; hiding `/admin` alone does
not restrict the platform administration realm's authentication endpoints.

The stable HTTPS hostname is selected; record each realm's full issuer before
creating application clients. TLS protects
both LAN and internet-facing authentication. Direct tailnet connectivity can
carry traffic, but Tailscale Serve is not part of this design and a tailnet
address is not a user identity. Public login availability and public Sentinel
data access are separate deployment choices.

Provision secrets through the host's existing approved secret mechanism.
Keep secret values out of Git, Compose configuration output, shell arguments
and build layers. Remove temporary bootstrap administrator credentials from the
runtime configuration after a verified administrator and recovery path exist;
manage the temporary account explicitly as well.

## Recovery and later redundancy

One node and one database are a single failure domain. Back up the PostgreSQL
database, provider/client configuration and the secret material necessary to
restore the service. Encrypt and restrict backups, document retention, and
rehearse restoration into an isolated environment. Realm exports alone are not
a complete operational backup. A database migration needs a pre-upgrade backup;
an older image is not necessarily safe against a migrated database.

For later redundancy, preserve the canonical issuer, clients, signing keys and
account identities. Qualify supported Keycloak clustering, shared database
availability, session/cache behavior, proxy health routing and recovery targets.
An independent database copy with a second hostname is not a transparent
identity mirror. An inactive restore target is a disaster-recovery option, not
automatic failover. No replicas or cloud resources are provisioned now.

Keycloak's supported cache implementation is its own concern; Sentinel's
separate PostgreSQL/cache/archive roadmap does not introduce Redis into this
identity deployment.

## Acceptance and delivery

| Requirement | Evidence needed before claiming support |
| --- | --- |
| Host fit | Current free memory/storage, existing reservations and proxy ownership; resource envelope reviewed |
| Secure ingress | Exact HTTPS issuer, valid certificate, forwarded-header rejection, no public database/management ports |
| Human identity | Actual local/upstream sign-in, callback validation, MFA, account-linking and recovery checks |
| Realm boundary | Two realms with colliding email/subject/client/key labels; wrong-realm tokens, login mix-up and arbitrary-issuer discovery denied; key caches, switching and logout remain scoped |
| Namespace access | Direct/team grants, no-grant denial, revocation and cross-organization negative tests |
| Collector access | Exact exporter compatibility, authenticated namespace/source binding and checkpoint-safe migration |
| Operations | Readiness, persistence across restart, restored backup and reviewed upgrade/rollback |
| Product readiness | Invitation controls, clear administration, cost boundaries and subscription responsibilities documented |

This is preparation under SA-03, SA-07, SA-08 and SA-13 in the
[pilot acceptance plan](../wiki/namespace-pilot-acceptance.md). PM issue and PR
identifiers are pending. The identity scaffold is not included in a published
Sentinel release. Local configuration/documentation checks, image/runtime tests,
host activation and public wiki publication are separate evidence stages.

## Primary references

- [Keycloak production containers](https://www.keycloak.org/server/containers)
- [Keycloak hostname configuration](https://www.keycloak.org/server/hostname)
- [Keycloak reverse proxy configuration](https://www.keycloak.org/server/reverseproxy)
- [Keycloak organizations](https://www.keycloak.org/docs/latest/server_admin/#managing-organizations)
- [Keycloak identity brokering](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker)
- [Keycloak high availability](https://www.keycloak.org/high-availability/introduction)
- [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)
- [General authentication research](../research/DRTW-gate3-agent-auth.md)
