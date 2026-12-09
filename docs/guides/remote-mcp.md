# OAuth remote MCP observations

This optional listener ships in the **published 0.8.1a0 alpha**. See the
[release verification record](release-0.8.1a0.md) for package evidence. Actual
issuer, client and consumer deployment still require their own qualification.

This source adds an **unreleased** `sentinel.access-policy/2` requirement; prepare
the [issuer-binding migration](identity-qualification.md) before upgrading.

The optional remote server uses the official Python MCP 2.3 SDK as an OAuth
resource server. The external approved issuer handles client authorization,
token issuance and revocation. Sentinel provides no authorization endpoint,
token endpoint, dynamic client registration, identity provisioning or login
page on this listener. Existing local stdio MCP remains available independently.

Install the `remote` and `mcp` extras together in the owned environment. The
qualified source uses MCP 2.3.0, Authlib 1.9.11, HTTPX2 2.18.0, Starlette 0.52.1
and Uvicorn 0.55.0. Authlib and MCP both select HTTPX2 when installed; the gateway
and MCP transports explicitly use that same library.

## Configure the external issuer

Start from [remote-mcp-config.json](../../examples/remote-mcp-config.json) and a
private [gateway configuration](../../examples/gateway-config.json). This
separate listener reuses only the fixed loopback backend, transport limits,
provider identities and access-policy path. It does not require the browser
OIDC client secret. Set the gateway public origin to this listener's reviewed
HTTPS origin; the exact OAuth resource is that origin plus `/mcp`.

The MCP configuration selects one existing provider ID and an explicit RFC 7662
introspection endpoint beneath that provider's exact HTTPS issuer. Supply the
separate resource-server client's secret through its named environment reference.
Operational configuration and TLS keys must be owned by the service account,
mode `0600`, at absolute nonsymlink paths. Examples contain placeholders only.

The approved issuer must issue an access token specifically for this resource
with scope `sentinel.read`, and its introspection response must contain:

- `active: true`, `token_type: Bearer`, integer unexpired `exp` and no future `nbf`.
- `iss` exactly equal to the configured issuer, including its path.
- `aud` exactly equal to the full resource URL, or a one-element array containing
  that URL. Additional audiences, browser client ID tokens and opaque gateway
  reader/producer credentials are refused.
- A nonempty `sub` and `client_id`, and the required scope in the `scope` string.

Missing claims fail closed. Configure the reviewed issuer's resource/audience
and introspection claim mappings before deploying; issuer software defaults are
not assumed compatible. Clients must use that issuer's approved OAuth flow and
request the exact resource and scope. Sentinel never accepts tokens discovered
from an arbitrary caller-supplied issuer, JWK URL or introspection URL.

Introspection uses maintained HTTPX2 transport, fixed HTTPS, HTTP Basic resource
client authentication, no redirects, no environment proxy, bounded response size
and request timeouts. No introspection results or raw tokens are persisted or
cached. Client tokens are sent only to the admitted issuer, never to the backend.

## Read scope and revocation

The exact `(provider alias, issuer, subject)` must already be enabled in the shared
access policy. Its persisted `provider_issuers` map must independently match the
configured issuer bindings. Startup, policy reload and authorization before
releasing a pending result refuse changed bindings; a higher revision does not
authorize alias reassignment. Direct grants and team membership determine
namespaces. Issuer email,
group or administrator claims do not provision access. The MCP surface exposes
only these tools, all annotated read-only:

| Tool | Returned observation |
|---|---|
| `sentinel_namespaces` | Filtered namespace names and project IDs |
| `sentinel_project_view` | Declared roster and exact receiver-bound seats |
| `sentinel_evidence` | Independently configured project evidence |
| `sentinel_hooks` | Project-local captured hook evidence |
| `sentinel_tasks` | Project roots, tasks and transitions |
| `sentinel_task_history` | Bounded revisions of that project task projection |
| `sentinel_recovery` | Current project-bound retained recovery receipts; no service health/control claim |

Even subjects with a daemon grant receive project projections through MCP. Rig
events/tenures, raw queue logs, metrics, unbound nodes, native transport and
health are excluded. The new [task view](../../contracts/project-task-view.schema.json)
and [task history](../../contracts/project-task-history.schema.json) schemas
retain receipt/source times, scope/revision, partial/stale state and explicit
excluded domains. Missing source evidence never establishes live activity or
mission acceptance.

The SDK verifies each HTTP request. Every tool introspects and reloads grants
before reading and again after the asynchronous backend read. Revoking the
issuer token, disabling its admitted subject, or removing the required grant
therefore blocks the pending result. Browser `session_version` controls browser
sessions only; revoke OAuth access through the issuer or local subject/grants.
The server uses stateless JSON Streamable HTTP, with no persistent MCP session or
SSE subscription to survive revocation. History limits are 1–100 rows per call.

## Owned lifecycle declaration

The SDK publishes protected-resource metadata at
`/.well-known/oauth-protected-resource/mcp` and returns standards-based
`WWW-Authenticate` challenges. This metadata contains only the configured
resource, external issuer and required scope.

The explicit entry point for the reviewed lifecycle owner is:

```sh
sentinel-remote-mcp \
  --gateway-config /absolute/private/mcp-gateway.json \
  --oauth-config /absolute/private/mcp-oauth.json \
  --host REVIEWED_BIND --port REVIEWED_PORT \
  --tls-cert /absolute/private/tls-cert.pem \
  --tls-key /absolute/private/tls-key.pem
```

Direct TLS, exact Host/Origin, one worker and the configured fixed loopback
backend are required. Cookies, forwarded headers, compressed request bodies,
query parameters and oversized requests are rejected. Concurrent requests,
per-peer rate, body/response size and full request duration are bounded. Tool
backend work is deadline-bound and canceled when its request budget expires. Access
logs are disabled; denial audit records contain only safe action/status labels.
Use existing project/UNH service ownership; this command example does not launch
a service or change the receiver. A separate MCP origin/port avoids listener
ownership conflicts with the optional browser gateway.

## Qualification and deployment boundary

`tests/test_remote_mcp.py` drives the actual SDK JSON-RPC endpoint with a fake
external issuer and fixed backend. It verifies metadata, challenges, initialize,
tool discovery/calls, issuer/audience/expiry/scope checks, malformed/oversized
issuer responses, namespace substitution, safe audit, role separation and
revocation between backend read and response. The task fixtures deliberately
include a foreign rig event marker and prove it is absent from project results.

These tests use no real account, secret or public listener. Deployment still
needs the actual approved issuer's audience/introspection configuration, a
reviewed certificate/bind, and client interoperability evidence. Source
qualification does not imply that those operational steps occurred.

References: [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization),
[Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html),
[RFC 9728](https://www.rfc-editor.org/rfc/rfc9728.html).
