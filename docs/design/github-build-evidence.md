# Optional GitHub Actions build evidence

Date: 2026-11-30. Status: **isolated adapter and projection implemented and tested; receiver, persistence, read API, scheduling and UI integration remain unwired.** This is follow-on work to the core asynchronous-reporting release. It does not turn the current Build verdict placeholder into a working feature.

The [DRTW source report](../research/github-build-evidence.md) recommends reusing Actions REST rather than introducing a build runner. The authorized source-integration work adopts that option for this bounded slice. It adds no runtime dependency and does not change the original OpenRig exporter, native evidence 1.0, module configuration, observation schemas, or existing receiver behavior.

## Implemented boundary

`tools/github_build_evidence.py` exposes `validate_config(config=None)` and `collect(config=None, *, transport=None, token=None, limits=None, now_ns=..., monotonic=...)`.

- Import and the default `collect()` result perform **no network requests**. The only accepted disabled configuration is `{"schema_version":"1.0.0","enabled":false}`; passing no configuration is equivalent.
- Enabled configuration binds one Sentinel project ID, repository ID and expected owner/name, full commit SHA, workflow ID/path, event, **explicit run ID**, and nonempty unique list of required job names. This slice supports `push` and `workflow_dispatch` only. It does not discover the latest run, follow a branch, qualify PR merge/head behavior, or enumerate repositories.
- Collection performs GET against `https://api.github.com`, reads the selected run, pages through that run's current attempt-specific jobs, then reads the run again. Repository/head-repository ID, expected name, run/workflow identity, exact SHA/path/event and each job's run/attempt/SHA must match. A changed attempt, status, conclusion or update timestamp across the run reads invalidates the collection. Separate endpoint reads are still not an atomic provider transaction.
- Only selected job rows survive normalization. Extra provider fields, unrelated job names, steps, actors, runner metadata, descriptions, logs and returned URLs are discarded. Duplicate job IDs or changing page totals invalidate the sample; duplicate **selected names** remain ambiguous rather than being collapsed into a success.
- The result is a bounded in-memory projection with fixed reasons, coverage, provider states/conclusions, source timestamps and local collection timestamps. There is no journal mutation, background loop, CLI, workflow trigger, retry, redirect, credential lookup or source-to-browser transport.

The public contracts are [configuration](../../contracts/github-build-config.schema.json) and [evidence](../../contracts/github-build-evidence.schema.json), both version 1.0.0. They are new independent contracts, not fields added to existing strict responses. JSON Schema describes their shape; runtime checks additionally enforce identifier ranges, source binding and coverage semantics. A future receiver must not treat a shape-valid user-submitted object as authenticated GitHub evidence.

## Example explicit binding

This selects the historical public release-build run researched in the source report. It is an example for the callable adapter, not an instruction to launch a service or modify a live consumer:

```json
{
  "schema_version": "1.0.0",
  "enabled": true,
  "project_id": "sentinel",
  "repository_id": "1470733947",
  "owner": "OOOffsite",
  "repository": "sentinel",
  "commit_sha": "f2174d45144b8754e01a9d433e953c4049f86d86",
  "workflow_id": "429491228",
  "workflow_path": ".github/workflows/release.yml",
  "event": "workflow_dispatch",
  "run_id": "46377449359",
  "required_jobs": [
    "build", "test-wheel (3.11)", "test-wheel (3.12)",
    "test-wheel (3.13)", "test-wheel (3.14)"
  ]
}
```

IDs use decimal strings in the new contracts, preserving provider int64 identifiers without JavaScript precision loss. API input IDs must be positive JSON integers in the signed-int64 range; boolean IDs are rejected. Run attempts are positive bounded integers. Job names come from explicit local configuration and must be unique, bounded and free of ASCII control characters. Configuration rejects arbitrary hosts/URLs and credential fields.

## Result and outcome semantics

The projection carries `config_digest`, `binding`, optional `run`, selected `jobs`, and `coverage`. `collection_start_ns`/`collection_end_ns` describe local sampling, not provider execution time or proof of historical completeness. The run retains its provider conclusion separately from the derived **selected-job** outcome.

| Result | Meaning |
| --- | --- |
| `disabled` / `unknown` | No source activation or network access. |
| `available` / `success` | Exactly one returned job for every configured required name; complete bounded enumeration, coherent run re-read, completed run, and every selected job completed successfully. It says nothing about unspecified jobs or another run. |
| `available` / `pending` | Required coverage is present, but the run or a selected job is not complete. |
| `available` / another terminal outcome | Preserves failure, timed_out, cancelled, action_required, stale, skipped or neutral. These are not silently translated into success. |
| `partial` / `unknown` | Missing or ambiguous required jobs, or enumeration reached the configured job/page cap. Present selected rows remain visible with explicit incomplete coverage. |
| `unavailable` / `unknown` | Source failure, changed evidence, binding mismatch, invalid metadata, unknown state, timeout, rejection or rate limit. Selected rows/run are cleared so partial or inconsistent reads cannot remain green. |

For multiple non-success selected jobs, the summary uses deterministic precedence: failure, timed_out, cancelled, action_required, stale, skipped, neutral. Every selected row still retains its own outcome. An enclosing workflow failure caused by an unrelated job can coexist with selected build-job success; callers must label the value **selected jobs**, not overall workflow or release success. Conversely, a workflow success with a skipped required build is `skipped`, not evidence that the build executed. Empty required coverage cannot pass.

`coverage.jobs_seen` counts unique jobs examined in the bound attempt, including unselected jobs; it is not a successful-build count. `coverage.complete` means all configured required names are unambiguous and this bounded enumeration completed. It does not assert every historical job was retained by GitHub. Missing jobs in a partial rerun stay missing; this adapter does not reconstruct inherited successes or reused artifact lineage from earlier attempts.

## Resource, transport and privacy controls

`Limits` defaults: 3 pages, 200 examined jobs, 256 KiB per HTTP response, 5-second request budget and 20-second collection budget. Programmatic overrides are bounded at 10 pages, 1,000 jobs, 1 MiB/response, 10 seconds/request and 60 seconds/collection. Each job page requests at most 100 rows. The two run reads and pages share the collection deadline; limits produce unknown/partial rather than an unbounded traversal. Pagination uses the documented page/count fields on constructed paths and never follows a returned URL.

The stdlib transport sends `X-GitHub-Api-Version: 2026-03-10`, uses TLS verification, requests identity encoding, performs only GET, and does not use environment proxies or follow redirects. Headers/content and streaming reads are bounded; connections close on success or failure. Socket timeouts and deadline checks bound application I/O, but OS DNS resolution is not interruptible by Python's socket timeout. No background thread is left running to enforce an artificial deadline.

No credential is needed for the public example. A private-repository caller may pass an independently provisioned read credential in memory as `token`; it is never read from environment/files, placed in configuration, included in a result, printed or persisted. Injected transports own their own authentication. Private configuration and selected job names can still be sensitive and must stay local unless a separate sharing policy allows them. Public API activation is an explicit outbound-network choice, not implied by opening the dashboard.

The collector does not read error bodies. HTTP 401 becomes `access_denied`; an unclassified 403 becomes `request_refused`, avoiding a false assertion that every 403 is an authorization problem. HTTP 429 or 403 with rate-limit indicators becomes `rate_limited`. Numeric Retry-After or reset headers yield a bounded `retry_after_seconds` hint (1–86,400 seconds); missing/unusable hints remain null. A future scheduler must honor provider limits, apply bounded backoff and account for longer suspensions rather than retry immediately when a capped hint expires. This module does not retry or sleep. HTTP redirects, unknown enums, malformed/duplicate-key/nonfinite JSON, invalid dates and oversized data fail closed with fixed reasons; raw exception text never enters the projection.

## Verification performed

- Baseline `tests/test_module.py`: 12 tests passed before changes and again with the new contracts present.
- `tests/test_github_build_evidence.py`: 16 focused tests passed. Injected fixtures cover default-off behavior, strict configuration, selected-job success versus workflow failure, metadata redaction, wrong bindings, mixed attempts, missing/duplicate jobs, distinct outcomes, unknown states, pagination/truncation, changed pages, rate limits, malformed/oversized data, deadlines, and the fixed GET-only stdlib transport/connection cleanup.
- One bounded **unauthenticated public** collection used the example above. Three GETs returned available/complete/success for run `46377449359`, attempt 1: six jobs examined, five selected jobs retained, no missing/ambiguous jobs. The returned projection passed its JSON Schema. This verifies the new transport and projection against current public metadata; it did not run a workflow or inspect logs/artifact bytes, and it is not a receiver/UI or private-token test.

The public run's skipped publish job is intentionally outside this example's required build/test set. Nothing in the projection establishes publication, artifact digest verification, a passing current branch, or mission completion.

## Small consumer seam and remaining integration

A future source coordinator can explicitly call `collect(validated_config, token=resolved_read_credential)` off the receiver request thread and hand the returned metadata to a dedicated build-evidence store. It must own the scheduler/rate budget, credential lifetime, in-flight cancellation and opt-in configuration. The receiver must independently pin the project/provider configuration digest, assign local receipt/cursor identity, preserve sampled history and reject changed bindings. No remote call belongs in a browser request handler.

Before wiring a read API, define admission and replay for collection-clock regression/future timestamps, stale last-check time, changed selected run/commit, and unavailable samples. Successful history can remain visible as history while a stale current-scope summary becomes unknown. Do not infer freshness merely from terminal success or a recent local read of an old run. Finalize sample identity/deduplication and whether identical rechecks create receipt-only history; these are **not** implemented here.

The existing live adapter can later consume a separate read endpoint, displaying “Selected GitHub build jobs,” commit, bound run/attempt, required-job coverage and last checked. Construct provider links from validated configuration/IDs, never arbitrary returned URLs. Preserve the existing Build verdict visual treatment; missing/disabled/unavailable data keeps its explicit unavailable state. Its KPI must remain separate from mission readiness, requirement acceptance, agent activity, artifact attestation and deployment/publication success.

Remaining acceptance: receiver/journal/schema admission, stale/replay behavior, scheduling and backoff, independent read-route guards, frontend refresh/rendered-state tests, installed-wheel resources, negative private-source qualification and actual opt-in consumer observation. This is an additive capability with minor-release impact when integrated. No package version or packaging entrypoint changed in this slice; main owns versioning and release sequencing. Rollback before wiring is simply leaving the module unused. After wiring, disabling only build collection/view must retain prior evidence and preserve native/proof sources and existing APIs. No GitHub, OpenRig or consumer configuration changes are part of this commit.
