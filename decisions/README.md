# Architecture Decision Records

Each ADR captures one tradeoff this reference implementation made, using
the [Nygard-style template](template.md): Context / Decision /
Consequences. Read these when you're tempted to deviate from a pattern
in `templates/` — the "why not the obvious alternative" is usually here.

| ADR | Decision | Related principle |
|---|---|---|
| [0001](0001-single-transport-abstraction.md) | Standardize on one shared transport client, not many (REST here; GraphQL equally valid) | [4](../principles.md) |
| [0002](0002-service-as-separate-deployable.md) | Run the QEP Service as a separate deployable, not an in-process library | [6](../principles.md) |
| [0003](0003-is-neg-negative-test-mode.md) | `is_neg` flag instead of try/except for negative tests | [2](../principles.md) |
| [0004](0004-resumable-command-pipeline.md) | Resumable Command Pipeline with named start/stop | [3](../principles.md) |
| [0005](0005-tiered-ttl-cache.md) | Tiered TTL caches instead of one general-purpose cache | [5](../principles.md) |
| [0006](0006-payload-api-split.md) | Split request construction (Payload) from execution (API) | [1](../principles.md) |
| [0007](0007-mainflow-per-run.md) | A fresh MainFlow per run, composed of separate parts | [7](../principles.md) |
| [0008](0008-bundled-demo-backend.md) | Ship a demo backend instead of testing a public API | — |
| [0009](0009-resume-from-entity-state.md) | Resume from the entity's real state, guarded by step contracts | [3](../principles.md) |
| [0010](0010-flows-run-as-background-jobs.md) | Run flows as background jobs — start, then poll | [6](../principles.md) |

## Writing a new ADR

Copy [`template.md`](template.md), number it sequentially, and link it
from this table. Status starts at `Proposed` until the decision is acted
on in `templates/`, then flip to `Accepted`. If a later ADR reverses an
earlier one, mark the old one `Superseded by ADR NNNN` rather than
deleting it — the historical reasoning is often as useful as the current
decision.
