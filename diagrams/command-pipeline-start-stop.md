# Command Pipeline: start/stop Semantics

A 5-step workflow run with `start="StepB", stop="StepD"`. Steps before
`start` are skipped without executing; the run halts (inclusive) at
`stop`. Each executed step mutates the shared model in place; the
pipeline always returns that model, whether the run completed or
stopped early. See [ADR 0004](../decisions/0004-resumable-command-pipeline.md).

```mermaid
flowchart TD
    A[StepA] -->|skipped, start not reached| B[StepB]
    B -->|executes, start matched here| C[StepC]
    C -->|executes| D[StepD]
    D -->|executes, stop matched here — halt| E[StepE]
    E -.not executed.-> F[Pipeline returns model]

    style A fill:#e5e7eb,stroke:#9ca3af
    style B fill:#bbf7d0,stroke:#22c55e
    style C fill:#bbf7d0,stroke:#22c55e
    style D fill:#bbf7d0,stroke:#22c55e
    style E fill:#e5e7eb,stroke:#9ca3af
```

The model after this run carries whatever `StepB`, `StepC`, and `StepD`
wrote onto it — `StepA` and `StepE` never touch it.

If any executed step raises, the exception propagates immediately and
the pipeline halts — `StepE` would never run even without an explicit
`stop`.
