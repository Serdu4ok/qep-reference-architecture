# QEP Service — Build & Extension Guide

`service/` is a small internal FastAPI microservice that the QA framework
runs alongside the tests. It is **not** the product under test — it's a
test-data/orchestration accelerator: routes expose HTTP endpoints that
build test data and drive multi-step setup flows, using the
[`api_client`](./api-client-guide.md) layer under the hood.

There are two sides to this module:

```
Server side (FastAPI app):
  HTTP request → routes/{domain}_routes.py → MainFlow method
                                                  ↓
                                       flow/{domain}_flow.py (optional,
                                       multi-step orchestration) → api_client

Client side (Python SDK used by tests):
  test code → ServiceApi.<attr>.<method>() → Service{Domain}(ServiceClient)
                                                  ↓
                                       HTTP call to the running QEP Service
```

Everything below uses an invented `Widget` domain as a naming template —
swap it for your real domain when you use it.

---

## 1. Server side: `routes/` — FastAPI endpoints

- One file per domain: `service/routes/{domain}_routes.py`.
- Each file declares its own `router = APIRouter()` and one function per
  endpoint, decorated with `@router.get(...)` / `@router.post(...)`.
- Route handlers stay thin — they parse/validate input via a Pydantic
  params model (subclass `core.models.base_entity.BaseEntity`) and
  delegate the actual work to `MainFlow`.

`service/routes/widget_routes.py`:

```python
from fastapi import APIRouter

from core.models.widget import Widget, WidgetParams
from src.main_flow import MainFlow

router = APIRouter()


@router.post('/api/create/widget',
             summary='Create Widget',
             response_model=Widget)
async def create_widget_route(params: WidgetParams):
    return await MainFlow().create_widget_flow(params)
```

New router modules must be registered in `service/routes/router.py`:

```python
from service.routes import widget_routes

api_router.include_router(widget_routes.router, tags=['Widget'])
```

**Gotchas**

- `public_routes.py` and `cache_routes.py` are always registered — reserve
  those for endpoints safe in every environment (health checks, cache
  management), not domain data creation.

## 2. Orchestration: `MainFlow` and `flow/`

`src/main_flow.py` defines `MainFlow`, which composes three parts: a
`MainApi` as `self.api` (every area's API class, documented in the
[api_client guide](./api-client-guide.md)), flow objects
(`self.xxx_flow`) and test-data factories (e.g. `self.order_factory`). Route handlers call methods on `MainFlow`, which combines
factory-built data with `api_client` requests to actually create it via
the backend's REST API.

For a single-call operation, add a method directly to `MainFlow`:

```python
async def create_widget_flow(self, params: WidgetParams) -> Widget:
    r = await self.api.widgets.create_widget(params.name, params.owner_uuid)
    return Widget(uuid=r['uuid'], name=r['name'], status=r['status'])
```

For multi-step operations (several dependent `api_client` calls), put the
orchestration in a dedicated `flow/{domain}_flow.py` class instead, and
call it from `MainFlow`:

`service/flow/widget_flow.py`:

```python
from typing import TYPE_CHECKING

from core.models.widget import Widget, WidgetParams

if TYPE_CHECKING:
    from src.main_flow import MainFlow


class WidgetFlow:
    def __init__(self, main_flow: 'MainFlow') -> None:
        self.main = main_flow

    async def create_widget(self, params: WidgetParams) -> Widget:
        r = await self.main.api.widgets.create_widget(
            params.name, params.owner_uuid)
        return Widget(uuid=r['uuid'], name=r['name'], status=r['status'])
```

Instantiate the flow once in `MainFlow.__init__` (alongside any other
`self.xxx_flow = XxxFlow(self)` lines) and call
`self.widget_flow.create_widget(...)` from the route.

Long flows: return a background job instead of awaiting the flow in
the route — see `service/routes/order_routes.py`, which submits the
run to `request.app.state.jobs` and returns `202`.

**Gotchas**

- `MainFlow` is a shared, heavily-used class — prefer adding a new method
  over changing an existing one's signature.
- Reuse an existing factory (`core/factories/`, subclassing `BaseFactory`)
  if the domain's model already has one; only add a new factory if the
  domain is genuinely new.

## 3. Client side: `sdk/` — the Python SDK for the QEP Service's HTTP API

Tests don't call the FastAPI routes with raw HTTP — they go through a
small client SDK that mirrors the server-side domain split:

- `service/sdk/service_client.py` — `ServiceClient` base class with
  `get(path)` / `post(path, data)`, pointed at `QEP_SERVICE_URL` (a bare
  host gets `http://` and port 5000 added).
- `service/sdk/service_requests/service_{domain}.py` — one
  `Service{Domain}(ServiceClient)` class per domain, with one method per
  route it calls.
- `service/sdk/service_api.py` — `ServiceApi` aggregates every
  `Service{Domain}` instance as an attribute; this is what tests import.

`service/sdk/service_requests/service_widget.py`:

```python
from core.models.widget import Widget, WidgetParams
from service.sdk.service_client import ServiceClient


class ServiceWidget(ServiceClient):

    def create_widget(self, params: WidgetParams) -> Widget:
        return Widget(**self.post('/api/create/widget', params.model_dump()))
```

Register it in `service/sdk/service_api.py`:

```python
from service.sdk.service_requests.service_widget import ServiceWidget


class ServiceApi:
    def __init__(self) -> None:
        ...
        self.widgets = ServiceWidget()
```

Tests then use it via the existing `service` fixture (see
`tests/fixtures/api_fixtures.py`):

```python
def test_create_widget(service):
    widget = service.widgets.create_widget(
        WidgetParams(name='test', owner_uuid='u1')
    )
    assert widget.uuid
```

**Gotchas**

- `ServiceClient._check_response` raises `ResponseException` if the JSON
  body contains an `error` key — don't add separate error handling in
  each `Service{Domain}` method.
- The path passed to `self.post(...)` / `self.get(...)` must exactly
  match the path declared in the corresponding `@router.post(...)` /
  `@router.get(...)` decorator.

## 4. Advanced: resumable workflows (`core/commands/` + `BaseFlow`)

`core/commands/base_command.py`, `core/commands/pipeline.py`, and
`core/commands/base_flow.py` implement an optional step-based command
pattern (`BaseCommand.execute(client, model)` +
`CommandPipeline.execute(commands, client, model, start, stop)`), used
for operations that need to run a specific subset of ordered steps and
support starting/stopping at any named step. A factory builds the initial
domain model once; each command mutates that same model in place as it
executes; the pipeline returns the final, mutated model. This is a more
advanced pattern layered on top of the same `api_client` — only reach for
it if your domain needs partial/resumable step execution; a plain
`MainFlow` method or `flow/{domain}_flow.py` class is sufficient for most
new endpoints.

The worked example is the 16-step order lifecycle:
`service/flow/order_flow.py` lists the commands, `service/flow/steps/`
implements them by area, and `service/flow/order_resume.py` rebuilds
the model from an existing order so a run can resume. When you add a
command, declare its contract — `requires` (fields it needs),
`produces` (fields it sets) and `is_done` (how to tell its effect
already exists) — so slicing and resuming stay safe. See the "The
order lifecycle flow" and "Resuming an existing order" sections of
[`templates/README.md`](../templates/README.md) and
[ADR 0009](../decisions/0009-resume-from-entity-state.md).

---

## Step-by-step: adding a new QEP Service endpoint

1. Add/extend a Pydantic model for the request/response in
   `core/models/` (subclassing `BaseEntity`) if one doesn't already exist
   for the domain.
2. Add a route function in `service/routes/{domain}_routes.py` (create the
   file if the domain is new), and register its router in
   `service/routes/router.py`.
3. Add the orchestration method to `MainFlow` (or a new/existing
   `flow/{domain}_flow.py` class for multi-step logic), reusing an
   existing factory and the `api_client` `*API` class for the domain.
4. Add a matching method to an existing `Service{Domain}` class, or create
   a new one in `service/sdk/service_requests/`, and register it in
   `service/sdk/service_api.py`.
5. Call it from a test via the `service` fixture:
   `service.<attr>.<method>(...)`.

## Notes for AI assistants extending this module

- Check whether a `routes/{domain}_routes.py` and
  `service_requests/service_{domain}.py` pair already exists for the target
  domain before creating new files — add a method to the existing pair
  instead of duplicating the pattern.
- Route handlers should stay thin; put actual logic in `MainFlow` or a
  `flow/` class, not in the route function itself.
- The path string used in a `Service{Domain}` client method and the path
  in the matching `@router` decorator are two separate strings that must
  be kept in sync manually — double-check both when renaming an endpoint.
- Don't bypass `ServiceClient.post`/`get` with raw `requests` calls from a
  new `Service{Domain}` class — it's what centralizes error handling.

## Full worked example

```python
# core/models/widget.py
from typing import Optional

from core.models.base_entity import BaseEntity


class WidgetParams(BaseEntity):
    name: str
    owner_uuid: str


class Widget(BaseEntity):
    uuid: Optional[str] = None
    name: str
    status: Optional[str] = None


# service/routes/widget_routes.py
from fastapi import APIRouter

from core.models.widget import Widget, WidgetParams
from src.main_flow import MainFlow

router = APIRouter()


@router.post('/api/create/widget', summary='Create Widget',
             response_model=Widget)
async def create_widget_route(params: WidgetParams):
    return await MainFlow().create_widget_flow(params)


# service/routes/router.py (excerpt)
from service.routes import widget_routes

api_router.include_router(widget_routes.router, tags=['Widget'])


# src/main_flow.py (excerpt, inside MainFlow)
async def create_widget_flow(self, params: WidgetParams) -> Widget:
    r = await self.api.widgets.create_widget(params.name, params.owner_uuid)
    return Widget(uuid=r['uuid'], name=r['name'], status=r['status'])


# service/sdk/service_requests/service_widget.py
from core.models.widget import Widget, WidgetParams
from service.sdk.service_client import ServiceClient


class ServiceWidget(ServiceClient):
    def create_widget(self, params: WidgetParams) -> Widget:
        return Widget(**self.post('/api/create/widget', params.model_dump()))


# service/sdk/service_api.py (excerpt)
from service.sdk.service_requests.service_widget import ServiceWidget


class ServiceApi:
    def __init__(self) -> None:
        ...
        self.widgets = ServiceWidget()


# usage in a test
def test_create_widget(service):
    widget = service.widgets.create_widget(WidgetParams(name='test', owner_uuid='u1'))
    assert widget.uuid
```
