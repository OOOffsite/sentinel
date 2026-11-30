# MCP tools and resources

Development interface; see [installation and limits](../guides/mcp.md),
[architecture](../design/mcp-architecture.md) and [verification](mcp-verification.md).
The existing v1/v2/v3 HTTP contracts are unchanged.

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

All inputs are closed objects: unknown fields are rejected. Cursors must be JSON
integers between 0 and 9007199254740991; strings, booleans, integral floats and
negative values are rejected. Omit optional `at` for current projection; `null`
is not a cursor. The receiver can reject a revision beyond its retained range.
No tool accepts a URL, file path, credential, prompt, command or source configuration.

Tools advertise `readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true`, `openWorldHint: false`. These hints describe this fixed,
local, nonmutating surface; they are not permission grants. Read results can
change with time and source updates.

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
    "module_version": "0.7.0a0"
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

The official SDK owns framing, negotiation and protocol errors. Both its current
client mode and legacy session negotiation are tested over actual stdio. Only
tools and static resources are exposed; prompts, sampling, subscriptions,
notifications, tasks, SSE forwarding and remote HTTP MCP are not implemented.
Stdout is reserved for protocol traffic. Normal client disconnect ends the
process; cancellation does not abandon an unbounded background reader.

For the HTTP surface, use [API reference](api.md) and the
[fixture explorer](../../site/api/index.html). For hooks, daemons, IPC and A2A,
consult the [agent boundary diagram](../design/mcp-architecture.md#integration-boundaries)
and distinguish current adapters from planned integrations.
