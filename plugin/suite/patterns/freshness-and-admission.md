# Separate the evidence clocks

Use when a timestamp looks recent but a displayed fact is unknown, stale or
unavailable. Preserve source/sample time, receiver receipt time and read time;
label any missing clock. A read timestamp cannot refresh an old source capture.

| Observed combination | Supported interpretation |
| --- | --- |
| Fresh wrapper, unavailable or unsupported domain | A recent read/sample reported that limitation; not a healthy source. |
| Retained sample rejected by clock/boot admission | The row can exist without being current evidence. Do not revive an older success. |
| Running presence, unknown activity | Presence alone cannot resolve sampled work state. |
| Expired source TTL | Evidence is stale; it does not prove process exit or completion. |
| Hook receipt or Desktop report with recent read time | Preserve the receipt/capture age and source authority; do not claim agent liveness. |
| Notification counter advanced | Read the corresponding projection; the notification is not a durable source event. |

Keep the original domain state/reason alongside the summary. Native availability,
native-wrapper freshness and evidence-v3 state vocabularies differ. Read-only
consumers must not replace them with a single healthy/unhealthy flag.

For details, use [freshness, identity and security scope](../../../docs/reference/source-coverage.md#freshness-identity-and-security-scope)
and the contract for the actual receiver mode. Do not infer continuous updates
from the namespace slice's one-frame event response.
