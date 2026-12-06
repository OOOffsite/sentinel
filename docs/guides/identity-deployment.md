# Identity deployment preparation

**Staged only. Nothing here has been built, pulled, deployed, or tested against a
running identity service.** This is a manual, single-host Keycloak and PostgreSQL
deployment for an existing HTTPS reverse proxy. It creates no cloud resources,
proxy, certificate, application integration, subscription, or billing system.
Resource and disk qualification remain prerequisites; configured limits are not
capacity evidence.

Read the [identity architecture](../design/identity-service.md) and
[provider comparison](../research/DRTW-self-hosted-identity.md) for the design
decision and application boundaries. These deployment files are source tooling;
installing the Sentinel Python package does not install or start this service.

## Deployment files

Use the source checkout's `deployments/identity/` directory, or download these
files into one reviewed directory, preserving the names:

- [Main Compose configuration](../../deployments/identity/compose.json) and
  [first-initialization overlay](../../deployments/identity/compose.bootstrap.json).
- [Optimized container build recipe](../../deployments/identity/Containerfile).
- [Keycloak entrypoint](../../deployments/identity/entrypoint.sh),
  [readiness check](../../deployments/identity/healthcheck.sh) and
  [database initialization](../../deployments/identity/postgres-init.sh).
- [Nonsecret configuration template](../../deployments/identity/.env.example).
- [Offline validator](../../deployments/identity/validate.py) and
  [boundary tests](../../deployments/identity/test_validate.py).

Keycloak handles identity, authentication, MFA and sessions. The initial policy
uses Google sign-in with protected local administrative recovery. Each application must independently validate issuer, audience,
signature, expiry and applicable authorization. Organizations and memberships can
be identity inputs; subscription plans and entitlement enforcement belong in an
application/service contract. This scaffold does not make Sentinel multi-user or
change OpenRig's authentication or telemetry boundaries.

## Topology and containment

![Identity and application boundaries.](../../site/assets/diagrams/identity-service-boundaries.svg)

The browser uses HTTPS to the existing proxy. The proxy forwards to Keycloak's
loopback-published port 8080; Keycloak reaches PostgreSQL over an internal Docker
network. Optional Google brokering uses outbound HTTPS. Management port 9000 is
used inside the container for readiness and is not published.

- The only host port is `127.0.0.1:<reviewed-port>:8080`. PostgreSQL and management
  port 9000 have no published ports. The database is on an internal network.
- Keycloak runs as UID 1000 with dropped capabilities. The optimized official
  container includes only the runtime wrapper and a Bash health check; there is
  no custom authentication code or additional provider.
- Keycloak is capped at 2 GiB/2 CPUs and PostgreSQL at 512 MiB/1 CPU. These are
  initial guardrails for qualification, not a sizing or concurrency guarantee.
  JSON logs rotate at 20 MiB × 5 per container; database growth needs separate
  monitoring, backup retention and free-space reserves.
- Both services have `pull_policy: never` and `restart: "no"`. Images must already
  be staged, and a restart/recovery policy must be reviewed after qualification.
- A dedicated named volume stores PostgreSQL data. Treat it and backups as
  sensitive: they contain identities, password hashes, client secrets and keys.

The Compose files use JSON, a supported Compose/YAML representation, so the
checked-in structure can also be tested with Python's standard library.

## Qualify the host and ingress first

Use an existing reviewed host and ingress. Before activation, confirm sufficient
RAM without sustained swapping, disk headroom for image layers and database
growth, backup/restore storage, container UID mapping, an unused loopback port,
DNS ownership and a valid certificate. Check the Docker target/context before
running a command; a local CLI can point at a different host. No port in this
scaffold is reserved, and no capacity claim follows from an unbound port.

The existing proxy must:

1. Terminate HTTPS for exactly the selected identity hostname, redirect/reject
   plain HTTP, and overwrite `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto` and
   `X-Forwarded-Port` with reviewed values. Sanitize the client-address chain;
   do not forward arbitrary client-supplied proxy headers.
2. Forward only to the configured loopback application port. Set a small,
   reviewed exact proxy-peer allowlist in `TRUSTED_PROXY_CIDRS`. Docker NAT can
   make the source seen by Keycloak a bridge gateway rather than `127.0.0.1`.
   Verify the actual peer; do not assume it from the host's proxy configuration.
   Recheck it after Docker network recreation. The preflight accepts exact /32
   or /128 peers, never broad trusted subnets.
3. Publicly expose only required identity paths, normally `/realms/`,
   `/resources/`, and `/.well-known/`, with appropriate exact prefix matching.
   Restrict exact `/realms/master` and `/realms/master/` descendants to the
   operator route before the general `/realms/` allowlist.
   Keep `/admin/` on a separately controlled operator route, and deny public
   `/health`, `/metrics` and other management paths. Do not proxy port 9000.
   Test routing and assets before application onboarding. An admin hostname
   setting alone is **not** an access restriction on admin APIs or the console.
4. Protect the operator route with the existing private access control and
   require MFA for durable administrators. Never treat the public login route
   or a network namespace as authorization.

HTTP exists only on the same host's protected loopback hop. A future proxy on a
different host requires a reviewed private route and TLS to Keycloak; this
configuration is not that deployment. No Tailscale Serve setup is included.

## Prepare images and external files

Review [Keycloak 26.8.2](https://www.keycloak.org/2026/11/keycloak-2682-released)
and current image/JVM security advisories before selecting manifests. The
version was checked against upstream on 2026-12-02; the documentation index did
not have an exact 26.8.2 snapshot and returned current docs. Exact image
availability, signatures, architecture, software contents and advisories remain
operator checks. No digest has been invented or preselected.

Copy the scaffold to an approved stack directory such as `/opt/identity`, and
copy `.env.example` to a protected external configuration path such as
`/etc/identity/identity.env`. Do not put credentials in the dotenv file, source
it as a shell script, commit it, or place secret files inside the checkout.
Use literal unquoted dotenv values without whitespace or `#`, including file
paths. This restricted subset prevents Compose comment/interpolation semantics
from changing the value that preflight checked.

| Setting | Required value |
| --- | --- |
| `KEYCLOAK_BASE_IMAGE` | `quay.io/keycloak/keycloak:26.8.2@sha256:<reviewed-64-hex-manifest>` |
| `KEYCLOAK_IMAGE` | Built optimized image's immutable local `sha256:<image-id>`, or reviewed registry reference with `@sha256:<digest>` |
| `POSTGRES_IMAGE` | Official `postgres:17.<reviewed-patch>-bookworm@sha256:<digest>` (or `docker.io/library/` prefix) |
| `KEYCLOAK_HOSTNAME` | Approved real HTTPS DNS origin, without a path or trailing slash |
| `KEYCLOAK_HTTP_PORT` | Reviewed unused unprivileged host port |
| `TRUSTED_PROXY_CIDRS` | Verified exact proxy peers, comma separated |
| `POSTGRES_UID` | Verified non-root numeric postgres UID from that exact image |

Manually stage the reviewed official images through the existing image process.
Build the optimized image using the supplied `Containerfile` and the reviewed
`KEYCLOAK_BASE_IMAGE` build argument. Record the resulting image ID/digest and
base-to-output provenance, then set `KEYCLOAK_IMAGE`. Never substitute the
unoptimized upstream image. The build performs `kc.sh build` with PostgreSQL,
health and metrics enabled. No secrets are build arguments. No pull/build is
performed by the preflight or by this work. Base-version changes require a
reviewed validator update and a new optimized image.

Use the host's existing secret manager and scoped workload identity (for example
an OpenBao AppRole) to render the following files. Do not place secret-manager
root tokens or AppRole secrets into these containers. Use fresh, distinct,
high-entropy passwords of at least 32 bytes. Text files may have one trailing
newline; embedded newlines, carriage returns and NULs are rejected.

| File setting | Owner / mode | Lifetime |
| --- | --- | --- |
| `POSTGRES_ADMIN_PASSWORD_FILE` | Verified PostgreSQL UID, 0400 or 0600 | Database runtime |
| `KEYCLOAK_DB_PASSWORD_FILE` | UID 1000, 0400 or 0600 | Keycloak runtime |
| `POSTGRES_APP_INIT_PASSWORD_FILE` | PostgreSQL UID, 0400 or 0600 | First database initialization only; exact copy of app password |
| `BOOTSTRAP_ADMIN_USERNAME_FILE` | UID 1000, 0400 or 0600 | First administrator initialization only |
| `BOOTSTRAP_ADMIN_PASSWORD_FILE` | UID 1000, 0400 or 0600 | First administrator initialization only |

Compose local file secrets are bind mounts. Their declared secret UID/mode do
not repair host-file permissions; the non-root container must actually be able
to read the mounted inode. This scaffold uses separately owned app-password
copies at bootstrap rather than widening file permissions. Protect parent
directories; qualify Docker rootless/user-namespace mapping separately. The
offline check assumes ordinary numeric UID mapping. Run it with authorized read
access to the files; do not loosen permissions just to run validation.

The PostgreSQL init script creates a separate `keycloak` login that owns only the
application database, without superuser privileges. It runs **only on an empty
volume**. The Keycloak wrapper loads file contents into supported `KCRAW_`
process variables, preserving literal `$` characters. File credentials are not
printed or passed in command arguments. Privileged host/container administrators
can still access process memory/environment; mounted files are not encryption.

## Offline verification

From `deployments/identity/` in the source checkout, without Docker or a running service:

```sh
python3 -B -m unittest -v test_validate.py
python3 -B validate.py --check-template
bash -n entrypoint.sh healthcheck.sh postgres-init.sh
```

With fully prepared external configuration and secret files:

```sh
python3 -B validate.py --env-file /etc/identity/identity.env --bootstrap
```

This validates structure, literal configuration, digest format, file ownership,
permissions and bootstrap password consistency. It cannot establish image
provenance, actual container readability, host capacity, DNS/TLS, ingress peer
identity, restored data correctness, live readiness or application acceptance.

Compose shell variables override `--env-file`. Use this same clean-interpolation
wrapper for both review and any later manual activation; do not source the
dotenv file or bypass this boundary with inherited `KEYCLOAK_*` values:

```sh
identity_compose() (
  unset KEYCLOAK_BASE_IMAGE KEYCLOAK_IMAGE POSTGRES_IMAGE
  unset KEYCLOAK_HOSTNAME KEYCLOAK_HTTP_PORT TRUSTED_PROXY_CIDRS POSTGRES_UID
  unset POSTGRES_ADMIN_PASSWORD_FILE KEYCLOAK_DB_PASSWORD_FILE
  unset POSTGRES_APP_INIT_PASSWORD_FILE BOOTSTRAP_ADMIN_USERNAME_FILE BOOTSTRAP_ADMIN_PASSWORD_FILE
  unset COMPOSE_FILE COMPOSE_PROJECT_NAME COMPOSE_PROFILES COMPOSE_ENV_FILES
  docker compose --project-name identity-service --project-directory /opt/identity \
    --env-file /etc/identity/identity.env -f /opt/identity/compose.json "$@"
)

# Parse and merge only; this does not create containers.
identity_compose -f /opt/identity/compose.bootstrap.json config --quiet
```

Confirm the resolved nonsecret image/host/port values match the reviewed file in
a protected operator session. Do not change environment files or secret inodes
between review and activation. A successful `config` is syntax/merge evidence,
not service readiness.

## Manual first activation and cleanup

Only after host, ingress, image, secrets and backup preparation have been
reviewed, an authorized operator can run:

```sh
identity_compose -f /opt/identity/compose.bootstrap.json up -d --pull never --no-build
identity_compose -f /opt/identity/compose.bootstrap.json ps
```

Wait for actual `/health/ready` success from the internal container health check;
a listener or running process is insufficient. The Bash probe checks the HTTP
status on management port 9000 without installing curl. Metrics were enabled at
build time so readiness can include database health. Verify HTTPS issuer and
discovery URLs, browser login, MFA, logout, public-route denial for admin and
management, proxy-header spoof rejection and denied direct network access. A
real application must test code flow with PKCE and reject wrong issuer/audience.

Create and verify a durable MFA-protected operator account through the protected
admin route. Delete the temporary bootstrap administrator after verifying that
durable access works. Remove the bootstrap overlay from the deployment and
recreate containers using the normal file:

```sh
python3 -B /opt/identity/validate.py --env-file /etc/identity/identity.env
identity_compose up -d --pull never --no-build --force-recreate
```

Verify the main configuration has no bootstrap mounts/variables, then remove the
three bootstrap-only rendered files through the existing secret lifecycle.
Removing an environment variable alone does not delete an administrator from
the database. Keep an audited recovery procedure and tested backup. Review any
automatic restart policy as a separate operational change after qualification.

If first database initialization fails partway, do not keep retrying blindly:
the official PostgreSQL image skips init scripts on a nonempty volume. Inspect
the failure privately and recover from a known backup, or explicitly approve
reinitializing a confirmed disposable empty-pilot volume. Never infer that a
volume is disposable from its name or run `down --volumes` as cleanup.

## Reuse, Google and organizations

The selected model is **one realm per organization** on this shared deployment.
Create a separate OIDC client for each application and environment within each
realm. Use exact redirect URIs and origins, authorization-code flow with PKCE,
and short-lived tokens. Keep master-realm operator administration separate from
app users. No client, realm, consent or Google project is auto-created here.

For each approved organization, record its immutable application tenant ID,
stable realm name and exact issuer, such as
`https://identity.example.net/realms/org-example`. The `KEYCLOAK_HOSTNAME`
setting remains the shared HTTPS origin without `/realms/...`; applications
use the complete realm issuer. Configure users, groups, MFA/recovery policy,
clients and broker credentials within that realm. Reuse a reviewed configuration
baseline without sharing signing keys or client secrets between organizations.

Applications must resolve the tenant through a server-owned issuer/client
allowlist and bind that choice to the login transaction and session. They must
reject another realm's token even when its subject, email, client name or key ID
matches. Namespace grants remain application policy. See the
[realm boundary design](../design/identity-service.md#organization-model) for
discovery, cache, organization-switching and verification requirements.

Two test realms must demonstrate cross-realm denial and independent policy/key
changes before adding a second customer. A valid realm export or running
container does not qualify the application boundary. Separate realms still
share the database, host and infrastructure administrators.

The selected initial policy uses Keycloak's supported Google identity broker
and a protected local recovery administrator. Follow the
[Google sign-in preparation guide](identity-google-login.md) for OAuth audience,
client settings, first-login admission, account linking and recovery checks.
Use the exact broker redirect URI shown
for each configured realm on the public hostname, protect the upstream client secret with
the existing secret system, and test callback/logout flows. Treat first-login
account linking, verified-email trust and accepted domains as policy decisions;
do not silently link accounts by matching email. The local recovery path must
work during a Google outage, and application authorization remains required.

## Backup, rollback and an HA path

Back up PostgreSQL through the established encrypted backup mechanism; record
the exact Keycloak/PG image digests and nonsecret configuration with the backup.
Test restore into an isolated target before relying on it. Define RPO/RTO and
retention explicitly. Realm exports alone are not a complete database backup.
Rotating a password file alone does not rotate the database role's password;
coordinate secret and database changes, verify and then retire the old secret.

For a failed activation, stop the new stack using the same reviewed Compose
context, preserve the volume and evidence, and restore the previous ingress
configuration. For an upgrade, preserve a pre-upgrade database backup; do not
point an older Keycloak image at a possibly migrated database. Restore a
compatible database plus the recorded image/configuration when rollback is
required, and account for any writes since the backup.

This deployment has **one Keycloak process, one database and one host**: it is
not HA. A future HA deployment needs multiple failure domains, multiple
Keycloak nodes with supported clustered cache/discovery and private cluster
ports, load-balancer health checks, highly available PostgreSQL with a writer
endpoint, TLS between hosts, durable backup/PITR, and measured failover. It
must also preserve issuer/signing/session consistency and review rolling-update
compatibility. Additional containers on this same host do not establish HA.
No cluster transport ports, remote DB exposure or paid infrastructure are
provisioned by this scaffold.

## Sources

- [Keycloak production containers](https://www.keycloak.org/server/containers)
- [Server configuration and literal secret values](https://www.keycloak.org/server/configuration)
- [Reverse proxy and public-path guidance](https://www.keycloak.org/server/reverseproxy)
- [Hostname configuration](https://www.keycloak.org/server/hostname)
- [Database configuration](https://www.keycloak.org/server/db)
- [Health checks](https://www.keycloak.org/observability/health)
- [Bootstrap administrator and recovery](https://www.keycloak.org/server/bootstrap-admin-recovery)
- [Keycloak administration / identity brokering](https://www.keycloak.org/docs/latest/server_admin/)
- [PostgreSQL official container](https://hub.docker.com/_/postgres)
- [Compose secrets and file-mount limitations](https://docs.docker.com/reference/compose-file/services/#secrets)
- [Compose environment precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Keycloak high availability](https://www.keycloak.org/high-availability/introduction)
