# System Overview

There are two entry points into QEP, and both lead to the same core.
A test can talk to the backend directly through `MainApi`/`MainFlow`, or
it can go through the QEP Service's HTTP API via `ServiceApi` — either
way, the same `api_client` and `core/` abstractions do the actual work.

```mermaid
flowchart LR
    subgraph Test Suite
        T1[Test — direct path]
        T2[Test — via QEP Service]
    end

    T1 --> MainFlow[MainFlow / MainApi]
    T2 --> ServiceApi[ServiceApi client SDK]

    ServiceApi -- "HTTP: start job, poll job" --> Routes[service/routes/*]
    Routes --> Jobs[JobManager]
    Jobs -- one per job --> MainFlow

    MainFlow --> DomainAPI["{Domain}API"]
    DomainAPI --> Payload["{Domain}Payload"]
    Payload --> ApiSupport[ApiSupport]
    ApiSupport --> Backend[(Backend API)]

    MainFlow --> Factory[BaseFactory subclasses]
    MainFlow --> Cache[AuthCache / StaticCache]
```

**Why two paths?** The direct path (`MainApi`) is what tests use for
assertions against the backend. The QEP Service path exists so test-data setup
is reachable from outside the test process too — see [ADR
0002](../decisions/0002-service-as-separate-deployable.md).

**On jobs:** the QEP Service never runs a flow inside an HTTP
request — it starts a background job and the caller polls it. See
the [Job Lifecycle](job-lifecycle.md) diagram and
[ADR 0010](../decisions/0010-flows-run-as-background-jobs.md).

**On caches:** the `Login` step reuses a cached login per user and
`LoadCatalog` a cached product list, so many runs don't repeat that
work — see [ADR 0005](../decisions/0005-tiered-ttl-cache.md).

**On "Backend API":** this reference implementation's `ApiSupport` wraps
REST (the [demo backend](../demo_backend/README.md), via `httpx`) — see [ADR
0001](../decisions/0001-single-transport-abstraction.md) for why that's
an implementation detail of this example, not a requirement of the
architecture.
