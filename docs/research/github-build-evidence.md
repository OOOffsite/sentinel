# DRTW: GitHub build evidence for Sentinel

Date: 2026-11-30. Status: **source qualification and proposed integration only; no collector, receiver projection, or UI feature implemented or accepted.** Consumer: Sentinel's optional build-result view. Scope: GitHub.com public documentation and one explicitly selected public repository/commit; no provider changes, workflow execution, credentials inspection, or artifact downloads.

**Recommendation: adapt GitHub Actions' existing read APIs.** GitHub already produces repository-, commit-, workflow-, run-, attempt-, and job-bound execution results. A future optional Sentinel adapter can project those facts without constructing another build runner. GitHub Checks is useful complementary evidence for selected third-party producers. Neither is an OpenRig mission outcome or a replacement for project-proof readiness.

This narrows the [compatibility plan's build-producer gap](../design/openrig-compatibility-refactor-plan.md): no generic CI producer was qualified **inside the reviewed OpenRig surfaces**; an external standard provider exists and is demonstrated below. Available source does not mean wired feature. This clarification creates no new release gate for an unwritten integration.

## DRTW search and candidates

The six layers were scoped to reuse for this source question:

1. **Installed/project dependencies:** Sentinel declares no third-party Python runtime dependencies; its Node dependency pins the OpenRig telemetry exporter. Neither is a GitHub CI reader. The installed `gh` executable provided the bounded metadata reads below.
2. **Platform/runtime:** Python's HTTPS/JSON facilities can read the documented REST API without an SDK. GitHub provides the execution, identifiers, pagination, and result model; Sentinel would supply only binding, normalization, retention, and display.
3. **Skills:** the installed DRTW skill supplied this evaluation method; release/CI workflow skills are operational guidance, not machine-verifiable build producers. No skill was treated as result evidence.
4. **Community registries:** inspected PyPI metadata for `PyGithub` 2.10.0 (Python >=3.10) and npm metadata for `@octokit/rest` 22.0.1 (Node >=20). Both are existing API clients, not additional execution authorities. No package installed; no dependency/CVE audit performed.
5. **Established contracts:** Actions run/job APIs, Checks, commit statuses, artifact metadata, and attestations were reviewed in official documentation. Exact public metadata was read using `gh api --method GET`.
6. **Novel code:** another runner or an inferred mission-to-build verdict is unnecessary. A narrow optional adapter remains prospective work after its contract and activation are separately agreed.

Scores are comparative scope-fit judgments on a 1–5 scale, **not measured downloads, security certification, or maintenance statistics**. Weights: security/minimum privilege 0.30, adoption/standard-provider fit 0.25, compatibility 0.25, maintenance 0.15, dependency footprint 0.05. Registry metadata establishes availability; it does not establish an audited supply chain.

| Rank | Candidate | S | A | C | M | B | Weighted | Benefit / limitation |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Actions REST through Python stdlib | 4 | 5 | 5 | 5 | 5 | 4.70 | Exact run/attempt/job evidence; no runtime SDK. Requires bounded HTTP, pagination, and normalization work. |
| 2 | Installed `gh api` for scoped collection | 4 | 5 | 4 | 5 | 3 | 4.35 | Existing credential and API handling; demonstrated here. Adds executable/user-auth dependency; not automatically suitable for a packaged receiver. |
| 3 | Checks REST for selected producer apps | 4 | 5 | 3 | 5 | 5 | 4.20 | Standard app-attributed checks; external services supported. A check alone does not supply an Actions attempt or prove that a build command ran. |
| 4 | Legacy commit-status REST | 4 | 5 | 2 | 5 | 5 | 3.95 | Reuses existing external CI contexts. Weaker execution binding; empty combined status is `pending`, not build failure. |
| 5 | `@octokit/rest` SDK | 3 | 4 | 3 | 4 | 2 | 3.35 | Existing pagination/API client in Node. Introduces dependencies and a different collector runtime; not needed for this bounded Python design. |
| 6 | `PyGithub` SDK | 3 | 3 | 4 | 3 | 2 | 3.20 | Python API client with broad coverage. Adds runtime dependencies and a broad abstraction for a small read surface. |

**Decision implemented in 0.7.0a0:** candidate 1 for the optional collector; candidate 2 for present operator research; candidate 3 where a specifically configured non-Actions producer needs support. Defer SDK adoption until real adapter complexity justifies it. Do not use candidate 4 as an Actions aggregate.

## Exact inspected repository evidence

Subject: [`OOOffsite/sentinel` at `f2174d45144b8754e01a9d433e953c4049f86d86`](https://github.com/OOOffsite/sentinel/commit/f2174d45144b8754e01a9d433e953c4049f86d86), repository ID `1470733947`. These are provider-reported metadata observed on 2026-11-30, not a new execution or an independent reproduction of the jobs.

| Workflow run | Binding and observed result |
| --- | --- |
| [46377449359](https://github.com/OOOffsite/sentinel/actions/runs/46377449359) | Workflow ID `429491228`, `.github/workflows/release.yml`, `workflow_dispatch`, `main`, attempt 1, completed/success. Started 07:55:21Z; updated 07:56:16Z. |
| [46377450781](https://github.com/OOOffsite/sentinel/actions/runs/46377450781) | Workflow ID `429491226`, `.github/workflows/ci.yml`, push on `main`, attempt 1, completed/success. |
| [46377701626](https://github.com/OOOffsite/sentinel/actions/runs/46377701626) | Same CI workflow, push on `v0.5.0`, attempt 1, completed/success. It is a distinct run even though its commit matches the main-branch run. |

All three returned the exact subject SHA and matching repository/head-repository IDs. The release attempt's six jobs were read from the **attempt-specific** endpoint:

| Job ID | Job | Provider conclusion |
| --- | --- | --- |
| `141708210950` | `build` | success |
| `141708377105` | `test-wheel (3.11)` | success |
| `141708377010` | `test-wheel (3.12)` | success |
| `141708377099` | `test-wheel (3.13)` | success |
| `141708377075` | `test-wheel (3.14)` | success |
| `141708567533` | `publish` | **skipped**; no returned steps |

The build job reports successful steps named “Build source distribution and wheel” and “Verify artifact contents and packaged CLI.” Each wheel job reports success for “Run fixtures against the installed package.” The [workflow definition at the same commit](https://github.com/OOOffsite/sentinel/blob/f2174d45144b8754e01a9d433e953c4049f86d86/.github/workflows/release.yml) defines those operations and conditions publication on the selected target. This supports “GitHub reports this configured build and wheel validation succeeded.” Workflow success alone does **not** support “this run published to PyPI”; the publish job was skipped. No statement about a separate publication path follows from that skipped job.

Additional observations:

- The commit's Checks endpoint with `filter=all` returned 14 check runs, all attributed to GitHub Actions app ID `15368`, slug `github-actions`: eight CI jobs and the six release jobs. These overlap Actions evidence; they are not 14 additional independent builds. The release jobs' `check_run_url` links identify their corresponding checks.
- The legacy combined-status endpoint returned `state: pending`, `total_count: 0`, and `statuses: []`. That is consistent with its documented empty-state rule and does not contradict the successful Actions jobs.
- Release artifact metadata returned one unexpired `python-distributions` artifact, ID `15357091915`, associated with run `46377449359` and the subject SHA. Its API digest was `sha256:4340567a73fa725b7d1ff94a09f3b98684becb8652427c4f5fc2695ebd484585`; expiry was 2026-12-14T07:55:43Z. This is artifact metadata, not independently verified wheel bytes or an attestation. The response does not establish a per-artifact run attempt by itself.

Exact GET inventory, each with `per_page=100` where applicable:

```text
/repos/OOOffsite/sentinel/actions/runs?head_sha=f2174d45144b8754e01a9d433e953c4049f86d86
/repos/OOOffsite/sentinel/commits/f2174d45144b8754e01a9d433e953c4049f86d86/check-runs?filter=all
/repos/OOOffsite/sentinel/commits/f2174d45144b8754e01a9d433e953c4049f86d86/status
/repos/OOOffsite/sentinel/actions/runs/46377449359/attempts/1/jobs
/repos/OOOffsite/sentinel/actions/runs/46377449359/artifacts
```

Returned totals were respectively 3, 14, 0, 6, and 1; all returned rows were inspected. No second page was needed for those totals. No broader repository inventory, messages, logs, annotations, runner details, artifact contents, or attestation lookup was inspected.

## Binding and interpretation contract for a future adapter

| Boundary | Required qualification |
| --- | --- |
| Sentinel project → repository | Explicit local project/provider binding, provider host, immutable repository ID, and expected owner/name. Names and remotes are discovery hints, not authorization or stable identity. Repository transfer/rename requires revalidation; a recreated repository with the same name must fail the ID check. |
| Repository → subject | Full exact commit SHA plus repository/head-repository identity. State whether the requested subject is a pushed commit, PR head, or merge result. Never substitute the current branch/tag tip for the commit originally reviewed. |
| Subject → workflow | Selected workflow ID/path, event, expected job set, and reviewed workflow definition/ref. A workflow's name or a badge alone is insufficient. An explicit checkout override or reusable workflow may change what code executes; report that provenance separately instead of equating every `head_sha` with all executed source. |
| Workflow → execution | Run ID and **run attempt**; retain run number only as display metadata. Match returned SHA and workflow ID on every read. Same commit can have several legitimate runs/events. Selection policy must be explicit, not “whichever success is newest.” |
| Execution → jobs | Attempt-specific job endpoint, job ID, returned run/attempt/SHA, configured logical job/matrix membership, status/conclusion and timestamps. Preserve multiple jobs with the same display name. Verify the actual configured build/test job, not merely an enclosing workflow's conclusion. |
| Job → check | Use returned check URL/ID and suite/app identity. Prefer Actions as the canonical record when both represent the same job; checks from other apps remain separately attributed. Do not join by name or timestamp. |
| Artifact → execution | Artifact ID, digest, repository/SHA/run linkage, retention state; attempt linkage needs additional verified evidence. An uploaded file can predate or differ from the configured build. A digest alone does not identify who built it or which tests ran. |
| Evidence → display | Keep provider result, collector observation time, collection completeness, local receipt time, and subject freshness separate. A stored historical success does not become a failure when polling stops, but it cannot certify the current branch or a newer attempt. |

GitHub's [event documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) distinguishes the pull-request merge commit used by default from `pull_request.head.sha`. `pull_request_target` has a different base-context subject. Fork head repositories must not be silently rebound to the base repository. The present fixture covers push and manual dispatch only, not PR or merge-queue behavior.

Preserve the provider's status and conclusion, then derive a **scoped** display state:

- `completed` + `success` is a reported success for that selected execution/job. Aggregate success requires the explicitly expected build/test coverage, not merely “all returned rows succeeded.” Missing jobs cannot make an empty set green.
- `failure` and `timed_out` are distinct negative terminal outcomes. Preserve `cancelled`, `action_required`, `neutral`, `skipped`, and `stale` as their own non-success outcomes; a skipped build did not execute. Do not silently translate these into either successful execution or a generic failure.
- Queued/running/waiting/pending/requested states describe progress, not a terminal result. Null conclusion, unknown enum, malformed binding, missing data, partial reads, permission failure, and transport failure must remain unknown/unavailable/partial with a bounded reason.
- An app can publish a successful check without being a build runner. A selected third-party check/status is an assertion by that producer until its execution contract is qualified.
- A build result can inform a separately bound proof requirement only through an explicit policy. It must never increment “missions complete,” infer agent ownership, or replace current proof readiness.

## Pagination, re-runs, freshness and missing evidence

[Runs](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository) support `head_sha` filtering, pages up to 100, and a documented maximum of 1,000 results for each filtered search. [Checks by ref](https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference) default to `filter=latest`, and restrict results to the 1,000 most recent check suites when there are more. Complete traversal then requires suite enumeration and per-suite check reads. The check-create documentation also describes deletion of older same-name checks past its retention limit. “No returned record” is not proof that nothing ran.

Follow documented `Link` pagination within the configured provider/repository boundary, with page/row/byte/time budgets. Mark truncation explicitly. Pages and separate endpoints are not an atomic snapshot: record the collection interval and re-read the selected run's attempt/status after collecting jobs; discard or label a mixed observation when it changed. A count is only over the selected complete scope, never all historic builds.

[Job lists](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run) default to latest execution; `filter=all` includes older attempts. Prefer the [attempt endpoint](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt). [Re-runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) reuse the original SHA/ref, can rerun a subset and its dependants, and can reuse outputs from jobs not rerun. Preserve earlier attempts and reused-output provenance. A previous successful attempt must not conceal a newer in-progress/failed attempt; equally, a partial rerun must not be falsely described as re-executing every successful job. This study did not exercise a rerun fixture.

Persist samples with independent observation/receipt anchors if replay is later added; never replace history with mutable “latest” rows. Deduplicate unchanged provider observations using bound IDs plus state/version/timestamps, not job names. Polling is a sampled view and cannot promise to capture every transition. Keep a historical result available with “last checked” context when the API is unavailable, while the current-scope summary becomes stale/unknown.

Respect [primary and secondary rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api#exceeding-the-rate-limit): 403 can be throttling rather than permission denial; 429, `retry-after`, and reset headers require bounded backoff. Unauthenticated public access has a documented 60-request/hour primary limit. Do not attach GitHub polling to the local dashboard's 10-second refresh. Use a separate rate-budgeted collector/cache, conditional reads where supported, request deadlines, and bounded retries. A failed page must not be interpreted as successful empty coverage.

## Permissions and privacy

Public read endpoints can be used without adding a provider writer. For private repositories, select only the explicitly configured repository and the least read permissions supported by the chosen token type: Actions read for run/job/artifact metadata; Checks read for the Checks reader; Commit statuses read only if that source is enabled. Repository source reads need their own Contents qualification. The inspected [fine-grained PAT permission table](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens#repository-permissions-for-actions) confirms Actions read endpoints. The inspected Checks HTML specifically lists GitHub App user/installation tokens for fine-grained access with Checks read; do not assume a fine-grained PAT supports it. Classic private-repository token scopes can be broader, so they are not the preferred default merely because an operator already has one.

Keep credentials out of module config, journals, responses, exported receipts, URLs and browser code. Resolve an independently provisioned read credential only in the optional collector; do not reuse or widen the OpenRig source identity/checkpoint. A future GitHub reader adds explicit outbound-network scope to Sentinel's otherwise local workflow, so activation and host/repository allowlists must be visible and opt-in. This research used existing `gh` access without inspecting or changing it; it did not qualify a deployed credential policy.

Store only bounded identifiers, allowlisted states, timestamps, scope/version and validated provider links needed for the view. Exclude logs, check annotations/output, commit messages, actor identities, runner names/labels, environment values and artifact contents by default. Even repository/workflow/job names can reveal private projects: keep private bindings local and use pseudonymous IDs in shared views. GitHub-provided names, descriptions and `details_url`/`target_url` are untrusted content; render as text, validate link destinations, and never fetch an arbitrary returned URL with an authorization header. Unknown fields and enums must not expand the collector's privacy surface.

## Artifact provenance is a separate claim

[Artifact metadata](https://docs.github.com/en/rest/actions/artifacts#get-an-artifact) supplies storage identity, digest and expiry; it does not prove application correctness, publication, or that the artifact is the exact file later deployed. The inspected release workflow uploaded an artifact, but this study downloaded no bytes and verified no digest.

[Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations#verifying-artifact-attestations) can bind a digest to signed source/workflow provenance. GitHub explicitly warns that attestations must be verified and do not guarantee artifact security. A future verifier needs the exact subject digest and expected signer/repository/workflow/ref policy. Successful signature verification, successful CI execution, successful publication, and mission acceptance are four separate facts. No attestation presence, signature, or release-byte chain was checked here; adding signing or workflow write permissions is outside this proposal.

## Optional integration seam and rollback

If separately authorized, introduce an independent build-evidence configuration and envelope/projection with explicit provider/repository/commit/job policy. Keep the original exporter pin, native evidence 1.0, project-proof schema and existing snapshot/stream shapes unchanged. Proposed file seams are a separate collector module, a separate receiver/store module and strict contracts; the existing `tools/sentinel.py` routing and `web/assets/live-adapter.js` can consume the new projection without placing remote requests in UI handlers. These are design suggestions, not assigned implementation files or accepted API names.

The selected-job path shipped in 0.7.0a0; its [implementation](../design/github-build-evidence.md) and [release acceptance](../guides/release-0.7.0a0.md) supersede the integration proposal below. The original research is retained as a dated decision record. A future panel can say “GitHub build: success, commit …, run … / attempt …, last checked …,” and distinguish required jobs, skipped jobs and incomplete coverage. It must retain the current visual design and the separation from fictional simulation.

Before activating that feature, qualify wrong-repository/same-name cases, wrong SHA, PR head versus merge SHA, duplicate job names, matrix coverage, partial reruns, skipped build, null/unknown conclusions, pagination limits, job/run changes mid-read, deleted/expired results, rate limits, private-data redaction, replay and feature-off compatibility. These are prospective adapter acceptance conditions, **not blockers for the existing release**. Rollback disables only this collector/view, retains its provenance history, and restores the existing unavailable build state without affecting OpenRig or proof collection.

## Exact documentation coverage and limits

Official pages fetched on 2026-11-30 through GitHub Docs' article-body endpoint; hashes and raw responses are retained in the ignored research receipt. Only the sections below were reviewed, not all operations on each REST page. The published API examples currently name `X-GitHub-Api-Version: 2026-03-10`; the `gh` reads above did not explicitly pin that header. An implementation must choose and test its API version rather than assuming research-day docs equal a deployed contract.

| Source | Inspected sections / purpose |
| --- | --- |
| [Workflow runs](https://docs.github.com/en/rest/actions/workflow-runs) | Repository run list, filters/result limit and returned identity/status schema; specific attempt endpoint. Mutation/log operations unreviewed. |
| [Workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs) | Get job schema, attempt-specific list, latest/all list semantics and pagination. Log contents unreviewed. |
| [Check runs](https://docs.github.com/en/rest/checks/runs) | Read endpoints, app/suite attribution, latest/all and suite limit; creation retention note and rerequest semantics. HTML fine-grained read-permission section inspected separately. No write operation used. |
| [Commit statuses](https://docs.github.com/en/rest/commits/statuses) | Intro/context model and combined-status empty/pending/success rule; historical per-context limit. |
| [Artifacts](https://docs.github.com/en/rest/actions/artifacts) | Run artifact list and artifact identity/digest/expiry schema; download expiry/Gone limitation. No archive read. |
| [Re-runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) | Opening contract: original SHA/ref, subset/dependant reruns and reused outputs. UI/CLI mutation instructions are not authorization. |
| [Attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) | Full conceptual page: provenance claims, public/private signing model and verification warning. No verification performed. |
| [Pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api) | Link-header traversal and page semantics. |
| [Rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) | Public/authenticated primary limits, response headers, primary/secondary exhaustion handling. |
| [Workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) | Pull-request SHA/ref and checkout explanation, fork/base distinction and target-event caveat. Other events were not comprehensively reviewed. |
| [Fine-grained PAT permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens) | Actions read and Commit statuses read endpoint rows only; not a token audit. |
| [GitHub CLI API manual](https://cli.github.com/manual/gh_api) | Explicit GET, hostname and pagination options; supplying fields otherwise defaults to POST. |
| [PyGithub metadata](https://pypi.org/pypi/PyGithub/json), [Octokit metadata](https://registry.npmjs.org/%40octokit%2Frest/latest) | Current version/runtime/project/dependency metadata only; no downloads, popularity claim, audit or execution. |

This is one public repository, one SHA, three current attempt-1 runs and one selected attempt's jobs/artifact metadata. Private repositories, GitHub Enterprise, PR/merge-queue runs, third-party check producers, reruns, inaccessible/deleted records, attestations and hostile provider payload fixtures remain unqualified. No mission outcome, upstream upgrade, consumer deployment, or CI integration is inferred.
