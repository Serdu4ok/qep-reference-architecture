# API Client Request Flow

A single operation, from test code to the wire and back, as implemented
by this reference stack's REST transport. Note where request
construction (`{Domain}Payload`) hands off to execution (`{Domain}API` +
`ApiSupport`) — see [ADR 0006](../decisions/0006-payload-api-split.md).
The hand-off shape is identical for a GraphQL transport; only the middle
of the sequence (`client.request(...)`, `HTTPStatusError`) would be
swapped for your protocol's equivalents — see [ADR
0001](../decisions/0001-single-transport-abstraction.md).

```mermaid
sequenceDiagram
    participant Test
    participant API as {Domain}API
    participant Payload as {Domain}Payload
    participant Support as ApiSupport
    participant REST as REST Backend

    Test->>API: login(username, password, is_neg=False)
    API->>Payload: login(username, password)
    Payload-->>API: Payload(method, path, json)
    API->>Support: rest_request(payload, is_neg)
    Support->>REST: client.request(method, path, json=..., params=...)
    alt success
        REST-->>Support: 200 {...}
        Support-->>API: response.json()
    else HTTPStatusError and is_neg=True
        REST-->>Support: 4xx/5xx error
        Support-->>API: error body (no raise)
    else HTTPStatusError and is_neg=False
        REST-->>Support: 4xx/5xx error
        Support-->>API: raises ResponseException
    end
    API-->>Test: response dict or error dict
```
