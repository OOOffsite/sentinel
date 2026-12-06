# Exporter credentials and offline transitions

The credential wrapper supplies separate source and destination bearer credentials
to the unchanged exporter pinned at `1beecce96befec880a93f60b11d83b44d7347620`.
It verifies the module SHA-256 before importing it. Node.js 22/24 is required.
Secrets live in environment references or private owned files, never in an
endpoint, checkpoint, argument or telemetry record.

## Credential transport

Create an operator-owned mode-0600 JSON file using this shape. The environment
names below are references; this file contains no secret values.

```json
{
  "schema_version": "sentinel.exporter-credentials/1",
  "namespace": "project-a",
  "source": {
    "origin": "http://127.0.0.1:7433",
    "credential": {"token_env": "OPENRIG_COLLECTOR_TOKEN"}
  },
  "destination": {
    "logs_url": "https://sentinel.example/namespaces/project-a/v1/logs",
    "credential": {"token_env": "SENTINEL_PRODUCER_TOKEN"}
  }
}
```

Either source or destination can be omitted. A credential may instead name one
absolute `token_file` with mode 0600 and no symlink or hardlink. Remote transport
requires HTTPS. The namespace, source origin and complete destination URL must
match the normalized exporter invocation. Source credentials are attached only to
GET requests below that exact origin's `/api/`; destination credentials only to
POST requests for the exact derived OTLP signal URLs. Redirects are not followed
by the pinned sender. Requests elsewhere receive no credentials.

Invoke the normal native wrapper through the credential entry point:

```bash
node exporter/credential-transport.mjs --credentials /private/credentials.json -- \
  --upstream /opt/openrig-telemetry/telemetry-otlp.mjs \
  --evidence-config /private/native-evidence.json \
  --source http://127.0.0.1:7433 \
  --endpoint https://sentinel.example/namespaces/project-a/v1/logs \
  --checkpoint /private/exporter.json --namespace project-a \
  --signals logs,metrics --rig immutable-rig-id
```

Use credentials issued through the source and destination owners' existing
controls. An OpenRig administrator bearer is not a Sentinel viewer credential.
The wrapper changes only this process's Node HTTP bindings, restores them on
exit, and does not modify the upstream module or its config hash. The receiver
must independently enforce the credential's namespace, source and operations.
Authentication does not make daemon-wide queue records project-confidential.

## Recoverable offline checkpoint changes

Stop the exporter through its service owner's existing controls. Preserve its
checkpoint, journal and configuration together. Do not point a resumed checkpoint
at an empty journal and claim that the earlier history moved with it.

The transition helper writes an exclusive private operation directory containing
the original bytes, candidate bytes and a reviewable plan. Commit publishes a
**new checkpoint path**, never replaces the original, and is repeatable after a
completed commit. It refuses changed inputs, existing unrelated destinations,
symlinks, public files and undrained pending delivery. No helper starts a service.

Two modes have different meanings:

| Mode | Preserved state | Required receiver transition |
| --- | --- | --- |
| `endpoint` | Instance ID, HMAC salt, cursor, metric baselines, queue/seat state and failure ledger | Preserve the same namespace journal and source identity; only destination URL changes |
| `new-epoch` | Original checkpoint remains available; candidate uses a new instance/salt and fresh cursor | Explicit new receiver source epoch or new journal; preserve old history separately |

Changing namespace, source, rig, task filter, signals or pseudonymization cannot
reuse the old cursor through `endpoint` mode. A new epoch deliberately exposes a
discontinuity; it does not fabricate continuity between different scopes.

The private request has `old_options`, `new_options`, `operation_directory` and
`mode`. Options use the pinned exporter's public `normalizeConfig` names such as
`sourceUrl`, `endpointUrl`, `checkpointPath`, `namespace`, `signals` and `rigs`.
Both checkpoint paths and the operation directory must be canonical absolute
paths. Destination/operation parents must already exist.

```bash
node exporter/checkpoint-migration.mjs prepare /opt/openrig-telemetry/telemetry-otlp.mjs \
  /private/transition-request.json --stopped-writers
# Review plan.json, original/candidate hashes and receiver/history custody.
node exporter/checkpoint-migration.mjs commit /opt/openrig-telemetry/telemetry-otlp.mjs \
  /private/transition-operation --stopped-writers --receiver-history-ready
```

The flags record operator preconditions; they do not independently prove that a
foreign exporter stopped or a receiver migrated. The owner must verify those
facts before applying the operation. Rollback selects the preserved original
checkpoint and its matching old journal/configuration through the owner route;
do not roll a newly advancing source backward without reconciling its writes.

## Exact-target diagnostics

`python -m atlas_sentinel.tools.openrig_diagnostics --source ORIGIN` inspects one
explicit endpoint. Without `--source`, it uses `OPENRIG_URL`; with neither it
refuses. It never invokes the upstream `doctor` target-resolution path. A
`--token-env NAME` reference can authenticate its bounded metadata reads.

The JSON result lists each check. WARN/SKIP means incomplete, never passed.
Endpoint response, reviewed source version and finite-envelope availability are
distinct checks; none establishes active fleet work or task acceptance. This
companion mitigates the reviewed 0.7.21 doctor ambiguity without modifying the
installed OpenRig CLI. Newer OpenRig versions require separate qualification.

## Qualification

Isolated Node 24 fixtures exercise the exact pinned exporter's transport and
checkpoint reader/writer. They cover separate source/destination credentials,
unrelated-request exclusion, invalid bindings, preserved state, source-scope
changes, conflict refusal and repeatable commit. Live credential issuance,
producer adoption and owner-approved journal transitions remain separate.
