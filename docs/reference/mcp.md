# MCP tools and resources

Optional interface introduced in 0.8.0a0; see [installation and limits](../guides/mcp.md),
[architecture](../design/mcp-architecture.md) and [verification](mcp-verification.md).
The published 0.8.1a0 alpha adds four tools for hooks, tasks, fleet and recovery;
the original seven and existing v1/v2/v3 HTTP contracts are unchanged. See the
[release record](../guides/release-0.8.1a0.md) for qualification and publication.

## Tools

| Tool | HTTP data contract | Arguments |
| --- | --- | --- |
| `sentinel_status` | [status](../../contracts/status.schema.json), `/api/v1/status` | `{}` |
| `sentinel_roster` | [roster](../../contracts/roster.schema.json), `/api/v1/roster` | `{}` |
| `sentinel_snapshot` | [snapshot v2](../../contracts/snapshot-v2.schema.json), `/api/v2/snapshot` | Optional `at`: legacy observation cursor. |
| `sentinel_history` | [history](../../contracts/history.schema.json), `/api/v1/history` | `after` defaults to 0; `limit` defaults to 100 (1–500). |
| `sentinel_intake` | [intake](../../contracts/intake.schema.json), `/api/v2/intake` | `{}` |
| `sentinel_coverage` | [coverage](../../contracts/coverage-v3.schema.json), `/api/v3/coverage` | `{}` |
| `sentinel_evidence` | [independent evidence](../../contracts/evidence-v3.schema.json), `/api/v3/evidence` | Optional `at`: independent evidence revision. |
| `sentinel_hooks` (since 0.8.1a0) | [hook receipts](../../contracts/hook-evidence.schema.json), `/api/v3/hooks` | Optional `limit`: 1–250, default 100; current metadata only. |
| `sentinel_tasks` | [task snapshot](../../contracts/task-evidence-snapshot.schema.json), `/api/v4/tasks` | Optional `at`: independent task revision. |
| `sentinel_fleet` | [fleet snapshot](../../contracts/fleet-snapshot.schema.json), `/api/v4/fleet` | Optional `at`: independent rig/resource revision. |
| `sentinel_recovery` | [recovery snapshot](../../contracts/recovery-history-snapshot.schema.json), `/api/v4/recovery` | Optional `at`: independent manager receipt revision. |

All inputs are closed objects: unknown fields are rejected. Cursors must be JSON
integers between 0 and 9007199254740991; strings, booleans, integral floats and
negative values are rejected. Omit optional `at` for current projection; `null`
is not a cursor. The receiver can reject a revision beyond its retained range.
No tool accepts a URL, file path, credential, prompt, command or source configuration.

Tools advertise `readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true`, `openWorldHint: false`. These hints describe this fixed,
local, nonmutating surface; they are not permission grants. Read results can
change with time and source updates.

## Receiver modes

Mode is selected once using `--mode legacy` (default) or `--mode shared`. The
original seven tool names, arguments and success/error envelopes stay unchanged;
0.8.1a0 adds `sentinel_hooks`, `sentinel_tasks`, `sentinel_fleet` and `sentinel_recovery`. Shared
mode adds `/namespaces/<id>` after the API version; it never changes namespace
per call or falls back to a legacy route. Both modes retain coverage identity,
nested identity, schema, deadline and receiver-epoch checks.

| Tool | Shared path | Shared source support |
| --- | --- | --- |
| `sentinel_status` | `/api/v1/namespaces/<id>/status` | Existing status projection. |
| `sentinel_roster` | `/api/v1/namespaces/<id>/roster` | Declared roster only. |
| `sentinel_history` | `/api/v1/namespaces/<id>/history` | Independent namespace journal/cursor. |
| `sentinel_snapshot` | `/api/v2/namespaces/<id>/snapshot` | Existing v2 wrapper; unchanged v1 observation plus native waiting/retained state. |
| `sentinel_coverage` | `/api/v3/namespaces/<id>/coverage` | Namespace-bound identity, counters and process epoch. |
| `sentinel_intake` | `/api/v2/namespaces/<id>/intake` | Since 0.8.1a0: namespace-attributed completed request outcomes. |
| `sentinel_evidence` | `/api/v3/namespaces/<id>/evidence` | Since 0.8.1a0: configured independent sources; 404 when disabled. |
| `sentinel_hooks` | `/api/v3/namespaces/<id>/hooks` | Since 0.8.1a0: configured project-local metadata; 404 without an explicit hook directory. |

The original `/api/v1/namespaces/<id>/snapshot` remains v1 for existing consumers;
MCP never presents that body as v2. Neither the preserved one-frame v1 event
endpoint nor the new sustained v2/v3 streams is forwarded over MCP. Routing and
identity checks are not tenant authentication. Source-parity routes require a
receiver built from the 0.8.1a0 source increment; an older receiver fails
closed with `endpoint_unavailable`.

The three v4 tools use the same shared insertion rule: `/api/v4/namespaces/<id>/<domain>`. The local adapter trusts the OS account and may return rig-scoped fleet/finite evidence. A separate [OAuth HTTP MCP service](../guides/remote-mcp.md) exposes seven fixed project reads (namespaces, project view, independent evidence, hooks, tasks, task history and recovery); it does not forward raw rig/daemon histories.

## Results and identity

The [success envelope](../../contracts/mcp-read.schema.json) has the shape below.
The data in this example is synthetic; real `data` must satisfy the particular
tool's linked contract.

```json
{
  "schema_version": "1.0.0",
  "receiver": {
    "project_id": "fixture",
    "namespace": "fixture",
    "epoch": "fixture-epoch",
    "module_version": "0.8.1a0"
  },
  "data": [{"seat": "dev.lead", "team": "dev", "runtime": "codex"}]
}
```

Coverage validates project and namespace on each call. Other tools bracket the
data read with coverage checks that must retain the same receiver epoch and
module version. Nested payload identities are checked too. Counters may advance
between those reads; this is not a cross-endpoint database transaction. The
status payload's version must equal coverage's module version; its other schema
constraints remain unchanged. This permits the existing 0.7 wire shape without
rewriting the released version-pinned schema.

## Errors

Failed calls set `isError: true` and return the same fixed error object in text
and structured content. No response body, submitted value, path or raw exception
is returned. There is no automatic retry or cached fallback.

| Code | Retryable | Meaning |
| --- | --- | --- |
| `invalid_arguments` | false | Wrong shape, unknown field, invalid type or range. |
| `unknown_tool` | false | Tool name is not allowlisted. |
| `receiver_unavailable` | true | Connection/protocol transport failed, or receiver returned 429/502/503/504. |
| `deadline_exceeded` | true | The five-second read budget expired. |
| `endpoint_unavailable` | false | HTTP 404; endpoint absent or optional source disabled. |
| `receiver_rejected` | false | Other non-200 HTTP response; redirects are never followed. |
| `invalid_response` | false | Wrong media type, encoding, JSON or schema. |
| `response_too_large` | false | More than two MiB in one HTTP response. |
| `identity_mismatch` | false | Unexpected project/namespace. |
| `receiver_changed` | true | Epoch/version changed or intake belongs to another epoch. |
| `busy` | true | Four receiver calls already in progress; no waiting queue. |

## Resources and protocol

`sentinel://semantics` is the static text interpretation guide.
`sentinel://contracts/<filename>.schema.json` resources expose the package's
public schemas. `resources/list` enumerates the exact allowlist. These are
installed contracts, not proof of the running receiver's version. Unknown URIs
return resource-not-found (`-32002`); arbitrary filesystem reads are unavailable.

`sentinel://suite/catalog` exposes the installed role/command/pattern index.
`sentinel://suite/{roles,commands,patterns}/<id>` entries are exact allowlisted
Markdown resources; a URI is never treated as a filesystem path.

The official SDK owns framing, negotiation and protocol errors. Both its current
client mode and legacy session negotiation are tested over actual stdio.
Sampling, subscriptions, notifications, tasks, SSE forwarding and remote HTTP
MCP are not implemented.
Stdout is reserved for protocol traffic. Normal client disconnect ends the
process; cancellation does not abandon an unbounded background reader.

## Prompts

`prompts/list` advertises four fixed commands from the packaged suite:
`inspect-namespace`, `triage-evidence`, `plan-project-setup` and
`review-integration`. `prompts/get` accepts the name and absent/empty arguments;
unknown names or nonempty arguments return `-32602` with a fixed message.
Each result is one user-role text message with validated startup project,
namespace and receiver mode, evidence-handling constraints and the command
template. It contains no receiver result. Prompt retrieval performs no network
read, file mutation, sampling, source collection or tool execution, and grants
no setup/control permission. The consuming client remains responsible for its
actions. See the [suite guide](../guides/specialist-suite.md).

For the HTTP surface, use [API reference](api.md) and the
[fixture explorer](../../site/api/index.html). For hooks, daemons, IPC and A2A,
consult the [agent boundary diagram](../design/mcp-architecture.md#integration-boundaries)
and distinguish current adapters from planned integrations.
