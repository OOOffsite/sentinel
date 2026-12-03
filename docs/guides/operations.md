# Operations

Keep one receiver and one exporter per isolated journal/namespace. Preserve configuration, journal, and checkpoint across normal restarts. Actual telemetry requires separately installed OpenRig and Node.js 22/24.

## Verify the integration

The reviewed exporter pin is `1beecce96befec880a93f60b11d83b44d7347620`. OpenRig documentation was reviewed at 0.7.21; inspect the installed CLI and test this exact pairing before production. Neither a listening port nor a recent receipt proves source health.

Identify the verified daemon HTTP URL and immutable materialized rig ID. Do not infer IDs from names or roster positions. Queue telemetry can remain daemon-wide with `--rig`; dedicated daemons may be necessary for strict project isolation.

## Run the receiver

Resolve these inputs in Bash. Use a new namespace/journal only when intentionally starting a new history; ordinary restarts reuse the existing values.

```bash
read -r -p 'Runtime directory: ' RUN_DIR
read -r -p 'Monitor port: ' PORT
read -r -p 'Exporter namespace: ' NAMESPACE
sentinel-openrig serve --config "$RUN_DIR/sentinel/config.json" \
  --db "$RUN_DIR/sentinel/observations.sqlite" --port "$PORT"
```

Use a dedicated managed foreground terminal. Never add a competing reader to an unmanaged terminal device. Use application logs, structured telemetry, process metadata, and file growth as separate signals.

## Attach the pinned exporter

Review upstream source and license before cloning. In a separate authorized Bash shell, resolve the same `RUN_DIR`, `PORT`, and `NAMESPACE`, then:

```bash
read -r -p 'Verified daemon HTTP source URL: ' SOURCE
read -r -p 'Immutable materialized rig ID: ' RIG_ID
git clone https://github.com/smota/openrig-telemetry.git "$RUN_DIR/sentinel/exporter"
git -C "$RUN_DIR/sentinel/exporter" checkout --detach 1beecce96befec880a93f60b11d83b44d7347620
node "$RUN_DIR/sentinel/exporter/telemetry-otlp.mjs" --help
node "$RUN_DIR/sentinel/exporter/telemetry-otlp.mjs" \
  --source "$SOURCE" --rig "$RIG_ID" \
  --endpoint "http://127.0.0.1:$PORT/v1/logs" \
  --namespace "$NAMESPACE" --checkpoint "$RUN_DIR/sentinel/checkpoint.json" \
  --signals logs,metrics --start latest --pseudonymize-seats \
  --poll-ms 2000 --seat-poll-ms 5000
```

Clone once; subsequent runs use the same pinned checkout. The illustrated flags are example settings; select values for your verified deployment. For a prepared project, use its generated `exporter-plan.json`. Preserve checkpoint-bound flags on restart. These commands are documented setup, not evidence that interoperability was executed in this release preparation.

### Shared receiver endpoint — introduced in 0.8.0a0

With an explicitly configured shared receiver, keep a separate exporter and
checkpoint for each registered namespace. Use this endpoint in the command above:

```bash
--endpoint "http://127.0.0.1:$PORT/namespaces/$NAMESPACE/v1/logs"
```

Its `/v1/logs` suffix lets the pinned exporter derive the corresponding metrics
route. Keep `--signals logs,metrics`; Sentinel does not accept traces. The older
`/v1/namespaces/$NAMESPACE/logs` receiver route remains available to existing
clients but is incompatible with the exporter's endpoint parser.

Changing the endpoint changes checkpoint identity. Do not overwrite a live
checkpoint or point an existing producer at a different journal without the
reviewed migration/rollback procedure. This source increment was checked with
the exact pinned URL derivation, resource builder and HTTP sender against two
synthetic namespace journals, including repeated logs and metrics. It does not
establish live OpenRig collection or task-to-project attribution.

Open the shared receiver's root page and choose a registered namespace after
`SENTINEL //`. No project is selected automatically. The existing fleet view,
agent inspector, activity summary and journal replay then use that namespace's
store. Switching clears replay, comparison marks, filters and old responses.
The shared view polls every five seconds; coverage refreshes every ten seconds.
Intake and independent source details remain explicitly unavailable in this
increment. Polling success is not proof that the upstream source is healthy.

## Establish identity

Confirm exported immutable node IDs from authoritative host evidence, including pseudonymized IDs when enabled. Leave nodes unmapped if correlation cannot be verified.

Sentinel 0.8.0a0 adds an opt-in [private exporter identity receipt](../design/exporter-identity-receipts.md)
to the existing native wrapper. It provides a separate mapping sample using the
checkpoint's effective pseudonymization mode.
Imported JSON alone is unverified; compare producer custody and receiver history
before accepting a mapping. The receipt neither applies a binding nor proves
delivery of the corresponding source sample.

Receipt 1.1 can report a complete 64-node response only under its explicit pinned
native inventory contract. Existing exporters must already have the startup
receipt option and authoritative invocation custody; no passive attach command
exists. `--once` still performs an export/checkpoint transaction and must not be
used as a read-only custody check.

```bash
read -r -p 'Verified exported node ID: ' NODE
read -r -p 'Declared team.seat ID: ' SEAT
sentinel-openrig bind --config "$RUN_DIR/sentinel/config.json" \
  --node "$NODE" --seat "$SEAT"
```

Configure known bindings before creating the first journal. If a journal already exists, stop the receiver, preserve its old configuration/history, and plan a new journal or explicit migration before changing bindings. The receiver refuses changed journal configuration; `bind` does not migrate stored data.

Since 0.8.0a0, [offline binding migration](#change-bindings-in-an-existing-journal)
can change verified node-to-seat bindings while preserving historical
interpretation. Preview the exact plan, stop every writer through its existing
owner, and retain the operation artifacts before committing. An identity receipt
does not perform this migration. Broader identity changes still require a
separate reviewed plan.

## Inspect independent signals

Read `/api/v1/status`, `/api/v1/snapshot`, and exporter output. Compare source timestamps and journal advancement. Source silence may indicate idle data, stale coverage, or failure. Report what each signal proves, not inferred liveness.

| Symptom | Check |
| --- | --- |
| All seats unknown | Namespace, supported samples, immutable bindings, TTL, clock skew. |
| Unmapped observations | Authoritative identity evidence; never bind by order. |
| Instance/config mismatch | Existing journal's original configuration and exporter checkpoint. |
| No journal advancement | Exporter output, supported signals, source coverage, response errors. |
| Port already in use | Choose another free loopback port; do not stop an unrelated process. |
| Incomplete preparation | Inspect generated receipts, worktrees, branches before retry. |
| Fresh API, blank or broken dashboard | Compare the running receiver version with the installed package and the HTML's required asset routes. API receipt does not prove UI delivery. |
| Browser says `local requests only` | Capture Host, Origin and Fetch Metadata headers. Since 0.6.0, the receiver permits user-activated top-level navigation to the two HTML documents with an allowed Host and no Origin; API/assets keep their guards. Use the configured loopback origin and the [document navigation contract](../reference/api.md#read-routes). |

## Read failures and change notifications — available since 0.6.0

The dashboard bounds a read attempt to eight seconds and reports its GET route,
HTTP status and a fixed receiver reason when available. Network failures,
timeouts, malformed responses and rendering failures leave the retained view
marked unavailable; they do not establish current activity. An unavailable
dashboard is not itself evidence that exporter intake stopped.

Transient replay failures retry the selected cursor. An HTTP 400 for an invalid
cursor is not retried indefinitely. Pause before the first snapshot still requests
a snapshot. If the v2 snapshot route returns 404, the viewer uses v1 for the
session until an explicit Follow action re-probes v2. Normal Follow preserves
comparison marks; a namespace change, receiver-epoch change or regressing journal
counter clears them.

The receiver also provides the optional [change notification stream](../reference/api.md#change-notifications--available-since-060)
at `/api/v2/events`. It emits committed legacy/native counters and receiver pings,
not observations. A native-only insert can notify a reader without moving the
legacy cursor. The dashboard reads snapshots after notifications, coalesces bursts
to at most one read per second, and keeps a ten-second age refresh. Displayed ages
can consequently lag by up to ten seconds, separate from source freshness. If a
stream fails or stays silent for twenty seconds, the dashboard falls back to
two-second polling and reconnects with 2, 4, 8 and then 30-second delays.

Pause, hidden-page and page-exit transitions close the stream. Returning to a
visible live view refreshes the snapshot and reconnects. The endpoint permits four
concurrent streams; a fifth returns 503. Connections rotate after a 300-second
lifetime target, which can overrun during in-flight work. Rotation does not reset
the receiver epoch or turn notifications into replayable history. A healthy
stream does not prove source reachability, successful intake or fresh seat evidence.

Intake rejections now include fixed [diagnostic codes](../reference/api.md#intake-error-details--available-since-060).
The pinned exporter does not make these bodies visible in the browser. The
independent `/api/v2/intake` projection supplies request counts to the coverage
panel instead: requests, rejected, empty and fixed rejection types. These are
**current receiver-local requests**, including during replay, and include every
local client and exact duplicate. They are not producer delivery or inserted-row
counts. No rejection type is called latest because wall-clock timestamps can regress.

The viewer reads intake on startup and every ten seconds while visible, with a
five-second timeout. It preserves a stale diagnostic view on transient failure
without making the observation unavailable. A 404/405 marks the capability absent;
Follow re-probes it. Saturated counts display `≥` rather than a false exact total.
An accepted empty batch or exact duplicate can return 200 without moving a journal
counter. A failed response write can leave committed data uncounted. See the
[intake scope and limits](../reference/api.md#receiver-intake-counts--available-since-060).
Do not alter checkpoint identity or reset history to force visible advancement.

## Change bindings in an existing journal

The [offline binding migration](../design/configuration-epochs.md) creates a
separate operational config and preserves historical cursor interpretation.
Use `config-migration preview` with the complete desired mapping, review its
exact revision and paths, then stop all journal users before explicit commit.
Do not use the file-only `bind` command against an existing journal and then
try to repair its configuration digest by hand.

The [CLI sequence](../reference/cli.md#migrate-existing-bindings-config-migration)
includes reconciliation and compensating rollback. Keep the original plan and
operation directory private: they contain project configuration, bindings and a
journal backup. Prepared artifacts do not prove a committed transition. A
committed transition does not prove installation, restart or live telemetry.

Select the committed operational config explicitly when the service owner
restarts the receiver. Preserve exporter source, endpoint, namespace, rig,
instance and checkpoint scope; this operation does not migrate any of them.
Keep generated declaration configs unchanged. For shared mode, a separately
reviewed registry update selects the new operational configuration.

The migrated journal intentionally refuses older receiver binaries. A stale
new receiver also refuses guarded data reads/writes after its generation
changes; static UI and receiver-local diagnostics are not shutdown evidence.
After later ingestion, reverse bindings through a new inverse epoch, never by
copying the pre-transition database over current history.

## Upgrade a running consumer

The [clock recovery introduced in 0.6.0](../design/future-clock-recovery.md) uses zero
allowance between source time and each row's persisted receiver time. Check clock
alignment before switching, especially across hosts or VMs: even a small positive
source offset can make a field unknown. Waiting for wall time or retrying an
identical batch does not clear a block; a later newly inserted correctly timed
sample is needed. These samples remain accepted in history, so an intake success
does not establish admission for display.

First open adds a per-field index, admitted metric projections and a trigger in
one write transaction. Preserve a consistent backup and allow disk headroom and
startup time. [Bounded backfill and ingest measurements](../PERFORMANCE.md#060-clock-recovery-measurement)
are available; sustained contention, peak WAL and deployment-specific capacity remain unqualified. The original journal version and tables remain for
rollback, but an older receiver resumes the older future-clock behavior. Do not
erase history or alter the admission marker to make an upgrade pass.

A package release does not upgrade an already running Python process. Replacing
source or installed files beneath a receiver can combine an older route table
with newer HTML or JavaScript. A working `/api/v1/status` endpoint can coexist
with a broken dashboard. Check the version returned by that endpoint against the
interpreter and package used to launch the process; an installed-package version
alone is not runtime adoption evidence.

Since 0.6.0, the receiver pins all allowlisted UI asset bytes at startup. Once
that receiver is running, replacing or removing files does not change the served
generation. An asset missing at startup stays unavailable until restart. This
prevents mixed generations in new receivers; it cannot repair an older process
already running before the upgrade.

Prepare the candidate wheel in a separate environment and verify its hash, CLI,
packaged resources and compatibility before switching. Keep the old environment
intact for rollback. Coordinate with the consumer owner and preserve any active
pilot or deployment boundary.

For an authorized switch:

1. Record the receiver/exporter invocations, package and upstream hashes, journal
   cursor, native sample ID, namespace and verified identity bindings. Keep secrets
   out of the receipt.
2. Stop the owned exporter and receiver, preserving their configuration and
   checkpoint. Back up SQLite with its online backup API or a consistent stopped
   backup, including its WAL state. Do not change identity or reset history.
3. Start one receiver from the verified candidate environment against the same
   configuration and journal. Start one exporter with the original pinned source,
   checkpoint and checkpoint-bound flags. Leave OpenRig and agent sessions alone.
4. Verify the running version, HTML, every referenced asset, and the appropriate
   snapshot API. Reload the browser and capture network/console failures. Compare
   two committed snapshots and rendered native samples; test pause/replay and
   return to live. A newer native sample need not advance the legacy cursor.
5. Record acceptance or roll back to the preserved environment and invocation.
   Confirm legacy history, configuration and checkpoint identity after either
   outcome. Do not run old and new exporters concurrently against one checkpoint.

Project-owned HTML may need a reviewed update when its packaged component API
changes. Preserve project additions and the original entry hash; do not blindly
replace it with a newly materialized template.

## Backup and rollback

Use SQLite's online backup API or stop the receiver before copying a journal; account for WAL/SHM files. Never remove the exporter checkpoint while it runs or reset it to hide an error.

On incompatibility, stop only the companion/exporter you own, retain database/checkpoint, and investigate the pinned version. OpenRig and agent sessions need no restart. Restore generated skill resources from their backup only after review.

Retention, bounded journal size, sustained throughput, authenticated remote exposure, and exact upstream interoperability remain separate production gates. See [status](../STATUS.md).
