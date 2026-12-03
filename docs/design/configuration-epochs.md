# Offline binding migrations and configuration epochs

Introduced in **0.8.0a0**; see the [release record](../guides/release-0.8.0a0.md).
The historical 0.7.0a0 package does not provide this interface. Source qualification, package installation,
consumer adoption and live observation are separate checks.

## Problem and bounded decision

A receiver configuration maps exported node IDs to declared roster seats. The
original journal stores a digest of the entire configuration and refuses a
different configuration at startup. Editing `bindings` alone therefore cannot
upgrade an existing monitor. Replacing that digest would also let older software
reinterpret historical observations using the new mapping.

The offline migration interface preserves the original configuration and every
observation, then appends an immutable configuration epoch. Its first version
allows **binding changes only**: additions, removals and reassignment. Project
ID, namespace, configuration version, title, TTL and roster must remain equal.
The complete proposed mapping must pass the existing configuration validator,
including unique seats and declared roster membership. Identical mappings need
no migration and are refused as a no-op.

This boundary keeps current roster consumers coherent with historical snapshots.
Roster or project identity changes require a separate consumer contract; they
are not implicit extensions of this operation. The library does not establish
the authenticity of a mapping. Verify exported IDs, producer custody and
receiver corroboration before reviewing a binding plan; see
[exporter identity receipts](exporter-identity-receipts.md).

## Public operation lifecycle

`sentinel-openrig config-migration` exposes the library operation through four
JSON-producing commands. The Python functions in `tools.config_epochs` provide
the same semantics for an application integration; installed imports use
`atlas_sentinel.tools.config_epochs`. Consumers must not edit SQLite internals
or write a changed configuration over the existing one.

| Operation | Inputs | Result and effects |
| --- | --- | --- |
| `preview` | Existing journal, current config, complete desired binding map, new operation directory | Read-only plan with an opaque operation ID, full old/new configs, canonical config digests, expected generation, observation boundary and exact logical journal revision. |
| `commit` | Exact reviewed plan and explicit offline attestation | Prepares durable recovery artifacts, revalidates the journal under a write transaction, then atomically records the configuration transition. Exact retries reconcile that operation instead of applying it twice. |
| `reconcile` | Journal, operation ID, optional operation directory | Read-only result distinguishing operation state and artifact validity. Supply the directory to inspect preparation that never committed. Without that hint, an absent journal operation cannot establish whether prepared files exist elsewhere. |
| `rollback` | Active operation ID, journal, current operational config, new operation directory | Read-only preview of a compensating epoch. Review and commit that new plan separately. Later observations are retained; a superseded operation cannot be rolled back as if it were current. |

Plans and receipts follow the closed
[migration contract](../../contracts/journal-config-migration.schema.json).
Operation IDs are opaque: preserve the supplied value rather than deriving an
ID from a project name, current time or configuration digest.

```text
Read-only preview → exact reviewed plan
                          ↓ explicit offline commit
             dedicated operation directory
             plan.json + config.json + backup.sqlite3
                          ↓ revalidate journal revision
             atomic SQLite epoch + operation receipt
                          ↓ read-only reconcile
             explicitly select operational config at restart
```

An application's generated declaration config remains unchanged. The library
creates a separate `config.json` in the operation directory. A prepared file is
not an active configuration: startup selection requires a committed operation
and valid artifacts. The library neither restarts a receiver nor changes a
namespace registry, service declaration, exporter invocation or checkpoint.

## Journal and replay semantics

The original configuration is epoch zero, effective from observation cursor
zero. Each change begins at `MAX(records.seq) + 1`. Explicit replay at cursor
`C` selects the latest epoch whose boundary is at or before `C`; ties use the
monotonic epoch generation. The live view uses the active epoch immediately,
even if no new observation has arrived.

Consequently, live view and explicit replay at the current high-water cursor
can use different mappings immediately after a migration. The replay preserves
what that existing cursor meant before the change. Several migrations without
new observations can share a boundary; each remains in the operation ledger,
while the last governs the next observation interval. A configuration change
does not manufacture an observation or advance the observation cursor.

Retained samples may acquire a current roster label through a new binding.
Their original source timestamp, receipt, runtime and freshness remain intact.
A binding is operator interpretation, not evidence of new activity or a
historical role. Raw history, duplicate suppression, native evidence anchors
and independent evidence revisions are unchanged. Native and independent source
epochs retain their own meanings; they are not configuration generations.

## Recovery and compatibility

Stop every journal reader and writer before commit, including the receiver and
exporter. `--offline` records the caller's prerequisite; a SQLite lock does not
prove that an old process has stopped. The interface performs no process or
service control.

The operation directory holds the exact plan, separate operational config,
consistent pre-transition SQLite backup and receipt. The backup includes
committed WAL data. Plan, config and verified backup are prepared durably first.
The journal transaction then records the epoch and authoritative operation
receipt together; `receipt.json` is published afterward. This is a recoverable
protocol across files and SQLite, not a claim of a single filesystem and
database transaction. An interruption can leave prepared artifacts without a
committed transition, or a committed transition whose receipt file still needs
recovery. Use the original plan for a commit retry. Never infer completion from
the presence of `config.json` alone. The receipt's `reviewed_journal_revision`
is the exact pre-transition revision reviewed in the plan, not a claim about
the journal's later state.

The reviewed revision hashes the logical database snapshot, including schema
and persisted semantic state. It is not a file modification time or record-count
heuristic. A changed snapshot invalidates an uncommitted plan. This deliberate
offline scan scales with journal size; it does not run on the polling or ingest
path, and no large-journal migration capacity is claimed.

Migration replaces the old `meta.config` digest with a versioned non-digest
marker. An older receiver therefore refuses to reopen the migrated journal
with either configuration. Unmigrated journals retain their existing format.
New receiver instances capture a generation and check it inside read/write
transactions; stale observation, roster, registry and independent-evidence
access refuses instead of mixing configurations. Generation checks also catch
an A → B → A sequence. Already-running older code cannot acquire this protection
retroactively, which is why stopping it is mandatory.

Rollback appends an inverse binding epoch. It never replaces a current journal
with an older backup or deletes observations received after migration. The
backup is a recovery artifact, not an automatic downgrade action. Old-binary
downgrade and broader identity/checkpoint transitions require separate review.

## Integration acceptance

An integrating application presents the exact plan, preserves the immutable
declaration, invokes the library transaction, reconciles its operation ID, and
explicitly selects the committed operational config for a reviewed restart.
Binding-only changes preserve exporter checkpoint identity. Changing source,
endpoint, namespace, rig or exporter instance is outside this contract.

Source checks cover replay boundaries, unchanged raw/native/independent history,
stale plans and instances, exact retries, interrupted preparation/commit,
lossless inverse epochs, and preservation of foreign artifacts. These fixture
checks do not establish that an installed consumer has migrated or that its
producer is sending telemetry. See [operations](../guides/operations.md),
[CLI syntax](../reference/cli.md) and the
[integration delivery plan](integration-upgrade-plan.md).
