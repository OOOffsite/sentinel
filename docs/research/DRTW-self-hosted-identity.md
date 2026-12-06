# DRTW: self-hosted identity for Sentinel and future hosted organizations

Reviewed **2026-12-02**. Status: **deployment recommendation and preparation;
not installed, exposed, load-tested, or certified**. This is the focused
self-hosted follow-up to [Gate 3 identity research](DRTW-gate3-agent-auth.md),
which evaluated seven approaches through all six DRTW discovery layers. The
self-hosted preference supersedes that report's assumption that an existing
OIDC provider would be reused. Its application authorization and agent-access
boundaries still apply.

**Gate 5 decision:** use one identity realm per organization on the shared
service. This supersedes the original shared-realm recommendation. The stable
HTTPS hostname is selected in the private deployment record; no DNS, realm or
service has been activated by this decision.

**Gate 6 decision:** the first organization's realm will use Google sign-in
with a protected local recovery administrator. The
[preparation guide](../guides/identity-google-login.md) records the selected
policy; Google/client/account setup and live verification remain pending.

The required starting audience is an owner across devices and two collaborators.
Future hosted customers need organization membership and delegated team access.
Setup must offer direct user grants and team grants, both adjustable later in
the Sentinel administration UI. This describes required behavior, not an
existing administration feature. Personal identities and deployment addresses
are excluded from this public report.

## Decision

**Prepare Keycloak with PostgreSQL as a separately operated, reusable identity
service.** Use its official optimized container, a stable HTTPS issuer, and one
OIDC client per application. Keep Sentinel's browser sessions, namespace grants,
producer credentials, and subscription entitlements explicit in Sentinel.

Keycloak **26.8.2** is the observed candidate release. An image digest, matching
database support matrix, release advisories, and deployment configuration must
be qualified before launch; a version number in this research is not that
qualification. No account, identity provider registration, network exposure,
paid service, or invitation was created by this research.

The recommendation follows three concrete requirements: permissively licensed
self-hosting, organization-aware identity that can serve more than one product,
and an ordinary PostgreSQL/container operational model. It does not depend on
buying a hosted identity subscription. It does require operating and updating a
security-critical service.

## Three self-hosted finalists

| Candidate | Relevant capabilities | Main constraint for this deployment | Disposition |
| --- | --- | --- | --- |
| **Keycloak 26.8.2** | OIDC/OAuth, Google identity brokering, realms and organizations, organization membership and groups; Apache-2.0 license. | JVM/database operational footprint; organizations do not provide dedicated infrastructure or Sentinel authorization. | **Recommended.** Best fit for a reusable permissively licensed service with later customer organizations. |
| **ZITADEL 4.21.0** | Organization-oriented identity, project grants and delegated administration; instances have an issuer and can contain multiple organizations. | Version 3 onward uses AGPL-3.0 with a commercial alternative; the exact hosting/modification/distribution model needs license review. | **Second choice.** Strong B2B model if its license obligations and operating model fit the hosted product. |
| **authentik 2026.8.7** | OIDC provider, identity sources, policy flows and application access; core code is MIT. | Its documented multi-tenancy is **Enterprise alpha** with additional tenant licenses; expression policies can access all tenants. Branding is a separate feature from tenant isolation. | **Third choice for this scope.** Attractive for internal application SSO, but paid alpha tenancy should not underpin the proposed customer isolation contract. |

This focused engine comparison follows the broader approach discovery.
The preceding report also evaluates
Authlib, OAuth2 Proxy, scoped machine credentials, mTLS and SPIFFE/SPIRE. Those
remain complementary components or alternatives for different boundaries.

### Weighted engineering assessment

Scores below are **analyst judgments from 1 to 5**, not audit findings, benchmark
results, security certifications, or measured user adoption. They use the DRTW
weights: security fit 30%, adoption confidence 25%, compatibility 25%, maintenance
15%, footprint 5%. All three receive the same security-fit score because this
research has not established a defensible security ranking.

| Candidate | Security fit | Adoption confidence | Compatibility | Maintenance | Footprint | Weighted total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keycloak | 4 | 4 | 5 | 4 | 3 | **4.20** |
| ZITADEL | 4 | 3 | 4 | 4 | 4 | **3.75** |
| authentik | 4 | 4 | 3 | 4 | 3 | **3.70** |

Compatibility favors Keycloak's license and organization/broker model for this
specific plan. The authentik tenancy caveats reduce its fit for the future
customer model, not its general quality. ZITADEL's license review is an unresolved
requirement, not a finding that proprietary applications cannot use its API.
Adoption confidence is a conservative qualitative judgment about available
ecosystem evidence; repository attention does not measure deployments. The
0.05 difference between second and third place is not decision-significant.
Footprint scores are approximate architectural judgments pending measurement.

## Reuse and tenant boundaries

Keycloak should be a service that applications integrate with, not a component
embedded into Sentinel's runtime or a fork maintained by Sentinel. Use OIDC
discovery and standard clients. Share the identity service when appropriate;
keep each product's audience, client credentials, redirect URIs and access
policy separate.

Keycloak's versioned administration guide documents realm organizations,
membership, groups, identity brokering and organization-related token claims.
Those capabilities provide an identity foundation. They do not make an
organization claim equivalent to permission to inspect any Sentinel namespace.

| Boundary | Recommended use | What it does not establish |
| --- | --- | --- |
| Platform administration realm | Restrict identity-service operators; keep application users out of its administration roles. | Customer ownership of identity infrastructure. |
| Customer realm | One realm per organization, with its own stable issuer, users, clients, keys, login policy and identity-provider configuration. | Process, database, infrastructure-administrator or resource isolation between customers. |
| Application organization | Stable tenant identity mapped server-side to its allowed realm issuer and namespace grants; Keycloak Organizations is optional within a realm. | A subscription, a namespace grant from membership alone, or a dedicated infrastructure boundary. |
| Team/group | Organization-scoped membership used by application grants. | Automatic permission to all current or future namespaces. |
| Sentinel namespace | Explicit telemetry/read/write access policy and data partition inside the service. | Identity verification merely because a namespace ID was supplied. |
| Dedicated deployment and database | A future option for customers whose isolation or operations requirements demand separate infrastructure. | Safety without tested deployment, backup and access controls. |

For the pilot, prepare the first organization's dedicated realm and a second
synthetic realm for isolation checks. Additional customer organizations receive
separate realms. This is the selected identity boundary, replacing the earlier
shared-realm proposal. Realms still share the same server and database
infrastructure. A separate deployment and database remain a future option when
stronger contractual or technical isolation is required. The
[identity design](../design/identity-service.md#organization-model) defines
allowlisted multi-issuer handling and cross-realm acceptance requirements.

The application model should use stable keys such as
`(issuer, subject)`, `organization_id`, `team_id`, and `namespace_id`. Treat a
team identifier as organization-scoped. Do not use mutable email addresses or
display names as authorization keys. An organization selected in the browser
must be checked against verified membership and the requested resource.

Both direct and team grants remain selectable. Compute effective permissions
from applicable grants with explicit principal disablement, expiry and
revocation. Default to no grant. Record the grant change and policy revision,
and define a bounded revocation interval across browser sessions, API requests
and long-lived connections. Organization membership alone must never imply
administration. This small policy is sufficient for the pilot; a separate
general-purpose policy engine has not been justified.

## Google as an optional upstream identity

Keycloak has a built-in Google broker. A Google OAuth client, authorized redirect
URI and consent configuration are still required. Existing command-line Google
authentication is not a substitute for the application's OAuth client.

Support for both personal Google and Workspace accounts requires an audience
configuration that permits those users; an organization-internal consent app
alone is insufficient. Workspace administrators may impose additional app
access policy. A requested `hd` value is a login hint; a domain restriction must
check the validated returned `hd` claim. An email suffix is not proof of
Workspace membership. Use the stable subject identifier for account mapping.

Brokered identities still require explicit Sentinel membership and grants. Do
not automatically grant a namespace based on an email domain. Qualify account
linking and recovery so a matching email cannot silently take over an existing
account. Enable MFA appropriate to the chosen identity path and keep a protected
emergency operator identity that does not rely solely on Google availability.

This plan does not require new Google compute infrastructure. It does not assert
that every Google feature or future identity arrangement is free. Consent,
administrative policy, service terms and any paid feature choices remain
separate checks. Google brokering is an authentication option, not redundant
hosting for the identity service.

## Subscription billing remains application policy

An identity organization represents membership, not a paid subscription.
Maintain a separate entitlement model keyed by stable organization ID. Product
limits, seats, billing customer IDs, grace periods and suspension belong there.
No billing provider is selected by this report.

Future billing events need authenticated delivery, idempotent processing,
reconciliation and an audit trail. Check current entitlements at the protected
service boundary; a long-lived token's cached plan claim is not authoritative
after suspension or downgrade. Define whether a suspended customer can still
sign in to account/billing pages while telemetry access is removed. Test that
distinction before selling subscriptions.

Customers may delegate team membership or product administration within their
organization. That must not expose realm-wide identity administration, other
customers' directories, platform client secrets, or billing records. Neither a
team manager nor a billing owner should automatically become a Sentinel or
OpenRig operator.

## Single-node deployment now

Prepare an official optimized Keycloak image, PostgreSQL, private service
networking and an existing HTTPS ingress. Run production `start --optimized`,
not `start-dev`. Pin image digests during qualification. Preserve separate
database credentials, application-client secrets and operator credentials.
Keep secrets outside Git and deployment exports.

The Keycloak container guide recommends approximately **2 GB memory for a smaller
production container** and explains its percentage-based JVM sizing. This is
not the whole-host budget: PostgreSQL, ingress, the operating system, existing
services and load headroom require additional capacity. Vendor sizing examples
are not a performance claim for this installation. Check available CPU, memory,
disk and backup capacity before starting it; do not silently add paid compute.

For comparison, authentik's Docker Compose guide specifies a minimum host of
2 CPU cores and 2 GB RAM for test/small-production deployments. ZITADEL's
Kubernetes examples include resource settings, but those example values are not
a universal production minimum. No comparative load test was performed.

The current Keycloak database guide lists PostgreSQL 14 through 18. Select and
pin a supported version against the **chosen Keycloak tag's** support matrix
before deployment; rolling documentation can move beyond a release. Use a
dedicated database and least-privileged database account, persistent storage,
database health checks and controlled upgrade/migration procedure.

Only the intended HTTPS application interface should be reachable by users.
Keep database and management health/metrics endpoints private. Keycloak's
reverse-proxy guide distinguishes the application ports from management port
9000. Trust forwarded headers only from the configured ingress, and configure
the canonical hostname/issuer explicitly. A LAN or direct tailnet path still
requires the application's identity controls and TLS. Tailscale Serve is not
part of this design.

The deployment scaffold should be reusable through explicit configuration:
issuer hostname, ingress connection, database location, secret references,
resource limits and backup destination. Use placeholder values until these
choices are supplied. A valid Compose configuration is preparation evidence,
not proof of a working identity flow or permission to expose it.

## Mirror and recovery readiness

Prepare recovery without describing a second container as high availability:

1. Record immutable image versions, reviewed configuration, database version and
   required secret/key references. Keep recovery material outside the live
   host's sole failure domain when an approved destination is available.
2. Take encrypted, consistent PostgreSQL backups using database-aware tooling.
   Preserve the signing keys and client/broker secrets necessary for recovery,
   including any external key stores. Do not copy a live database directory as
   though it were a consistent backup.
3. Treat realm JSON as configuration portability, not a complete recovery image.
   Keycloak's import/export guide excludes several runtime records and requires
   stopped nodes for a consistent export. An Admin Console export is not a
   complete backup.
4. Restore into an isolated environment with email, invitations and production
   callbacks disabled. Verify users, memberships, clients, login, application
   grants and recovery access; record measured recovery time and data loss.
5. Preserve one canonical issuer during failover. Plan DNS/ingress takeover,
   secret restoration and fencing so the old and replacement services cannot
   independently accept conflicting state under the same identity.

A standby on another host or provider can reduce recovery time after it is
tested. It is not transparent redundancy merely because its configuration was
copied. Independently initialized services with separate databases or issuer
identities are separate identity systems, not interchangeable mirrors.

For later high availability, qualify multiple application replicas across host
failure domains, database availability, load balancing, session/cache behavior,
key consistency and failure drills together. Two replicas on one host preserve
that host's failure risk. Follow the selected release's supported topology;
newer documentation is not evidence that an older pin supports every newer HA
mode. Set RPO/RTO targets before paying for cross-provider redundancy.

## Sentinel and OpenRig integration boundaries

Browser login should use the proposed server-side OIDC session flow. Machine
telemetry producers need separate namespace/source-scoped credentials with a
defined expiry, revocation and audit path. Human session cookies, IdP
administrator credentials and a broadly privileged OpenRig daemon token must
never be reused as exporter credentials.

OpenRig already has a separate MCP work-grant system; its fixed `openrig.work`
scope is not a Sentinel audience or namespace grant. Reuse standards and, where
appropriate, the identity provider. Do not transplant the grant implementation
wholesale or claim it supplies Sentinel policy. Authentication also does not
prove that an event was attributed to the correct source. Exporter path/header
compatibility and source isolation remain independent acceptance work described
in the [Gate 3 report](DRTW-gate3-agent-auth.md).

Local stdio MCP and remote HTTP MCP have different authorization boundaries.
An identity-service deployment does not itself add remote MCP OAuth support.
Harness tool approvals likewise remain a separate authority; a Sentinel login,
team role or subscription never grants permission to approve native prompts or
execute OpenRig work.

## Acceptance and remaining decisions

The canonical hostname and realm-per-organization model are selected. Before
activation, resolve ingress/TLS ownership, existing host capacity and backup
destination. Google sign-in with local recovery is selected; qualify the exact
broker admission/linking flow and recovery procedure. Select
initial organization membership and direct/team grants without publishing
personal contacts. Later customer-specific isolation, delegated administration,
billing policy and RPO/RTO are product decisions rather than container defaults.

Qualification should demonstrate:

- Correct issuer/audience and exact redirect validation; state, nonce and PKCE;
  secure server-side sessions, CSRF protection and logout behavior.
- Cross-organization and cross-namespace denial, including discovery, archives,
  streams and stale browser responses; explicit direct and team grant changes.
- Membership removal, principal disablement, producer revocation and IdP outage
  behavior within documented time bounds; no silent anonymous fallback.
- Separate least-privileged producer credentials and verified source attribution.
- Backup restoration, secret/key recovery, safe upgrades and restricted
  management/database access.
- Resource measurements with the target workload, not a claim derived from a
  vendor example or a running container.

## Evidence and limits

Context7 was queried for `/websites/keycloak`, `/websites/goauthentik_io` and
`/websites/zitadel`. It did not supply an indexed Keycloak 26.8.2 documentation
snapshot, so the versioned official administration guide was checked directly.
Rolling deployment guides are identified below; recheck them against the final
container pin. Versions and license files were inspected on **2026-12-02**.
This research includes no security audit, legal opinion, production benchmark,
host-capacity audit, installation or cloud billing estimate.

| Evidence | Source and use |
| --- | --- |
| Keycloak candidate release | [26.8.2 release](https://github.com/keycloak/keycloak/releases/tag/26.8.2); [exact-tag Apache-2.0 license](https://github.com/keycloak/keycloak/blob/26.8.2/LICENSE.txt). |
| Keycloak identity behavior | [26.8.2 administration guide](https://www.keycloak.org/docs/26.8.2/server_admin/index.html), organizations and Google broker sections. |
| Keycloak container and resource guidance | [Containers](https://www.keycloak.org/server/containers); [memory/CPU sizing](https://www.keycloak.org/high-availability/single-cluster/concepts-memory-and-cpu-sizing), rolling guides. |
| Keycloak deployment and recovery | [Database](https://www.keycloak.org/server/db); [reverse proxy](https://www.keycloak.org/server/reverseproxy); [hostname](https://www.keycloak.org/server/hostname); [import/export](https://www.keycloak.org/server/importExport); [HA introduction](https://www.keycloak.org/high-availability/introduction), rolling guides. |
| authentik candidate and licensing | [2026.8.7 release](https://github.com/goauthentik/authentik/releases/tag/version/2026.8.7); [exact-tag license](https://github.com/goauthentik/authentik/blob/version/2026.8.7/LICENSE), including separate enterprise terms. |
| authentik operational constraints | [Multi-tenancy](https://docs.goauthentik.io/sys-mgmt/tenancy/), Enterprise alpha and isolation caveats; [Compose requirements](https://docs.goauthentik.io/install-config/install/docker-compose), rolling guides. |
| ZITADEL candidate and licensing | [4.21.0 release](https://github.com/zitadel/zitadel/releases/tag/v4.21.0); [exact-tag AGPL-3.0 license](https://github.com/zitadel/zitadel/blob/v4.21.0/LICENSE); [licensing FAQ](https://help.zitadel.com/zitadel-licensing-faqs). |
| ZITADEL structure and deployment | [Organizations](https://zitadel.com/docs/guides/manage/console/organizations-overview); [instances](https://zitadel.com/docs/concepts/structure/instance); [production guidance](https://zitadel.com/docs/self-hosting/manage/production), rolling guides. |
| Google identity semantics | [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect): stable subject, Workspace `hd`, consent and client requirements. |
| Existing Sentinel and OpenRig constraints | [Gate 3 research and immutable source references](DRTW-gate3-agent-auth.md), Sentinel source baseline `993a97529a5dc5cabe293d4d5c811209912750ec`. |

The report is sanitized for public documentation. Publication, implementation,
configuration validation, installation and live verification remain separate
evidence states.
