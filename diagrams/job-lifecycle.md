# Job Lifecycle

How a long flow runs without a long HTTP request. The caller gets a job
id immediately and polls it; the flow runs as a background task and
reports every step through the pipeline's listener. See
[ADR 0010](../decisions/0010-flows-run-as-background-jobs.md).

```mermaid
sequenceDiagram
    participant SDK as Test / SDK
    participant R as QEP Service routes
    participant JM as JobManager
    participant F as MainFlow + pipeline
    participant B as Backend

    SDK->>R: POST /api/orders/lifecycle/jobs {params}
    R->>R: validate start/stop (422 if impossible)
    R->>JM: submit(params, runner)
    JM-->>R: Job (queued)
    R-->>SDK: 202 {id, status: queued}
    JM->>F: run (when a concurrency slot is free)
    loop 16 steps
        F->>B: step calls (+ polling background steps)
        F-->>JM: listener: step started / finished
    end
    loop until finished
        SDK->>R: GET /api/jobs/{id}
        R-->>SDK: {status: running, current_step: "PackAndShip", ...}
    end
    F-->>JM: model (or StepExecutionError + partial model)
    SDK->>R: GET /api/jobs/{id}
    R-->>SDK: {status: succeeded, result: {order_id, ...}}
```

`POST /api/orders/lifecycle/jobs/batch {count: N}` submits N jobs at
once; at most `QEP_MAX_CONCURRENT_FLOWS` run at a time and the rest
wait as `queued`. A failed job's `result.order_id` resumes the same
order (see [Resume Flow](resume-flow.md)).
