# Recovery observer candidate qualification

**Candidate:** `0.7.1a0` (unreleased)

**Reviewed base:** `919c7346999f105bcbadc5d17aface6c436c933b`
**Scope:** one-shot, explicitly configured recovery-evidence inspection

This record qualifies a source candidate only. It does not record a package
release, registry upload, deployment, Pages publication, service registration,
polling, UI integration, journal ingestion, exporter change, or consumer
installation.

## Candidate boundary

`sentinel-openrig inspect-recovery` reads one configured state-v2 file and one
configured recovery-receipt JSONL file through bounded no-follow descriptors.
It emits `sentinel.recovery-evidence/1` to stdout. Each service is bound to an
exact project ID and declaration digest. The command does not start, stop,
restart, adopt, probe, or message a service.

The output preserves the receipt's original observation clock and labels
freshness independently. Manager-reported process/listener fields remain
historical metadata. Sentinel's health, progress, task-outcome, and verification
claims are always `unknown`; controls are `unavailable`.

Existing evidence-v3 collection and receiver behavior are unchanged. This
observer is not a v3 source, has no durable state, and reports
`cross_invocation_continuity: not_tracked`.

## Source identity

| Input | SHA-256 |
| --- | --- |
| `tools/recovery_evidence.py` | `a53029a843cb450b4ffe0d13cbcbba40500e358beb408156c08f593bf393571f` |
| `tools/sentinel.py` | `535fed9a4ab832bfcdb6e96fd4a1c6efeaf33db26c23d1039dd89ed974df5d1e` |
| `tests/test_recovery_evidence.py` | `be0d0c1e96280b6d52d226fdeb6fca0973c6a570304fc353736deb1f2f50668d` |
| Recovery config schema | `634b1e73c5fd4cca92cf25f5d06e6d561efe1340ceaaf5bd36af8a2e4efa98bb` |
| Recovery projection schema | `7cfe36d5bb99a8c33698af31560bff831f858a7f5e24a727b7196a3dc385648c` |

The parser is pinned to the reviewed state-v2 and
`unh.service-recovery-receipt/1` shapes. Unknown, oversized, malformed,
duplicate-key, symlinked, changed, conflicting, or mismatched inputs fail closed
to a bounded unavailable projection.

## Verification

| Check | Result |
| --- | --- |
| Recovery fixtures | 19 passed |
| Module regressions | 12 passed |
| Evidence-v3 regressions | 13 passed |
| Full source fixture discovery | 203 passed; 19 optional MCP tests skipped because its extra was not installed in this isolated base environment |
| Node fixtures | 125 passed; 1 browser-dependent API explorer test skipped |
| Public site build | 60 documents and 64 HTML pages checked |
| Isolated wheel fixtures | 203 passed; 19 optional MCP tests skipped |
| Wheel/source artifact audit | passed |

The packaged `0.7.1a0` candidate artifacts were built and audited locally only.
Their generated checksums are retained with the local qualification receipt;
they are not release artifacts.

The audit also fixed package-data coverage for the fictional preview fixture and
its generated renderer assets, and made the release checker distinguish optional
MCP dependencies from runtime dependencies. Those repairs are covered by the
isolated installed-wheel suite.

## Release and rollback status

`0.7.0a0` is already published and does not contain this observer. `0.7.1a0`
is a local candidate, not a released version. No tag, push, GitHub release, PyPI
upload, Pages deployment, or installation was performed for it.

Rollback is to stop invoking `inspect-recovery` and remove only the private
inspection configuration if desired. It has no database migration, source
registration, background worker, or external control action to roll back.

Before any release, repeat the full optional-MCP suite with its declared extra,
perform the normal release workflow, and independently qualify an explicitly
authorized real-source read. Those steps remain separate from this source and
package qualification.
