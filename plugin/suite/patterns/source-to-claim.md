# Trace a claim to retained evidence

Use for an integration review or a question about a field the product cannot
show. Build a short chain for the requested fact rather than enumerating every
available upstream API.

| Stage | Record |
| --- | --- |
| Source | Exact contract/pin, route/field, authority, scope and retained window. |
| Collector | Whether that field is actually read and emitted, with its provenance. |
| Sentinel normalization | What survives, changes or is intentionally discarded. |
| Reader | The supported projection/tool and its cursor, freshness and limits. |
| Claim | The strongest statement that those retained facts support; name the missing proof. |

Examples of useful stopping points:

- `openrig.queue.state.duration` retains count, not sum/buckets. A count cannot
  support mean duration or a percentile; querying another reader will not help.
- A hook's reported failure event is lifecycle metadata. It does not contain
  the tool body/result or prove task acceptance.
- An outbox address is not immutable node identity. Do not construct a causal
  agent graph from names, matching timestamps or receipt recency.

Classify missing data as source unavailable, source unread, exporter omission,
normalization loss or missing projection. Preserve deliberate exclusions; a GET
route existing does not justify collecting its content. Use the maintained
[source coverage matrix](../../../docs/reference/source-coverage.md) and
[integration decision](../../../docs/INTEGRATION.md) instead of creating a new
parallel source inventory.
