# Authenticated observation gateway

**Unreleased policy change:** this source requires `sentinel.access-policy/2`.
Published Sentinel 0.8.1a0 uses `/1`; prepare the explicit
[issuer-binding migration](identity-qualification.md) before adopting this change.
For that published package, start with the
[version-pinned /1 policy example](https://github.com/OOOffsite/sentinel/blob/1a303810af2bf379afb586fe4fd0e48e778a742d/examples/access-policy.json).

The optional gateway serves Sentinel observation over HTTPS while the existing
receiver stays on loopback. It implements browser OIDC login, explicit user/team
namespace grants, separate producer and reader credentials, and revocation.
It does not proxy OpenRig administration or terminal routes, launch either
service, create identity-provider accounts, or send invitations.

This optional implementation ships in the **published 0.8.1a0 alpha**, with
isolated fake-IdP/backend qualification. See the [release record](release-0.8.1a0.md).
Real Keycloak/Google login, a reviewed certificate/host binding and consumer
adoption require their own deployment evidence. The existing local receiver and
its contracts are unchanged.

## Prepare the owned configuration

Install the optional `remote` dependencies in the selected project environment.
The qualified source uses Authlib 1.9.11, Starlette 0.52.1, HTTPX2 2.18.0 and
Uvicorn 0.55.0. These are optional dependencies; the core stays standard-library
only. Authlib implements OIDC, including signing-key validation, state, nonce,
authorization code exchange and PKCE S256. This application is an OAuth client,
not an identity provider or custom authorization server.

Start from [gateway-config.json](../../examples/gateway-config.json) and
[access-policy.json](../../examples/access-policy.json). The examples contain
placeholders and no usable credentials. Keep their operational copies private,
owned by the service OS account with mode `0600`, on nonsymlink absolute paths.
Supply the actual OIDC client secret through its named environment reference.
No secret belongs in the policy, registry, URL or command arguments.

Each provider has an exact issuer, client ID, authorization endpoint, token
endpoint and JWK endpoint. Register this exact callback with that provider:

```text
https://your-reviewed-sentinel-host/auth/callback/PROVIDER_ID
```

Endpoints must be HTTPS on that issuer's origin and beneath its path. The gateway
does not discover arbitrary issuers from a callback, email, JWT or URL parameter.
It currently qualifies RS256 ID tokens. An issuer requiring another signing
algorithm needs explicit additional qualification. Request only `openid`.
Different organizations have distinct provider IDs and exact realm issuers;
matching subject strings in different providers never merge identities.

The backend URL is fixed to `http://127.0.0.1:PORT`. Place the backend and gateway
under the same trusted OS account/service custody. Untrusted local processes
remain outside this network boundary. Do not publish the backend itself or use
an arbitrary upstream URL.

## Grants and confidential project views

The versioned [access policy](../../contracts/access-policy-v2.schema.json) has:

- An independently persisted `provider_issuers` map binding each provider alias
  to its exact approved HTTPS issuer. It must match the gateway configuration.
- Exact provider/issuer/subject identities; enabled state and session revocation version.
- Direct namespace grants and named teams with explicit namespace grants.
- A separate `daemon_namespaces` grant for daemon-wide evidence.
- Explicit global Sentinel administrators; administrator status alone grants
  no observation or ingestion access. This is an owner administration surface,
  not delegated organization self-service.
- Hashed, expiring and revocable machine credentials.

Issuer spelling and realm path are significant. Startup and policy reload reject
a changed binding, even with a higher policy revision. Changing an alias to a
different realm therefore cannot transfer equal-subject grants. Use a new alias
and deliberate fresh admission for a replacement realm. The original closed
[/1 schema](../../contracts/access-policy.schema.json) remains available for
offline legacy validation; the new runtime refuses automatic migration.

The effective namespace set is direct grants plus the configured teams. IdP
email or group claims do not provision users, teams or grants. Missing, disabled,
expired and revoked access is denied. At least one enabled administrator must
remain. Removing grants applies on the next request; incrementing a user's
`session_version` revokes all their current browser sessions. Restart also signs
out every session: session and login transaction state stay server-side in
bounded memory, and only an opaque Secure/HttpOnly cookie is sent to the browser.
Run a single worker; shared multi-replica session storage is not implemented.
Gateway logout ends the local Sentinel session; it does not end an upstream
identity-provider session or revoke OAuth access tokens.

An operator can inspect effective access and its direct/team sources at
`/auth/admin`. The form applies a complete reviewed policy with an incremented
revision, CSRF validation and optimistic concurrency. Policy updates are written
atomically and logged by revision. Credential hashes are visible only to the
explicit administrators. Distribute credential values through the approved
secret-management mechanism; the gateway never creates or emails identities.

The OpenRig queue stream remains daemon-wide at the pinned exporter. Namespace
routing does not establish confidentiality. Consequently project viewers receive
a separate [project-view contract](../../contracts/project-view.schema.json):

```text
GET /api/v1/namespaces/ID/project-view
```

It includes the declared roster and observations for exact receiver-bound seats.
It excludes unbound nodes, queue logs, native transport/health, global counters
and global cursors. The project viewer at `/view/ID` uses this projection and
shows the excluded domains. The original raw status, snapshot, history,
coverage, intake and event routes require the separate daemon-wide grant;
they are not silently rewritten into a purportedly confidential schema.

Project-configured v3 evidence/hooks and the separately validated v4 task
projection are eligible project reads. Their backend source validation remains
required; a successful gateway request does not establish source completeness,
mission acceptance or a valid owner witness. Namespace enumeration is filtered
for every caller. Registry responses omit private configuration digests.

For project-only callers, `/api/v4/namespaces/ID/tasks` and `task-history`
return the distinct `sentinel.project-task-view/1` and
`sentinel.project-task-history/1` schemas. They select only project roots, tasks
and transitions; rig-wide events and tenures are explicitly excluded. Source
and receipt time, revision, and partial/stale state remain visible. A caller
with the separate daemon grant receives the original full task evidence schema.
Revocation is checked after backend reads before either form is released.

## Producer and reader credentials

Machine access uses independent high-entropy opaque values (at least 32 random
bytes, encoded as unpadded base64url). Store only their SHA-256 verification
hashes in the policy. Each has an ID, expiry and revocation bit. Provision them
through the approved operator secret store; never use an OpenRig daemon token,
browser cookie or Google token.

A producer grant binds exactly one namespace, one immutable exporter instance
and allowed log/metric signals. Before proxying, the gateway validates every
OTLP resource's namespace, service and source instance. The backend remains the
authority for each scope's schema and project/task membership.
Producer credentials cannot read; browser and reader identities cannot ingest.
The compatible destinations are:

```text
POST /namespaces/ID/v1/logs
POST /namespaces/ID/v1/metrics
Authorization: Bearer <private producer value>
```

Reader credentials use explicit namespace/daemon grants and cannot write. These
credentials support the gateway HTTP read API. The separate
[remote MCP server](remote-mcp.md) requires external OAuth access tokens and
does not accept these gateway credentials. Local stdio MCP stays independent.

## Run through existing lifecycle ownership

Only after the project owner has supplied the reviewed bind, certificate,
private key, identity client and backend declaration, the gateway entry is:

```sh
python -m atlas_sentinel.tools.remote_gateway \
  --config /absolute/private/gateway.json \
  --host REVIEWED_BIND --port REVIEWED_PORT \
  --tls-cert /absolute/private/tls-cert.pem \
  --tls-key /absolute/private/tls-key.pem
```

This is a declaration example, not an instruction to start an unapproved
service. Use the project's existing UNH service ownership and recovery controls.
Direct TLS is required by this entry point. Forwarded headers are rejected and
proxy-header interpretation is disabled; an unqualified reverse-proxy setup
cannot bypass the HTTPS or exact Host requirement. Tailscale Serve is not used.

The gateway bounds concurrent requests and streams, per-peer request rate,
header/query/body/response bytes, backend timeouts, stream lifetime and send
time. Streams recheck grants at most one second apart while idle, and before
releasing each new source chunk. Revocation, session expiry, invalid policy,
client disconnect and bounded lifetime close the stream. OIDC and backend
responses are bounded without trusting Content-Length; compressed responses and
redirects are not accepted. Sensitive request paths/query strings are absent
from access logs; provider error bodies and tokens are never returned.

Use explicit expiry/rotation procedures and retain policy backups. Rolling back
the gateway removes remote access while leaving backend journals/configuration
intact. Do not downgrade onto a publicly exposed unauthenticated receiver.

## Qualification

`tests/test_remote_gateway.py` uses signed RSA fake-IdP responses and an isolated
HTTPX backend. It covers successful PKCE login; wrong issuer/audience/nonce,
expiry, state substitution/replay and unadmitted subject; direct/team grants;
producer/read role separation, namespace and source-instance substitution;
CSRF, session logout/revocation, policy updates; malformed policy fail-closed;
Host/Origin/forwarded-header rejection; excluded global/unbound evidence; and
open-stream revocation with upstream closure. No real accounts or services are
used by these tests. Real IdP/TLS/multi-device performance remain deployment
acceptance, not inferred from these fixtures.

Primary implementation references:

- [Authlib Starlette OIDC](https://docs.authlib.org/en/latest/client/starlette.html)
- [Starlette middleware](https://www.starlette.io/middleware/)
- [HTTPX async streaming](https://www.python-httpx.org/async/)
- [OAuth security BCP](https://www.rfc-editor.org/rfc/rfc9700.html)
