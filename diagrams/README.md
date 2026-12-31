# Diagrams

Six Mermaid diagrams, each in its own file so it renders standalone on
GitHub/GitLab. Read these when you need the mental model of a request
flow rather than prose — each links back to the ADR that explains *why*
the flow looks that way.

| Diagram | Shows | Related ADR |
|---|---|---|
| [System Overview](system-overview.md) | The two entry paths into QEP (direct `MainApi` vs. via the QEP Service) sharing the same core | [0002](../decisions/0002-service-as-separate-deployable.md) |
| [API Client Request Flow](api-client-request-flow.md) | One operation's full path: `{Domain}API` → `{Domain}Payload` → `ApiSupport` → backend, including the `is_neg` branch | [0006](../decisions/0006-payload-api-split.md), [0003](../decisions/0003-is-neg-negative-test-mode.md) |
| [QEP Service Request Flow](service-request-flow.md) | A test driving test-data creation through the QEP Service's HTTP API instead of calling the backend directly | [0002](../decisions/0002-service-as-separate-deployable.md) |
| [Command Pipeline start/stop](command-pipeline-start-stop.md) | A 5-step workflow run with `start`/`stop`, showing skipped vs. executed steps | [0004](../decisions/0004-resumable-command-pipeline.md) |
| [Job Lifecycle](job-lifecycle.md) | Start a flow as a background job, poll its progress, run many at once | [0010](../decisions/0010-flows-run-as-background-jobs.md) |
| [Resume Flow](resume-flow.md) | Continuing an existing order: load its state, skip finished steps, recover from a failure | [0009](../decisions/0009-resume-from-entity-state.md) |

All four are plain Mermaid code blocks — paste the block from any file
into [mermaid.live](https://mermaid.live) to edit interactively, or just
read them rendered on GitHub/GitLab directly.
