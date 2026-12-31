# QEP Service Request Flow

How a test triggers test-data creation through the QEP Service,
rather than calling the backend directly. The route handler stays thin —
all real logic lives in `MainFlow` or a dedicated `flow/{domain}_flow.py`
class (see [`guides/service-guide.md`](../guides/service-guide.md)).

```mermaid
sequenceDiagram
    participant Test
    participant SDK as ServiceApi (SDK)
    participant Route as routes/widget_routes.py
    participant Flow as MainFlow
    participant DomainFlow as flow/widget_flow.py
    participant ApiClient as api_client

    Test->>SDK: widgets.create_widget(params)
    SDK->>Route: POST /api/create/widget
    Route->>Flow: create_widget_flow(params)
    alt multi-step orchestration needed
        Flow->>DomainFlow: create_widget(params)
        DomainFlow->>ApiClient: create_widget(...)
        ApiClient-->>DomainFlow: result
        DomainFlow-->>Flow: Widget
    else single call
        Flow->>ApiClient: create_widget(...)
        ApiClient-->>Flow: result
    end
    Flow-->>Route: Widget
    Route-->>SDK: 200 OK, Widget JSON
    SDK-->>Test: Widget
```
