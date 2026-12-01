# Bind identity before reading meaning

Use when selecting a namespace, comparing receivers or explaining mixed records.
Record these fields only when the actual contract provides them; absence is not
permission to synthesize an identity.

| Question | Evidence to preserve |
| --- | --- |
| Which receiver mode was used? | Single-project, explicit namespace-server slice, or offline supplied records. |
| What scope was requested? | Approved receiver destination, expected project and stable namespace ID. |
| What scope answered? | Returned project/namespace; registry ID and configuration digest where provided. |
| Did the instance change? | Receiver epoch/version or source boot when supplied by the chosen contract. Keep them separate. |
| Which identity is declared versus observed? | Roster seat, exported node key and an explicit configured binding. Display names are labels. |
| What ordering applies? | Namespace-specific observation cursor or separately identified evidence revision; never interchange them. |

On mismatch, report the conflicting identity and withhold the affected claim.
Do not search other namespaces for a matching-looking name, reset identity state
or translate a display label into a node binding. Sequential reads are not an
atomic cross-endpoint transaction. Matching metadata does not authenticate a
hostile local process, and namespace selection is not tenant authorization.

The pinned exporter still supplies daemon-wide queue transitions. A correct
namespace destination does not prove that every queue record belongs to that
project. Read the [coverage boundary](../../../docs/reference/source-coverage.md#what-the-collector-actually-reads)
before interpreting queue attribution.
