# Google sign-in and local recovery preparation

Reviewed **2026-12-02**. The selected initial policy is **Google sign-in with a
protected local recovery administrator**, within the
[separate realm per organization](../design/identity-service.md#organization-model)
design. This guide prepares configuration and acceptance checks. No Google
client, realm, account, invitation or live service is created by these files.

## Prepare the Google OAuth application

Reuse an appropriate existing Google Cloud project when its ownership and
consent configuration fit this shared identity service. Record the project ID
and responsible operator privately. A CLI's active account or default project
does not prove that a suitable OAuth client exists or that it may be repurposed.
Keep existing applications' clients and consent settings intact.

| Google Auth Platform setting | Initial preparation |
| --- | --- |
| Client type | Web application; a distinct Google broker client for each organization realm and environment |
| Audience | External, to permit both admitted Workspace users and personal Google accounts |
| Publishing state | Review Testing/production and applicable consent/brand requirements against Google's current policy before activation |
| Authorized redirect URI | Exact URI displayed by that realm's Google provider, normally `https://identity.example.net/realms/org-example/broker/google/endpoint` |
| Scopes | Basic identity only: `openid email profile`; verify the actual broker request before release |
| Client secret | An approved secret-manager reference; no secret values in Git, command arguments or screenshots |
| App name, support contact and authorized domains | Reviewed operator-owned branding/contact/domain values; deployment-specific details stay private |

The callback example assumes the provider alias `google`. Record the actual
alias and copy the exact HTTPS callback from the configured realm; changing a
realm or alias changes the callback. Do not use a wildcard callback or the
Sentinel application's own callback in place of the broker callback. Sentinel
is an OIDC client of the realm; Keycloak is the client of Google.

Google's External audience makes authentication possible for external accounts;
it does not admit them to a customer organization. Google's current guidance
also describes a basic-identity-scope exception to the Testing user allowlist.
Treat neither Testing status nor its test-user list as the application's access
control. Workspace administrators can separately restrict application access.
The `hd` request parameter is a hint; email suffixes do not establish membership.

Basic OIDC sign-in does not require directory, Drive or Gmail permissions, a
service-account key or domain-wide delegation. No managed identity subscription,
compute resource or billing attachment is proposed for this setup. Future paid
services require their own cost and deployment decision.

## Prepare realm admission and linking

Configure the built-in Google broker in each organization's realm, keeping
client secrets and callback registrations separate. Preserve the server-owned
tenant-to-issuer/client/namespace mapping. A Google identity becomes a distinct
realm identity; the application still uses `(realm issuer, subject)` and its
explicit direct/team grants.

For this pilot, prepare controlled enrollment: disable public self-registration,
refuse unknown broker users until their enrollment is approved, and require
explicit admission before granting application access. Review the
broker's **First Login Flow** independently. The default broker flow can create
a new realm user even when ordinary realm registration is disabled. Configure
and test refusal of unknown broker users; do not claim closed enrollment from
the registration switch alone. A flow that merely
creates an unprivileged account must not be described as closed enrollment.
Sending enrollment or account-linking messages requires the
operator's separate invitation approval.

Do not silently link accounts by matching email. Use Keycloak's supported
proof-of-control linking flow or a reviewed administrator binding to a verified
upstream subject. Qualify the chosen enrollment/linking flow against the pinned
Keycloak version before enabling it. Use built-in flow mechanisms; a custom
authenticator has not been justified. A failed or unavailable broker must not
turn into anonymous access or grant recovery-account privileges.

## Protect local recovery

Keep a durable local recovery administrator for the first organization's realm,
with realm-scoped administration, MFA and an independent recovery factor or
procedure. Keep it separate from ordinary application users and Google-linked
accounts. Platform administration in the restricted `master` realm remains a
distinct operator responsibility; customer recovery administrators must not
acquire platform-wide roles.

Store recovery credentials and instructions so an authorized operator can
retrieve them during a Google or Keycloak outage. Avoid making their only
retrieval path depend on the same unavailable login service. Protect and audit
their use; this preparation does not generate, print or distribute credentials.

Preserve a tested local login path on the restricted operator route. A default
Google redirect must not trap the recovery administrator in a Google login loop.
Require administrative MFA locally; a successful Google login alone does not
establish the assurance required for administration. Remove the temporary
bootstrap account only after the durable local recovery path is verified.

## Verify before onboarding people

| Case | Required evidence |
| --- | --- |
| Intended Workspace and external Google user | Actual login to the intended realm; only explicit namespace grants take effect |
| Unapproved Google user | Admission refused, no new broker account or application/namespace access; prove the first-login flow meets this target |
| Same email in another realm or existing local account | No cross-realm access or silent account linking |
| Callback, issuer or login-state tampering | Exact callback and transaction-bound issuer validation; expired/reused state denied |
| Google unavailable | Ordinary login fails clearly; protected local administrative recovery succeeds without Google |
| Removal and logout | Application sessions, cached grants and streams lose access within the defined revocation interval |
| Bootstrap cleanup | Temporary administrator removed; durable recovery verified; bootstrap secret mounts absent |

Start with synthetic accounts and isolated fixtures. Real collaborator
invitations remain a separate action. Host capacity, DNS/TLS, image/runtime
qualification and backup restoration remain prerequisites in the
[deployment guide](identity-deployment.md); choosing Google sign-in does not
complete them or implement Sentinel's authentication layer.

## Sources

- [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect)
- [Google OAuth application state and audience](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview)
- [Keycloak 26.8.2 administration and identity brokering](https://www.keycloak.org/docs/26.8.2/server_admin/index.html)
- [Keycloak local bootstrap and recovery](https://www.keycloak.org/server/bootstrap-admin-recovery)

Context7 returned Keycloak 26.8.1 as its nearest indexed snapshot for 26.8.2.
These instructions need exact-version runtime qualification; the Google source
is rolling documentation reviewed on the date above.
