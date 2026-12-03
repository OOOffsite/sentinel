# Inspect UNH recovery evidence

Sentinel `0.8.0a0` includes an explicitly requested, bounded inspection of the existing UNH service manager's recovery receipts and durable state. This command was developed after `0.7.0a0`; it is not present in that earlier release. The result is a read-only `sentinel.recovery-evidence/1` JSON projection for one exact project and an allowlist of services. It describes what the manager reported at the original observation time.

This implementation adds a one-shot inspection command. **There is no automatic server or UI registration yet**, no polling thread, exporter, journal writer, recovery controller, or background collection. Existing evidence-v3 and other observation contracts remain unchanged. Passing isolated fixture tests establishes implementation compatibility with the pinned contract; it does not establish UNH adoption, current process liveness, or a successful live recovery.

## Authority and data flow

```text
Reviewed project/service identities + declaration digests
                          │ explicit private configuration
                          ▼
UNH state v2 ───────► inspect-recovery ◄────── recovery-receipts.jsonl
                          │ bounded read; reconcile sequence and identity
                          ▼
              sentinel.recovery-evidence/1 on stdout
              manager-reported history + qualified freshness
```

UNH owns service declarations, lifecycle controls, and restart decisions. Sentinel does not start, stop, recover, adopt, probe, or send messages to a service. It does not inspect a terminal or process command line. A receipt reporting `process-started` is a lifecycle outcome, not application readiness, progress, task completion, or verification. Those independent claims remain `unknown`, including when the receipt is fresh.

## Configure a single explicit inspection

Keep this configuration private and outside the repository. Use the exact UNH catalog `projectId`, exact service IDs, and reviewed declaration SHA-256 values. UNH identities can contain uppercase letters, underscores, dots, and hyphens; this command does not silently translate them into a Sentinel namespace slug.

```json
{
  "schema": "sentinel.recovery-evidence-config/1",
  "project_id": "Atlas_Pilot.1",
  "state_path": "/absolute/manager/.runtime/service-control/state.json",
  "receipts_path": "/absolute/manager/.runtime/service-control/recovery-receipts.jsonl",
  "services": [
    {
      "service_id": "api",
      "declaration_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  ],
  "ttl_seconds": 90
}
```

The names, paths, and all-`a` digest above are illustrative. Replace them with reviewed bindings before invocation. Obtain the service's `definitionHash` from the existing reviewed UNH service-control plan for the same project and service. That value hashes the recursively key-sorted JSON declaration. A file hash, ownership-state `definitionFingerprint`, or an assumed project name is not an equivalent binding. Preparing or inspecting a plan does not authorize executing it. Sentinel never discovers declarations or fills missing bindings from live private state.

Both source files must have their documented filenames, share the same parent directory, and use canonical absolute paths without symlink components. The manager owns these files; the reader does not create, repair, chmod, or migrate them. The configuration file may be specified by an absolute path or a path relative to the invoking directory; relative paths are normalized lexically, without following symlinks. On systems where `/tmp` or `/var` is an alias, use the actual canonical directory path.

```sh
sentinel-openrig inspect-recovery \
  --recovery-config /absolute/private/sentinel-recovery.json \
  --project-id Atlas_Pilot.1
```

From a source checkout, the equivalent command is:

```sh
python tools/sentinel.py inspect-recovery \
  --recovery-config /absolute/private/sentinel-recovery.json \
  --project-id Atlas_Pilot.1
```

The required `--project-id` must match the configuration. Invalid configuration produces a fixed error without echoing its contents or path. Valid configuration with an unavailable or rejected source produces JSON with `status: "unavailable"`, a fixed `reason`, and no receipts. This source result exits successfully as an inspection result; consumers must inspect `status`. Importing the module or calling `validate_config` performs no filesystem access.

The Python interface is `load_config(path, project_id=None)`, `validate_config(value, project_id=None)`, and `collect(config, *, now_ns=None)`. Configuration failures raise `RecoveryEvidenceError`, a `ValueError` with a fixed reason. `collect` uses the wall clock when `now_ns` is omitted; tests can supply an integer Unix nanosecond clock. No third-party runtime dependency is required.

## Interpret the result

| Field | Meaning and limit |
| --- | --- |
| `status: "observed"` | The bounded source read and contract validation succeeded. It is not a service health verdict. A configured service can still have `receipt: null`. |
| `read_at_ns` | Time this inspection ran. It never replaces the manager's observation time. |
| `services[].receipt.observed_at_ns` | Original `observedAt`, converted exactly from the manager's millisecond timestamp. |
| `freshness` / `age_ns` | Age of that original observation. Older than the configured TTL is `stale`; a future timestamp is `future` with no nonnegative age. Rereading does not refresh the receipt. |
| `manager_reported_axes` | Strict allowlisted historical values supplied by UNH. They are not independent Sentinel verification. |
| `reconciliation: "same_watermark"` | The receipt matches the read manager incarnation and durable receipt sequence, with no compared identity conflict. It does not prove the manager or service is currently running. |
| `state_newer` | A greater durable receipt sequence supersedes the historical receipt. The watermark is manager-wide, so another service can advance it; this qualification is deliberately conservative. |
| `manager_restarted` | The receipt belongs to a previous manager incarnation and remains historical. |
| `ownership_changed` / `explicitly_stopped` | The read state conflicts with the receipt's reported owner identity or records an explicit stop. The old receipt cannot become current ownership evidence. |
| `receipt: null` | No usable receipt for this configured service exists in the inspected complete-line suffix, or the collection failed. It does not mean the service never ran. |

The reader validates all complete retained receipts, orders them within an incarnation, permits sequence gaps, suppresses identical repeated `receiptId` values, and rejects conflicting duplicates or regressions. An incarnation cannot reappear after a different incarnation. A receipt sequence ahead of durable state is rejected. The state is read before and after the receipt suffix; changed state or a changed source during either read produces an unavailable result instead of a mixed snapshot.

The newest scoped receipt must match the reviewed declaration digest. Older declaration revisions may remain in the same unrotated file, allowing a reviewed upgrade once the latest receipt matches. If the newest receipt differs, collection is unavailable; the reader never falls back to an older matching receipt to hide a declaration change.

The receipt sequence is not a version for every state mutation. `same_watermark` therefore means only the documented watermark and compared identity checks matched; it is not proof that every private state field describes that receipt. No current health or progress claim is derived from state.

Only explicitly bound service IDs and declaration hashes are returned. Raw commands, environments, diagnostic reason strings, owner paths, log paths, request IDs, dependency identities, ports, and unrelated project/service records are omitted. `reason_code` is a closed upstream enum, not free-form diagnostic text. The bounded private state envelope is parsed to reconcile the selected owners; unrelated state remains discarded rather than promoted to evidence.

## Bounds and incomplete history

| Resource | Fixed limit |
| --- | --- |
| Configuration | 64 KiB; 1–64 unique service bindings; TTL 10–600 seconds |
| State | 1 MiB; exact supported state-v2 envelope |
| Receipt file | Last 2 MiB per invocation; no whole-file scan |
| Complete receipt line | 32 KiB; empty complete lines are rejected |
| Complete retained records | Newest 2,048 within the bounded suffix |
| JSON structure | Depth 16, at most 100,000 values per parsed document, bounded keys and strings; duplicate keys and non-finite numbers rejected |
| Filesystem | Regular files only; descriptor-based traversal rejects symlinks, special files, and detected replacement/change races |

`coverage.prefix_omitted` means the byte limit excluded an earlier prefix; the first suffix line is conservatively dropped because it may be incomplete. `record_limit_applied` means additional complete older lines were omitted. `incomplete_tail` means the final JSONL line lacks its newline and was not parsed. Any of these sets `coverage.partial: true`. A huge unfinished line may leave no usable receipts.

Even `partial: false` describes only the currently inspected file, not lifetime history. `cross_invocation_continuity` is always `not_tracked`: this stateless command does not remember earlier file identities, dedupe across invocations, inspect archived files, or detect a rollback that happened entirely between invocations. Rotation or truncation is read afresh and never reuses cached receipts. Within a read, changes fail closed. A future timestamp remains qualified at that inspection's clock; there is no persistent clock-admission ledger.

UNH receipt v1 has no automatic rotation. Its own contract permits operator copy-and-truncate only while the manager is stopped, retaining sequence evidence externally. This reader neither rotates files nor asks the operator to restart a healthy manager. Missing files, unsupported state versions, or oversized state are explicit unavailable results.

## Pinned compatibility

These are source-review pins for the implemented parser, not runtime claims that a deployed UNH binary has these contents. They were checked against the local UNH development sources on 2026-11-30. No upstream release/adoption is inferred.

| Authoritative UNH source | SHA-256 |
| --- | --- |
| `docs/service-continuity.md` | `f096910a76c5e523c24daabc21dd1d2a3cfc1e2502fdaab2d583b6afe7bbe54c` |
| `docs/schemas/service-recovery-receipt.schema.json` | `8fa54ccaeec48d658d9f652dafc11e1a98fc4fc591d71a08b791865b6011da3e` |
| `config/services.schema.json` | `77630bf1b8f283e6dd425493aec58f6e90d0d7606835e8f1f71544c088cb1807` |
| `src/services.mjs` | `b0d9f4f0d0a122b1b5cae335d7f52d0e2d1c56098c68d412984b68017af682a6` |

The accepted receipt is the hardened `unh.service-recovery-receipt/1`: nested policy, identity, dependencies, ports, and evidence axes are closed and bounded. The accepted state is version 2 with `managerIncarnation` and `receiptSequence` persisted together. Earlier state-v2 variants without that incarnation field are unsupported. UNH's manager persists sequence before appending a receipt; a durable sequence may legitimately be newer after a crash.

The Sentinel source contracts are [configuration schema](../../contracts/recovery-evidence-config.schema.json) and [projection schema](../../contracts/recovery-evidence.schema.json). Existing [native evidence](../reference/native-evidence.md), [architecture](../wiki/architecture.md), and [namespace acceptance planning](../wiki/namespace-pilot-acceptance.md) retain their own implementation and acceptance boundaries.

## Verification, registration, and rollback

Run isolated verification from the repository root using a development environment with `requirements-dev.txt` installed:

```sh
python tests/test_recovery_evidence.py
python tests/test_module.py
```

The recovery fixtures cover source binding and privacy, strict JSON/nested fields, malformed integers and Unicode, symlinks and special files, changed-file races, stale rereads and future clocks, sequence gaps and conflicting duplicates, manager restart, newer state, stopped/changed owners, incomplete tails, bounded suffixes, rotation/truncation, and the one-shot CLI. They do not read real runtime receipts or run a service. The test environment uses `jsonschema` to check output contracts; the reader itself uses only the standard library.

To establish real source registration later, the project owner must identify the approved manager files, exact project/service bindings and reviewed declaration digests, run the explicit inspection command above, and retain its qualified result as evidence. A successful read is still separate from any live recovery exercise. Automatic server/UI presentation or durable ingestion requires a separately reviewed source-registration interface, cache/freshness policy, restart/rotation reconciliation, and compatibility checks against the actual running manager. None is enabled by writing this configuration.

There is no Sentinel database migration for this observer. It cannot migrate UNH state v1 or rewrite private state v2. Rollback is to stop invoking the command and remove only the private Sentinel inspection configuration if desired; leave UNH declarations, state, receipts, and services intact. Documentation publication and any future package release are tracked separately from this local implementation.
