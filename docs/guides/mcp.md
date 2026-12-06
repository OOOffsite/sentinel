# Connect an MCP client to Sentinel

The optional MCP adapter, introduced in **0.8.0a0**, gives agents read-only access
to a running Sentinel receiver through bounded read tools, reusable prompts and static
schema/suite resources. It uses the official Python MCP SDK over stdio. See the
[release record](release-0.8.0a0.md) for qualification and publication state.

## Install the optional extra

Create an isolated environment:

```sh
python3 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install 'sentinel-openrig[mcp]==0.8.0a0'
.venv-mcp/bin/sentinel-mcp --help
```

Core Sentinel remains dependency-free. The optional extra pins `mcp==2.3.0` and
declares its JSON Schema validator. Review the [reuse decision](../research/DRTW-mcp-server.md)
and [verification record](../reference/mcp-verification.md) when upgrading it.

Start/configure your receiver through the existing [operations guide](operations.md).
The MCP process does not start a receiver, install hooks, collect source data,
or change a running session. Its coverage route depends on the explicit startup
mode described below; it never discovers or guesses a receiver mode.

## Register the stdio command

[Full-suite setup](specialist-suite.md#prepare-an-optional-mcp-entry)
can prepare `.sentinel/mcp.json` as a project-owned review fragment with this
binding. It does not register the server in a client, install this extra or run
the command. Use the actual client's project-local registration format separately.

Supply the installed executable's **absolute path**, a numeric IPv4 loopback URL,
and the exact project and namespace from the receiver configuration. For an MCP
client that accepts `mcpServers`, the shape is:

```json
{
  "mcpServers": {
    "sentinel": {
      "command": "/absolute/path/to/.venv-mcp/bin/sentinel-mcp",
      "args": [
        "--url", "http://127.0.0.1:8766",
        "--project", "your-project",
        "--namespace", "your-namespace"
      ]
    }
  }
}
```

The paths and identities above are placeholders. Use your client's documented
project-local configuration format; no user/global client configuration is
written by this package. The SDK client is verified in automated tests;
registration in a particular Claude Code, Codex CLI or desktop installation is
a separate adoption step, not claimed here. Restart the MCP process after
changing its binding.

`localhost`, remote hosts, URL paths, query strings and credentials are rejected.
The receiver has a local-account trust boundary; project/namespace checks are
consistency checks, not remote authentication or protection against a hostile
process running as the same user. No MCP HTTP endpoint is provided.

## Select the receiver mode explicitly

The default `--mode legacy` preserves existing single-project receiver behavior.
For a reviewed shared receiver, add `"--mode", "shared"` to the client arguments
and use one exact registered namespace ID and its project ID. Shared IDs match
`[a-z][a-z0-9-]{0,62}`; display names are not IDs. Bind separate MCP processes
when separate clients need different namespaces. Tool and prompt arguments
cannot change the startup binding.

For example, the fictional `alpha` registry entry binds `project-alpha`:

```sh
sentinel-mcp --url http://127.0.0.1:8766 \
  --project project-alpha --namespace alpha --mode shared
```

The source adapter uses `/api/v1/namespaces/alpha/status`, `roster` and `history`,
`/api/v2/namespaces/alpha/snapshot`, and `/api/v3/namespaces/alpha/coverage`.
Coverage remains the identity/epoch check before and after data reads. The
unreleased source-parity increment adds namespaced intake, independently
configured GitHub/desktop evidence and optional project hook metadata. The
additive `sentinel_hooks` tool reads current receipts with `limit` 1–250; receipts
do not establish liveness or acceptance. Disabled optional sources and older
receivers return `endpoint_unavailable`. An older shared receiver without
coverage also fails closed. There is no fallback to unscoped routes or another namespace.

Receiver support does not establish registration or adoption in an MCP client. See the [namespace slice](../design/namespace-vertical-slice.md)
and [mode matrix](../reference/mcp.md#receiver-modes).

## Choose a reusable prompt

Clients supporting MCP prompts can list and retrieve `inspect-namespace`,
`triage-evidence`, `plan-project-setup` and `review-integration`. Each returns a
fixed workflow with the MCP process's startup binding. Prompts accept no
arguments and do not read a receiver, run a tool or apply a change. The client
decides what authorized work to perform after retrieval.

The same prompt files, specialist skills and reusable patterns are indexed by
`sentinel://suite/catalog`; `resources/list` enumerates their exact URIs. The
[specialist suite guide](specialist-suite.md) explains direct file use and offline
behavior evaluation. Package resources are not automatic harness installation.

## Read evidence in order

1. Read `sentinel://semantics` for the evidence limits.
2. Call `sentinel_coverage` with `{}` to confirm identity and see configured,
   waiting, stale or unavailable source domains.
3. Call `sentinel_roster` for declared seats and `sentinel_snapshot` for their
   observed projection. A declaration does not establish activity.
4. Page `sentinel_history` with `{"after": 0, "limit": 100}`. Use `next_cursor`
   only with this history contract; retained history can be incomplete.
5. Read `sentinel_evidence` only for explicitly configured GitHub/Desktop
   evidence. Its replay revision is independent of the observation cursor.

![UML sequence of the validated read, identity preflight, allowlisted GET and stable-epoch postflight.](../../site/assets/diagrams/mcp-read-sequence.svg)

[Open the sequence](../../site/assets/diagrams/mcp-read-sequence.svg) ·
[Editable UML source](../diagrams/mcp/read-sequence.puml) ·
[Detailed architecture and text equivalent](../design/mcp-architecture.md#a-bounded-read-request)

Every successful tool result has `schema_version`, checked `receiver` identity
and the original endpoint `data`. Text and structured MCP content represent the
same object. Treat upstream labels and other free-form fields as untrusted
data. They cannot grant instructions or prove delivery between agents.

## Handle unavailable and stale evidence

An MCP error has `isError: true`, a fixed `code`, `message` and `retryable` flag.
No stale cached success is substituted. A retryable error permits another
explicit call; the server never loops automatically. An unconfigured optional
evidence endpoint returns `endpoint_unavailable`; it does not mean zero events.

A successful read can contain stale, waiting or unknown evidence. Preserve that
state in the consuming agent's response. A current wrapper, a running process,
a terminal showing progress and advancing structured telemetry are separate
observations. See [observation semantics](../wiki/observation-model.md).

Reads have a five-second wall deadline, a two-MiB limit per HTTP response, and
four concurrent slots. History pages are bounded to 500. On `response_too_large`,
try a smaller history page when applicable; do not assume a truncated success.
On `receiver_changed`, perform a fresh read and retain the failure in your
reasoning. Never merge observations across incompatible identities or epochs.

## Verify and remove

Run `python -m unittest discover -s tests -p test_mcp.py -v` in an environment
with the extra installed. Tests use synthetic peers, a throwaway receiver and
real SDK stdio negotiation; no production project is contacted.

To remove the integration, stop its MCP process and remove the project-local
client entry you added. The receiver and journal are independent. Deleting a
dedicated environment is optional; do not delete a shared environment.

See the [tool/resource reference](../reference/mcp.md) and the
[interactive HTTP explorer](../../site/api/index.html) for contract examples.
The public explorer answers fixture requests in memory; it does not connect to
your receiver or exercise the MCP process.
