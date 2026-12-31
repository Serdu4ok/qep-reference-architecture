# Resume Flow

What happens when a caller passes `order_id` for an order that already
exists — for example one whose run failed at `AuthorizePayment`. See
[ADR 0009](../decisions/0009-resume-from-entity-state.md).

```mermaid
sequenceDiagram
    participant Caller
    participant MF as MainFlow
    participant P as CommandPipeline
    participant B as Backend

    Caller->>MF: run_order_lifecycle(order_id="ord_7")
    MF->>P: run Login only
    P->>B: POST /auth/login
    MF->>B: GET /orders/ord_7, GET /customers/{id}
    B-->>MF: status RISK_APPROVED, ids, addresses, items
    MF->>MF: rebuild OrderLifecycle model
    MF->>P: run(skip_done=True)
    loop each step
        alt is_done(model)
            P-->>P: skip (Login ... RiskCheck)
        else requires missing
            P-->>Caller: StepPreconditionError(step, missing)
        else
            P->>B: run step (AuthorizePayment ... ConfirmDelivery)
            alt step fails
                P-->>Caller: StepExecutionError(step, partial model)
            end
        end
    end
    P-->>Caller: model (DELIVERED, same order_id)
```

A failed run's `StepExecutionError.model.order_id` (SDK:
`FlowFailedError.model["order_id"]`) is exactly what goes back in as
`order_id` once the cause is fixed. If the order is caught mid-way
through a background step (e.g. `RISK_REVIEW`), that step waits for it
to finish instead of starting it again.
