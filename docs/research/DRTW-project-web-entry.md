# DRTW: project-owned Sentinel entry

Date: 2026-11-29 (America/New_York). Consumer: Sentinel companion package.

Question: How can a consuming project inspect its actual served HTML without copying the UI implementation or adding a server?

The installed package already has a small HTML entry, explicit asset routes and a bounded opt-in UNH loader. Python's standard library supplies exclusive file creation, bounded binary reads, file-type checks and SHA256. The installed UNH readiness evaluator checks a bounded project-relative source file for its overlay reference; it explicitly separates this from runtime acceptance. These existing pieces cover the requirement, so no registry package or dependency installation is needed.

## Candidate comparison

Scores are qualitative fit judgments for this scope, not download/CVE measurements. Weighting: security 30%, adoption 25%, compatibility 25%, maintenance 15%, bundle 5%.

| Candidate | Layer | Security | Adoption | Compatibility | Maintenance | Bundle | Weighted fit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Adapt existing explicit Sentinel route with one selected HTML file | Installed package | .95 | 1.0 | 1.0 | .95 | 1.0 | .98 |
| Materialize the existing wheel template using stdlib exclusive file I/O | Platform + installed template | .95 | 1.0 | 1.0 | .95 | 1.0 | .98 |
| Use SimpleHTTPRequestHandler with a project document root | Platform | .40 | 1.0 | .50 | .90 | 1.0 | .67 |
| Add Flask/Jinja application/template routing | Established ecosystem pattern | .75 | 1.0 | .45 | .65 | .35 | .70 |
| Run a consumer wrapper server and proxy the package | Established composition pattern | .40 | .70 | .40 | .35 | .25 | .46 |

## Decision

Adapt the existing route and template together. Materialize only the entry; reuse packaged components, styles, adapters and UNH loader. Its inert template is the real opt-in activation point, not an unused readiness snippet. Read one explicit file at startup and expose input/response hashes for independent inspection. Keep directory contents inaccessible.

Reject the general document root because it broadens filesystem exposure. Reject Flask/Jinja because stdlib and existing routing suffice without runtime dependencies. Reject a wrapper because it adds a second monitor/server and obscures which entry actually renders. No novel rendering, overlay, routing registry or telemetry infrastructure is introduced.

## Integration and verification

1. Materialize a new non-hidden project-relative HTML file; never overwrite.
2. Select it explicitly on the existing monitor process with `--web-entry`.
3. Retain `--unh-overlay` as the separate activation gate.
4. Compare the file and response hashes, then verify actual browser mounting.
5. Let the consumer update its readiness declaration only after its own acceptance.
6. Remove the entry flag to use the installed default; no journal change.

The source reference is an installation-intent signal. No static match, file creation, listening port or successful build is labeled runtime adoption.
