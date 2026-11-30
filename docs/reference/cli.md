# CLI reference

The installed package exposes two commands. The source equivalents are `python tools/sentinel.py` and `python tools/bootstrap.py`.

## sentinel-openrig

| Command | Required arguments | Optional arguments | Effects |
| --- | --- | --- | --- |
| `init` | `--config`, `--namespace`, `--project-id`, `--title`, `--roster` | `--ttl` (90 seconds) | Creates a new config; no overwrite. |
| `bind` | `--config`, `--node`, `--seat` | None | Adds a unique verified identity binding. |
| `serve` | `--config`, `--db` | `--port` (8766), `--unh-overlay`, `--public-origin`, `--web-entry`, `--evidence-config` | Starts the foreground loopback receiver and read UI; optional source collection requires explicit configuration. |
| `materialize-entry` | `--output` | None | Creates a new project-owned HTML entry; no overwrite or runtime start. |

TTL must be 10–600 seconds. Bindings are immutable per journal configuration; stop the receiver and plan configuration/journal migration before changing identity. `bind` refuses reused nodes or seats.

`--web-entry` selects one bounded, regular UTF-8 HTML file created with `materialize-entry`. Assets remain packaged; no directory is exposed. The default is the installed entry. See [project-owned web entry](../guides/project-web-entry.md) for the exact inert integration hook, source/response hashes and adoption boundaries.

### Optional evidence sources — available since 0.7.0a0

`--evidence-config FILE` selects a separate strict JSON configuration; it does not
replace `--config`. Its `project_id` must exactly match the receiver's existing
project. Without the option, no source coordinator starts and no GitHub request or
desktop file read occurs. `/api/v3/evidence` and `/api/v3/events` return a guarded
404, while `/api/v3/coverage` remains available. Coverage and event routes accept
no query parameters. See the [v3 API](api.md#optional-evidence-and-coverage--available-since-070a0).

GitHub intervals and TTLs satisfy `180 <= interval_seconds <= ttl_seconds <= 86400`.
Desktop intervals and TTLs satisfy `5 <= interval_seconds <= ttl_seconds <= 600`,
and desktop TTL is at least 10 seconds. An empty `sources` object explicitly
selects no providers; it differs from omitting the evidence configuration, which
disables the evidence/event routes entirely.

#### Synthetic configuration validation without activation

Save this **synthetic** object as a new `evidence-config.json` in a scratch
directory. Its numeric IDs, zero commit and example names are format-valid
placeholders, not a real repository/run binding. The validation below makes no
network request, reads no desktop report and starts no receiver. Replace every
binding with independently verified values before any intentional activation.

```json
{
  "schema_version": "1.0.0",
  "project_id": "sentinel-example",
  "sources": {
    "github": {
      "interval_seconds": 300,
      "ttl_seconds": 900,
      "config": {
        "schema_version": "1.0.0",
        "enabled": true,
        "project_id": "sentinel-example",
        "repository_id": "1",
        "owner": "example-org",
        "repository": "example-repo",
        "commit_sha": "0000000000000000000000000000000000000000",
        "workflow_id": "2",
        "workflow_path": ".github/workflows/example.yml",
        "event": "workflow_dispatch",
        "run_id": "3",
        "required_jobs": ["build"]
      }
    }
  }
}
```

With the reviewed candidate installed in the active environment, validate that
separate file using its existing Python function:

```bash
python - <<'PY'
import json
from pathlib import Path
from atlas_sentinel.tools.evidence_sources import validate_config
from atlas_sentinel.tools.native_evidence import strict_object

value = json.loads(Path("evidence-config.json").read_text(),
                   object_pairs_hook=strict_object)
validate_config(value, "sentinel-example")
print("Configuration shape and project binding validated; no source activated.")
PY
```

For an intentionally activated consumer, the reviewed invocation adds
`--evidence-config evidence-config.json` to its existing `sentinel-openrig serve`
command. That action starts configured collection; validation alone does not.
The [GitHub binding design](../design/github-build-evidence.md) explains exact
repository/commit/workflow/run/job selection and distinguishes selected jobs from
workflow or release success. The receiver does not look up credentials or accept
credential fields in this file.

#### Desktop file and publisher boundary

A desktop source entry supplies `interval_seconds`, `ttl_seconds` and a `config`
object with exactly `project_id`, `host_id`, `epoch_id`, `policy_sha256`,
`thread_ids` and `snapshot_path`. The project must match the receiver, one or two
thread UUIDs are explicitly selected, and the local path must be an absolute
regular-file path accepted by the secure reader. Configure real private paths
locally; do not publish them with this guide or put them in the public JSON example.

The source file is a trusted publisher's `sentinel.desktop-evidence-source/1`
wrapper containing project/host/epoch/policy binding, `observations` and
`observations_sha256`. The SHA-256 digest covers the observations array serialized
with Python's `json.dumps(observations, sort_keys=True, separators=(",", ":"),
allow_nan=False)` and UTF-8 encoding, including its default ASCII escaping.
Its bounded observations use
the supported versioned desktop publisher format, source `codex.wait_threads`, an explicit collector
capture time/precision, and the selected thread/latest-turn metadata. This is the
input file contract; [desktop-evidence.schema.json](../../contracts/desktop-evidence.schema.json)
describes the normalized output, not an arbitrary file the reader will accept.

The publisher must already supply that bounded, identity-bound report. Sentinel
does not call the desktop API, gather screen or terminal content, launch a
publisher, or verify worker-process liveness. Integrity hashes detect mismatched
content; they do not authenticate an untrusted publisher or create a security
boundary between local users. Filesystem/binding validation and stale/future
capture handling preserve this narrower trust model. See the
[prerelease guide](../guides/release-0.7.0a0.md) for remaining acceptance work.

## sentinel-project

| Command | Arguments | Effects |
| --- | --- | --- |
| `validate` | Project manifest path | Validates declarations and references. |
| `prepare` | Manifest, `--repo`, `--output`, `--namespace` | Prints a plan. |
| `prepare --apply` | Same required arguments | Creates isolated resources after approval. |

Preparation options: `--fleet pilot` (default) or `full`; `--port` overrides the manifest. Output must be new and separate from a clean Git checkout. Preparation never launches agents.

## Skill projection

`python tools/project_skill.py --rig-dir PATH` plans resource projection. `--apply` copies the shared read-only monitor skill into generated agent resources. Do not run projection during live launches; preserve generated resources before changes.

Use `--help` on the installed version for exact syntax. See [getting started](../guides/getting-started.md), [project setup](../guides/project-setup.md), and [operations](../guides/operations.md).
