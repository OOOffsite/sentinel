# Preparing a release

This guide covers releases from **OOOffsite/sentinel** to GitHub and the **sentinel-openrig** Python distribution on PyPI. A successful local build does not by itself publish an artifact or establish registry name ownership.

## 0.8.1a0 publication record

**Published on GitHub and PyPI on 2026-12-05 (America/New_York).** Tag
`v0.8.1a0` identifies source `1a303810af2bf379afb586fe4fd0e48e778a742d`,
integrating [PR #6](https://github.com/OOOffsite/sentinel/pull/6) and the
[package-description follow-up #7](https://github.com/OOOffsite/sentinel/pull/7).
[Source CI](https://github.com/OOOffsite/sentinel/actions/runs/47609587795)
and the [final build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/47609595571)
passed. Every installed Python 3.11–3.14 job passed **609 Python and 194 runtime
Node tests**, zero skips. All **305 packaged source/resource files** match both
the tag and source archive.

The [GitHub prerelease](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.1a0)
and [PyPI distribution](https://pypi.org/project/sentinel-openrig/0.8.1a0/) serve
identical checked package bytes. All five initial GitHub asset downloads and both
actual PyPI package downloads match. A fresh official-index, no-cache, core-only
installation passed all six CLI help paths and `pip check`; 305 installed files
matched. Optional extras were qualified by the hosted matrix. The established
scoped OpenBao publishing route supplied credentials only in memory to
noninteractive Twine; no new Trusted Publisher setup or TestPyPI rehearsal is
claimed.

| Checked artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.8.1a0-py3-none-any.whl` | `4311f5e9404dc234fa0d839cef42daaf8ce838e4d788b70cc68c8ce6a1228b92` |
| `sentinel_openrig-0.8.1a0.tar.gz` | `33201f68827abb06a6562e5340a303e5713834656bfa23e27e572d4d904a3b14` |

Receipts: [provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/PROVENANCE.json),
[verification](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/VERIFICATION.md),
[checksums](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/SHA256SUMS),
[publication/download/install record](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/PUBLICATION.json)
and [separate Pages deployment/readback](https://github.com/OOOffsite/sentinel/releases/download/v0.8.1a0/PAGES.json).
The [upgrade guide](release-0.8.1a0.md) and
[gap ledger](../planning/openrig-gap-delivery-ledger.md) retain actual provider,
native owner/proof, consumer-adoption and sustained-capacity qualification gates.
Packaged docs retain their preparation-time state; subsequent wiki updates do
not replace or retag the release artifacts.

## 0.8.0a0 release preparation

**Published on GitHub and PyPI on 2026-12-03 as an alpha prerelease.**
`0.8.0a0` incorporates the changes in the [upgrade guide](release-0.8.0a0.md).
Both registries serve the checked package bytes, and fresh official-index
installation passed. GitHub's latest non-prerelease remains 0.6.0. The [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json)
tracks documentation delivery. Historical records below describe their original artifacts only.

| Publication receipt | UTC timestamp on 2026-12-03 |
| --- | --- |
| GitHub prerelease published | 21:22:35 |
| PyPI wheel uploaded | 21:23:08.289960 |
| PyPI source archive uploaded | 21:23:09.414926 |
| Fresh official-PyPI installation verified | 21:24:43 |

| Release evidence | Status |
| --- | --- |
| Final reviewed source | `ec4994b57e029694dcae4b89d01e0ba115764332`, merged through [PR #2](https://github.com/OOOffsite/sentinel/pull/2); released as `v0.8.0a0` |
| Source CI | [Run 47204639620](https://github.com/OOOffsite/sentinel/actions/runs/47204639620) passed on Python 3.11–3.14 |
| Release build and hosted installed-wheel matrix | [Run 47204695837](https://github.com/OOOffsite/sentinel/actions/runs/47204695837): build and all Python 3.11–3.14 wheel jobs passed; each ran 366 Python and 139 Node tests with zero skips |
| Checked local installed wheel | 366 Python and 139 Node tests passed; independent browser checks 19/19, no CSP violations or console errors |
| Final packaged-source comparison | All 235 packaged source/resource files match the checked local candidate and final source; all 142 non-documentation files match |
| Actual 0.6.0 compatibility | Five isolated phases passed; 110 exercised runtime/schema resources preserve exact candidate equivalence; [scope and limits](release-0.8.0a0.md#direct-upgrade-from-060) |
| Wheel and source archive names/hashes | Checked hosted artifacts listed below; final source/archive/wheel parity passed |
| GitHub prerelease URL and matching asset hashes | [v0.8.0a0](https://github.com/OOOffsite/sentinel/releases/tag/v0.8.0a0), published 2026-12-03 21:22:35 UTC; all five initial asset hashes match |
| PyPI version and matching package hashes | [0.8.0a0](https://pypi.org/project/sentinel-openrig/0.8.0a0/): JSON metadata and actual downloaded wheel/source archive hashes match the checked artifacts |
| Fresh index installation | Official PyPI, no cache, core only: all 235 package files match the final wheel; both core CLI help commands and `pip check` passed at 21:24:43 UTC; extras qualified separately by the hosted matrix |
| Public Pages deployment for the release | See the [Pages deployment receipt](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PAGES.json) for the exact deployed source, workflow and public readback |

| Checked artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.8.0a0-py3-none-any.whl` | `4a558bd2241fbeb1f711567407118932e3d556b1a005c27d762a0fbf00021f9f` |
| `sentinel_openrig-0.8.0a0.tar.gz` | `b0c746710a90bcbd824f5368091f0881db146c21241eb9785476f64097998a5a` |

GitHub now hosts the checked wheel and source archive plus
[provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/PROVENANCE.json),
[verification](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/VERIFICATION.md)
and [checksums](https://github.com/OOOffsite/sentinel/releases/download/v0.8.0a0/SHA256SUMS).
All five initial GitHub asset hashes and both actual PyPI package downloads match the checked
artifacts. Fresh index installation used the official index in an isolated
environment with caching and dependency resolution disabled; optional extras
were not installed by that smoke check. The hosted matrix supplies their
separate qualification. A local site build is not a Pages deployment receipt. Consumer package/resource updates,
configuration migration and live telemetry each require their own owner and
evidence; publication starts no service.

An existing development installation can already report the release version.
Follow the [same-version replacement checks](release-0.8.0a0.md#replacing-a-development-install-with-the-same-version)
to verify the actual interpreter and packaged bytes before the owner switches
a service. A matching version string does not prove artifact equivalence.

Compatibility remains explicit: OpenRig 0.7.21 at
`255fa70888fbcb8f62df3b31c7d3b5e81e2447dc`, exporter commit
`1beecce96befec880a93f60b11d83b44d7347620`, and exporter module SHA-256
`c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`.
Neither the package nor this record supplies a published UNH version pin.
See the [compatibility and rollback guide](release-0.8.0a0.md#compatibility-contract)
before an owned consumer upgrade.

## 0.7.0a0 publication record

Published on **2026-11-30** as an alpha prerelease. Tag `v0.7.0a0` points to
`ea62f1e2e51403549050890115fd6adb4debde98`. GitHub's latest non-prerelease route
still resolves to **v0.6.0**.

| Receipt | UTC timestamp |
| --- | --- |
| GitHub prerelease published | 10:34:09 |
| PyPI wheel uploaded | 10:34:17.477565 |
| PyPI sdist uploaded | 10:34:18.454001 |

- [GitHub prerelease and ten verified assets](https://github.com/OOOffsite/sentinel/releases/tag/v0.7.0a0)
- [PyPI 0.7.0a0](https://pypi.org/project/sentinel-openrig/0.7.0a0/)
- [Source CI](https://github.com/OOOffsite/sentinel/actions/runs/46400210717): passed.
- [Release build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/46400216388): build and all four Linux Python 3.11–3.14 wheel jobs passed.
- Published [acceptance](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/ACCEPTANCE.md), [provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/PROVENANCE.json) and [checksums](https://github.com/OOOffsite/sentinel/releases/download/v0.7.0a0/SHA256SUMS).

| Artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.7.0a0-py3-none-any.whl` | `c92e2df3931a188e600afb1adfe96c1952a42ee8fdbb3b3589a824fe3e442ced` |
| `sentinel_openrig-0.7.0a0.tar.gz` | `440fec0fc9698d52064a590d4c0a467893d386122b14675550ab74029fa32bac` |

All ten GitHub asset digests and both PyPI hashes match the checked artifacts.
The final installed local package passed **153 Python and 117 Node tests**, zero
skips; all **61 runtime files** match the CI wheel byte-for-byte. A fresh isolated PyPI index installation passed `pip check` and both CLI help commands; all 115 packaged source/resource files match the published wheel byte-for-byte.

The final executable headless Chrome run passed **18/18 checks** against that
installed fixture, including source-only updates, Pause/Follow, naturally aged
staleness, clock regression/quarantine, invalid evidence and browser-local
failed-read recovery. Actual 1440-pixel desktop and 390-pixel mobile renders had
no timestamp/title overlap or horizontal overflow. Earlier hook-affected native
browser calls remain unverified; they are not the evidence for this acceptance.
The [prerelease guide](release-0.7.0a0.md) distinguishes real historical public
GitHub metadata from synthetic desktop reports and records the remaining limits.

The separate OpenRig 0.7.21 companion patch passed 104 tests, builds, typecheck
and wide/narrow fixture renders. No live Sentinel/OpenRig pair, real desktop
publisher, real tab hiding, Safari/Firefox, or sustained load is qualified.
Publication does not activate a source or upgrade a consumer. This follow-up
records receipts without replacing the immutable tag or artifacts.

## 0.6.0 publication record

Published on **2026-11-30**, in order: GitHub tag/release at 09:41:13 UTC, then
PyPI package uploads at 09:41:24–26 UTC. Tag `v0.6.0` points to
`601b22950117c41890aca06059fb9b664a04ca89`. This is the minor alpha release for
asynchronous reporting, intake diagnostics, browser recovery and future-clock
recovery; follow-on evidence adapters are outside its scope.

- [GitHub release and artifacts](https://github.com/OOOffsite/sentinel/releases/tag/v0.6.0)
- [PyPI 0.6.0](https://pypi.org/project/sentinel-openrig/0.6.0/)
- [Release build and installed-wheel matrix](https://github.com/OOOffsite/sentinel/actions/runs/46392238372): build and all four Linux Python 3.11–3.14 wheel jobs passed, with 97 Python tests and 85 Node tests, zero skips, and the exact pinned exporter.
- [Published provenance](https://github.com/OOOffsite/sentinel/releases/download/v0.6.0/PROVENANCE.json) and [checksums](https://github.com/OOOffsite/sentinel/releases/download/v0.6.0/SHA256SUMS).

| Artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.6.0-py3-none-any.whl` | `70d437df4259680a357c41524dfc215460620934ad91292707bb75c2c8508ad8` |
| `sentinel_openrig-0.6.0.tar.gz` | `645803ca544c3bbf85cb5b2c47d81f8ddd517e067a265c2c2d7d8c7df691a8a4` |

GitHub and PyPI hashes match the checked build artifacts. Registry metadata
confirms Python 3.11+, Apache-2.0, no Python runtime dependencies and neither file
yanked. A fresh disposable environment installed 0.6.0 directly from PyPI after its
index propagated. `pip check` and both CLI help commands passed, and all 100
packaged source/resource files matched the checked release wheel byte-for-byte.
No consumer service was launched by that installation check.

Independent review passed the tested core scope. The actual PyPI-installed 0.5.0
package verified no-future snapshot/raw-row parity, reopening a migrated journal,
appending rows, and reopening with the new projection. An installed local 0.6.0
candidate on an isolated real OpenRig source verified exporter outage and durable
pending recovery, duplicate retries and checkpoint identity/history preservation.
Browser replay, automatic Follow updates and console results from the subsequently
identified hook-affected session remain unverified. All 47 runtime files in the final CI wheel were byte-identical
to that live-tested candidate; the final wheel also passed the Linux matrix.

The [performance report](../PERFORMANCE.md#060-clock-recovery-measurement) records
the completed 1,291,336-row synthetic comparison, including increased ingest and
snapshot costs. It does not establish sustained capacity, peak WAL requirements
or concurrent exporter timeout behavior. Real hidden-tab behavior, Safari/Firefox
and the optional overlay under COOP were not browser-qualified. No unrelated
consumer was upgraded or restarted. This documentation follow-up records results
without replacing the immutable tag or package artifacts.

## 0.5.0 publication record

Published on **2026-11-30 (America/New_York)**, in order: GitHub tag/release, then PyPI. Annotated tag `v0.5.0` points to `f2174d45144b8754e01a9d433e953c4049f86d86`. This is one minor alpha release; dev1–dev6 remain accurately labeled local development checkpoints.

- [GitHub release, checksums and provenance](https://github.com/OOOffsite/sentinel/releases/tag/v0.5.0)
- [PyPI 0.5.0](https://pypi.org/project/sentinel-openrig/0.5.0/)
- [Exact-source CI](https://github.com/OOOffsite/sentinel/actions/runs/46377450781): passed.
- [Build and installed-wheel verification](https://github.com/OOOffsite/sentinel/actions/runs/46377449359): passed on Linux Python 3.11–3.14 with Node24 and the exact upstream exporter. Each run passed 39 Python and 54 Node tests with no skips. The workflow's publication job was intentionally skipped; its checked artifacts were published through the authorized local token path.

| Artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.5.0-py3-none-any.whl` | `09de30eb5103e8bebd06210cd450d037946874e2bfcb9014bc0236cd28225d86` |
| `sentinel_openrig-0.5.0.tar.gz` | `c16ee12c3ba2ad875abc7986691b05035f35a5e9ab110e0f7cf5687c80adc7c7` |

GitHub and PyPI hashes match the exact downloaded build artifacts. A fresh disposable environment installed 0.5.0 directly from PyPI with no dependencies: `pip check`, both CLI help commands, all 83 packaged source/resource comparisons and file-only entry materialization passed. No consumer monitor was installed or restarted. The combined source also passed a synthetic 12,000-record migration/replay/ingest comparison against 0.4.0; this is bounded parity evidence, not a production load test.

The PyPI credential was obtained through the authorized OpenBao helper and supplied to Twine in memory. No TestPyPI upload or Trusted Publisher configuration is claimed. `PROVENANCE.json` and `SHA256SUMS` preserve the build/test links, commit ancestry, known candidate hashes and final artifact digests. This documentation follow-up does not replace the immutable tagged artifacts.

## 0.4.0 publication record

Published on **2026-11-24**, in order: GitHub tag/release, then PyPI. The annotated `v0.4.0` tag points to commit `9b9222c6b34b39aa1379697951979208e55b774a`.

- [GitHub alpha release and assets](https://github.com/OOOffsite/sentinel/releases/tag/v0.4.0)
- [PyPI 0.4.0](https://pypi.org/project/sentinel-openrig/0.4.0/)
- [Release-commit CI](https://github.com/OOOffsite/sentinel/actions/runs/45475204323): passed on Linux Python 3.11–3.14.
- [Initial Pages deployment](https://github.com/OOOffsite/sentinel/actions/runs/45475301353): succeeded.

Both registries report the same SHA-256 digests as the checked local artifacts:

| Artifact | SHA-256 |
| --- | --- |
| `sentinel_openrig-0.4.0-py3-none-any.whl` | `0c64acf14a3e8ed4b1e974bce5dfd80c519c3f0506da90029b3fcbc394fbb8c2` |
| `sentinel_openrig-0.4.0.tar.gz` | `1f9075a8228fb8d1b257cd47200f44c36f79d5cbadc9ef0012dc32f8f0a602fe` |

A fresh, disposable environment installed `sentinel-openrig==0.4.0` directly from PyPI with no dependencies. `pip check`, both installed CLI help commands, package version, and bundled dashboard resources passed. Local clean-wheel testing also passed the six fixtures on Python 3.11–3.14.

This first publication used a securely injected publishing token. No TestPyPI upload was performed and no PyPI Trusted Publisher configuration is claimed. The tagged artifacts remain immutable; subsequent documentation updates on `main` record publication without replacing those artifacts.

For the 0.6.0 baseline, see [0.6.0 upgrade and acceptance](release-0.6.0.md).

## Current release decisions

| Item | Decision |
| --- | --- |
| Package | `sentinel-openrig` |
| Import package | `atlas_sentinel` (preserved for compatibility) |
| Current package version | `0.8.1a0` (published alpha prerelease) |
| Latest published prerelease | `0.8.1a0` |
| Latest non-prerelease | `0.6.0` |
| License | Apache-2.0, selected by the maintainer |
| GitHub repository | `https://github.com/OOOffsite/sentinel` |
| GitHub Pages | [Published site](https://oooffsite.github.io/sentinel/) |
| Observation contract | `1.1.0` |
| Preserved simulation contract | `1.0.0` |

The original wheel in `dist/` predates public release preparation. Build new artifacts from the final reviewed source; never upload the old wheel merely because its version matches.

## Build and inspect locally

Use an isolated development environment. The following commands install only explicitly selected development/build tools into that environment; the release checker itself never installs or publishes anything.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-release.txt -r requirements-dev.txt '.[mcp,tui,project]'
export SENTINEL_UPSTREAM_PATH=/path/to/reviewed/telemetry-otlp.mjs
export SENTINEL_TEST_NODE=node
python -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.mjs
python -m build --outdir release-dist
python -m twine check --strict release-dist/*
python tools/check_release.py release-dist --require-publishable
```

For complete fixtures, supply Node.js 22/24 and the exporter at commit `1beecce96befec880a93f60b11d83b44d7347620` (SHA256 `c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7`). The tests verify the exact pin; missing input can skip integration fixtures in a local run, so require zero skips for release acceptance. CI downloads and verifies this file explicitly. Install the selected optional extras as well as fixture dependencies: core-only installation does not exercise MCP or Textual. After installing the checked wheel and its extras in a disposable environment, `python tools/check_installed.py` runs the runtime suites using packaged resources; source CI separately checks Pages suites.

Use a new or empty `release-dist` directory for each version. The standard `build` frontend creates an sdist and then builds its wheel from that sdist. Review both artifacts and the checker's SHA-256 digests. The checker verifies version/metadata consistency, absolute PyPI description links, license contents, required runtime resources, archive paths, known local-state exclusions, and both packaged CLI help commands. It uses a disposable extraction directory and does not launch the receiver or an agent.

These are bounded checks, not a comprehensive credential audit, dependency audit, or proof of live interoperability. Inspect the full source distribution before publication. The PyPI description intentionally uses a separate `README.pypi.md` so GitHub-relative images and links do not break on the package index.

The initial release preflight passed clean wheel installation, both installed CLI entry points, `pip check`, and all six fixtures against the installed package on local Python **3.11.15**, **3.12.14**, **3.13.12**, and **3.14.6**. Twine's strict description/metadata check passed for the source archive and wheel. These checks were performed on macOS; they are not claims of Windows testing or live OpenRig compatibility. The workflow repeats installed-wheel fixtures on Python 3.11–3.14 using Linux runners before allowing publication.

## Configure publication

Before publication:

1. Create or verify the exact `OOOffsite/sentinel` repository and its ownership, then review the initial files before pushing. Do not include local configuration, runtime journals, checkpoints, caches, credentials, or workstation-specific instructions.
2. Confirm ownership or availability of `sentinel-openrig` separately on PyPI and TestPyPI. A missing public package page is not a reservation.
3. Choose the authorized publication path: GitHub Actions with Trusted Publishing, or a local upload using a securely injected token. OIDC configuration is required for the workflow path, not for a separately authorized local upload.
4. For the workflow path, create GitHub environments named `testpypi` and `pypi`; configure required reviewers and restrict deployment tags to reviewed release tags. Register a Trusted Publisher with owner `OOOffsite`, repository `sentinel`, workflow `release.yml`, and the matching environment. For a first release, use the index's pending publisher flow. Repository environment protection is external configuration; the YAML file cannot establish that it exists.
5. Enable two-factor authentication on maintainer accounts and review organization permissions. Never add an API token to the repository, command-line arguments, generated documentation, or release logs.

Follow the official [PyPA publishing guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/) and [PyPI Trusted Publisher setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/). First releases use [creating a project with a Trusted Publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

## Publish the same checked artifacts

Create the reviewed version tag and GitHub release first, attaching the checked wheel, source archive, and their SHA-256 checksum file. Identify `0.8.0a0` as an alpha prerelease; use the reviewed package version and preserve its development-status metadata.

Then upload those same two package files to PyPI. A local release runner may retrieve an authorized publishing token from a secret manager and pass it to Twine through the child process environment (`TWINE_USERNAME=__token__`, `TWINE_PASSWORD` supplied in memory). Do not print the token, place it in shell history, save it to `.pypirc`, or include it in public evidence. Run Twine noninteractively so failures cannot hang on credential prompts.

Upload only the `.whl` and `.tar.gz` files. Checksum files and verification reports belong in GitHub release assets or local evidence, not a PyPI upload glob. Verify the published version and file digests through PyPI metadata, then test a fresh installation from the index. A successful upload response alone is not the same evidence as a successful consumer installation.

## Review the manual workflow

The **Prepare or publish Python release** workflow runs only through `workflow_dispatch`. Its default target, **build-only**, runs fixtures, builds artifacts, checks metadata and packaged commands, uploads review artifacts to the workflow run, and tests the installed wheel across Python 3.11–3.14. It does not upload to an index.

Publication targets are **testpypi** and **pypi**. Both require the selected ref to be the exact reviewed version tag, such as `v0.8.0a0`, and the workflow to run in the approved repository. The build and installed-wheel test jobs have no index credentials. Only the separate publication job receives `id-token: write`, uses the selected environment, and downloads the artifacts checked by the build job after the full Python matrix passes.

Use TestPyPI for the first complete publication rehearsal. Verify installation from the uploaded artifact in a disposable environment, both commands, package resources, and README rendering. PyPI and TestPyPI have separate accounts, project ownership, and publisher configurations.

Production publication is a separate explicit selection after review. Tags and version numbers are not approval substitutes. Do not use a production release to test upload configuration; index filenames cannot simply be replaced after upload.

## Release evidence and remaining gates

Record the reviewed Git commit, matching version tag, artifact hashes, fixture results, TestPyPI installation result, and workflow run URL. Update [the changelog](../../CHANGELOG.md) and [status](../STATUS.md) with what actually happened. Add registry/build/deployment badges only when their targets exist and their meaning is accurate.

For 0.8.0a0, qualify the actual artifacts with the optional extras and new
contracts: namespace isolation and exporter-compatible paths, guided setup and
resource ownership, MCP legacy/shared routing, receipt 1.1, and offline epoch
migration/recovery. Preserve every earlier release's evidence under its original
version. TestPyPI rehearsal status, if unused for this release, remains explicit
rather than being inferred from a prior upload.

Normal consumer upgrades preserve the original configuration and journal unless
bindings are intentionally changed. A committed binding epoch requires an
epoch-aware receiver and explicit operational-config selection; reverting only
the package cannot reopen it with an older binary. Keep rollback and migration
instructions with the exact distributed artifacts. Source, install, resource,
configuration, migration and live-observation receipts are separate outcomes.

The 0.6.0 core passed the isolated real OpenRig 0.7.21 exporter/backend checks
described above with exporter commit `1beecce96befec880a93f60b11d83b44d7347620`.
That scope does not qualify every installed OpenRig version or deployment.
Consumer-specific materialization and adoption, remote security, retention and
sustained capacity remain independent validation work. Publishing an alpha
package does not complete those gates.

Use the [GitHub Pages guide](github-pages.md) for the static documentation site. Its deployment does not expose or start Sentinel's local receiver.
