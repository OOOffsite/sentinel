# Sentinel 0.7.0a0 prerelease acceptance

**Status: published alpha prerelease on GitHub and PyPI, 2026-11-30.**
This follow-on adds explicitly selected GitHub Actions and desktop evidence as
independent sources. Receiver persistence, source adapters, browser views and
coverage integration have passed the checks below. Tag `v0.7.0a0` identifies
`ea62f1e2e51403549050890115fd6adb4debde98`; registry hashes match the checked
artifacts. See the [publication record](releasing.md#070a0-publication-record)
for receipts and checksums. No live consumer adoption is claimed.

The [v3 source contract](../design/evidence-sources-v3.md) governs the new domain.
The existing OpenRig exporter, checkpoint transaction, observation/configuration
1.1.0, native evidence 1.0.0, v2 snapshot and simulation 1.0.0 remain separate.
Missing evidence never falls back to simulation.

## Explicit activation; off by default

`serve --evidence-config FILE` selects a separate version-1.0.0
configuration bound to the exact existing receiver `project_id`. Without that
option, no source coordinator starts, no GitHub request or desktop-source read
occurs, and the guarded v3 evidence/event routes return 404. Compact
`/api/v3/coverage` remains available with collection off. Coverage and event routes
accept no query parameters. Sources not
selected in the configuration remain absent. Opening a dashboard is not source
activation.

Each selected source has an explicit collection interval, receipt TTL and strict
domain configuration. GitHub selection is an outbound-network choice; desktop
selection identifies a bounded local metadata file and its source binding. The
coordinator collects away from HTTP request threads and respects source retry
delays. Browser refresh does not set the provider polling cadence.

Use the [source configuration schema](../../contracts/evidence-sources-config.schema.json)
and [executable synthetic validation example](../reference/cli.md#synthetic-configuration-validation-without-activation)
when preparing a source
configuration. No token field, implicit credential lookup, arbitrary provider URL,
workflow trigger or desktop-control command is added. The standalone GitHub
collector accepts an independently supplied read credential in memory; this does
not establish a configured private-repository credential path in the receiver.
Private-source qualification remains pending. Keep local configuration, selected
job names and desktop identities out of public reports when they are sensitive.

## Interpret each source separately

| Source | What it can report | What it does not establish |
| --- | --- | --- |
| Selected GitHub build jobs | Required-job coverage and outcomes for one exact repository, commit, workflow, run and attempt | Overall workflow success, publication, artifact verification, mission readiness or a current branch verdict |
| Desktop metadata | The selected host/thread's reported turn state and the collector observation time/precision | Worker-process liveness, task execution, automatic wake, independent task acceptance or OpenRig seat ownership |

### Selected GitHub build jobs

The adapter binds repository ID and expected owner/name, full commit SHA, workflow
ID/path, event, an explicit run ID and nonempty unique required job names. It does
not discover the latest run or follow a branch. It reads the run, enumerates
bounded attempt-specific jobs, and re-reads the run to reject changed or mixed
evidence. Those HTTP reads are not an atomic provider transaction.

Success requires complete, unambiguous selected-job coverage and successful
completion of every required job in a completed run. Missing or duplicate
required names, truncated enumeration and unsupported metadata remain partial or
unknown. Failure, timeout, cancellation, action-required, stale, skipped and
neutral remain distinct outcomes. A required skipped job is not a successful
execution. A partial rerun does not inherit unobserved success or artifact lineage
from an earlier attempt.

An unrelated workflow job may fail while the selected build jobs succeed. The
label therefore remains **Selected GitHub build jobs**, with the exact commit,
run and attempt visible. A green selected-job summary is not release or deployment
success. The collector retains allowlisted metadata rather than logs, steps,
actors, runner details or arbitrary returned URLs.

### Reported desktop turns

The desktop domain reads an explicitly bound local snapshot produced from the
desktop host observation interface. Binding includes the receiver project, host,
source epoch, policy digest and selected thread IDs. The repaired reader checks
the source contract, integrity and filesystem traversal before returning bounded
metadata. Tests cover the integrated configuration and failure paths; a real
desktop publisher remains unqualified.

Use an absolute source path with real directory ancestors. Symlink components
are intentionally refused, including macOS `/tmp` and `/var` aliases. When
preparing the trusted configuration, resolve and review the intended path first
(for example, use `/private/tmp` rather than `/tmp`); the receiver does not follow
symlink ancestors automatically.

The separately trusted publisher supplies the strict
`sentinel.desktop-evidence-source/1` input file. Sentinel does not invoke the
desktop host API or gather the observations itself, and the integrity digest is
not publisher authentication. The [CLI reference](../reference/cli.md#desktop-file-and-publisher-boundary)
distinguishes that input wrapper from the normalized output schema.

`inProgress`, `completed`, `failed` and `interrupted` are **reported turn states**.
They are not independent process probes or acceptance judgments. A fresh local
read of an old report does not make the reported turn current: source collection
time, timestamp precision, receiver receipt and age remain distinct. Unknown,
future, stale and regressing observations must remain qualified. Thread/turn IDs
are native source identities, not an inferred OpenRig node or agent assignment.
Prompt text, terminal contents, private paths and raw exception text are outside
the intended projection. No controller import, automatic wake or agent command
is introduced by this reader.

## Revisions, freshness and legacy replay

`GET /api/v3/evidence` has its own revision sequence. Selection changes and source
samples advance it without fabricating a legacy observation or native sample.
Each selected source has its own binding epoch, configuration digest, selection
revision, sample revision, receipt timestamp and persisted TTL. A changed
run/commit or source binding starts a new epoch in a waiting state; returning to
an old selection does not revive its old sample as current.

Outer `current` means the collection is temporally admitted and within its
receipt TTL. The nested payload can still be unavailable, partial, pending,
skipped, failed or unknown. Both levels must support a verdict. Future-at-receipt
or regressing collections remain unknown; a later correctly timed sample can
recover. An invalid current sample must not leave an older success displayed as
current.

The optional `?at=REVISION` parameter is an **evidence revision**, not the legacy
observation slider cursor. Replay selects the source selection and sample at or
before that revision, evaluated at its persisted receipt time. The browser may
show these domains as **current source evidence** during legacy observation
replay, with a visible label; it must not pass the legacy cursor to this route.
Independent source-history navigation is a separate UI capability whose
availability must be stated explicitly.

`GET /api/v3/events` adds `evidence_revision` to its own notification schema so
source-only changes can invalidate the view. It shares the receiver's four-stream
capacity, pings and rotation with v2. Notifications trigger readback; they contain
no complete history, and `Last-Event-ID` does not replay missed notices. Existing
v2 notices retain their original strict schema.

## Acceptance record and remaining checks

| Boundary | Measured scope and remaining limits |
| --- | --- |
| Source tests | 153 Python and 117 Node tests pass with no skips, including eight independent runtime tests covering actual HTTP/SSE, restart, clock quarantine, selection changes, replay and default-off behavior. |
| Installed package and CI | The final installed local package passed 153 Python and 117 Node tests, zero skips. All 61 runtime files match the final CI wheel byte-for-byte. [Source CI](https://github.com/OOOffsite/sentinel/actions/runs/46400210717) and the [release build plus Linux Python 3.11–3.14 wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/46400216388) passed. |
| GitHub and desktop inputs | A bounded collection from an actual historical public GitHub run was used in the installed fixture. Desktop reports were explicitly synthetic. Neither qualifies private GitHub credentials, a real desktop publisher or live consumers. |
| Independent browser QA | Direct headless Chrome checks passed source-only refresh, current-source labeling during legacy replay, simulated visibility recovery, default-off v2 fallback and collector failure. Adapter checks accepted real-store waiting/current/stale/error/future/regressing responses and kept only current success green. This is fixture acceptance, not real tab hiding or cross-browser qualification. |
| Final installed-wheel browser run | 18/18 executable headless Chrome checks passed independently of the hook-affected native tools. Source revision advanced from 278 to 279 while the legacy cursor stayed 0 and the native sample remained null. Pause/Follow, naturally aged stale evidence, regression/future/invalid cases, browser-local failed-read labeling and recovery passed. Actual 1440-pixel desktop and 390-pixel mobile captures showed no timestamp/title overlap or horizontal overflow. |
| Isolated OpenRig UI patch | 104 tests, production builds, typecheck and actual 1440/500-pixel fixture renders passed with no horizontal overflow. This qualifies the isolated patch against the exact upstream base, not an installed Sentinel/OpenRig pair. |
| Publication | GitHub prerelease published first, then the identical wheel and sdist on PyPI. All ten GitHub asset digests and both PyPI package hashes match. Public [acceptance](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/ACCEPTANCE.md), [provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/PROVENANCE.json) and [checksums](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/SHA256SUMS) record the scope. |

The [OpenRig companion guide](openrig-companion.md) describes the separately
reviewable patch against OpenRig 0.7.21 commit
`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`. Its SHA-256 is
`06175503a7762271464dfe45471e4bcd394308b92966a0b782151ff12216f0c6`.
Installing Sentinel does not install or activate that patch.

Real tab hiding, Safari, Firefox, the optional overlay, load, live source
publishers and consumer adoption remain unqualified. Earlier native browser
sessions affected by the same hook errors do not establish dynamic acceptance;
the independent Python, Node and executable headless checks are separate
evidence. The failed-read browser case used a local request block, not an actual
provider outage. The GitHub fixture shows a historical 0.6.0 run, not evidence of
the 0.7.0a0 publication itself.

Keep the prior receiver environment, configuration and a consistent journal
backup for the eventual owner-coordinated switch. Disabling optional source
collection must preserve the legacy monitor and retained source history; verify
feature-off compatibility and source-selection changes before declaring rollback
accepted. Do not reset a checkpoint, drop new history or alter identities to make
an upgrade pass. Package publication does not install a consumer, activate a
source or restart a service.

## Carry forward the measured performance limits

The follow-up [index comparison](../reference/async-performance.md) recommends
**keeping `record_node_field`**. Removing it showed no repeatable ingest benefit
and made reads slower in the measured rounds. One direct 5,376-row ingest reached
about **6.5 seconds** on the loaded shared host; observed migration runs span
about **18–32 seconds**. These are bounded synthetic measurements, not HTTP
throughput or capacity guarantees. The new source coordinator's additional
runtime and journal cost still needs its own measurement.
