# api_client — Build & Extension Guide

`api_client/` is the REST client layer used by the test suite. It's built
from two cooperating pieces plus one shared plumbing module:

```
{Domain}Payload.method()  →  {Domain}API.method()  →  MainApi.<attr>
     (payloads/)               (api_requests/)         (src/main_api.py)
```

- **`payloads/`** — turns Python arguments into a `Payload(method, path,
  json, params)` — a plain data object, zero I/O.
- **`api_requests/`** — exposes an `async` method per operation, executes
  the payload, and unwraps the response.

**Two classes per area, not per endpoint.** An area is a slice of the
backend's API — Auth, Customers, Orders, Payments. Each gets exactly
one `{Area}Payload` and one `{Area}API` class, and every endpoint in
that area is one method on each: `AuthPayload.login/refresh/logout`
pairs with `AuthAPI.login/refresh/logout`. Adding an endpoint adds a
method to two existing classes; only a new *area* adds files. The
reference implementation has six areas — see `api_client/`.
- **`api_support.py`** — the shared REST client every `*API` class uses
  to actually make the call. You don't extend this file when adding a
  new endpoint.

Everything below uses an invented `Widget` domain as a naming template —
swap it for your real domain when you use it. This guide is written
against the REST transport this reference implementation ships with; if
your backend is GraphQL, the `payloads/` → `api_requests/` split still
applies — only `api_support.py`'s internals change. See [ADR
0001](../decisions/0001-single-transport-abstraction.md).

---

## 1. `payloads/` — building the request payload

- One class per area, named `{Domain}Payload` (e.g. `WidgetPayload`),
  with one method per endpoint in that area.
- Methods are `@staticmethod`.
- Each method returns a `Payload(method, path, json=None, params=None)`
  (in `api_client/payloads/base.py`) — a thin container pairing an HTTP
  method + path with its body/query params.

`api_client/payloads/widget_payload.py`:

```python
from api_client.payloads.base import Payload


class WidgetPayload:

    @staticmethod
    def get_widget(uuid: str) -> Payload:
        return Payload("GET", f"/widgets/{uuid}")

    @staticmethod
    def create_widget(name: str, owner_uuid: str) -> Payload:
        body = {"name": name, "ownerUuid": owner_uuid}
        return Payload("POST", "/widgets", json=body)
```

**Gotchas**

- Keep all request-shaping logic here — `api_requests/` classes should
  never build `json`/`params` dicts themselves.
- Only add a key to `json`/`params` when the caller actually supplied a
  value for an optional field, rather than passing `None` for everything.

## 2. `api_requests/` — executing the request

- One class per domain, named `{Domain}API` (e.g. `WidgetAPI`).
- Constructor takes the shared client (`api_client: ApiSupport`) and
  stores what it needs: `self._rest = api_client.rest_request` and
  `self._payload = {Domain}Payload`.
- Each method is `async def`, builds a payload via `self._payload.xxx(...)`,
  then awaits `self._rest(payload, is_neg)`.
- Add `is_neg: bool = False` to methods negative tests need to call —
  when `True`, `rest_request` returns the raw error body instead of
  raising, so a negative test can assert on it.

`api_client/api_requests/widget_api.py`:

```python
from typing import Dict

from api_client.payloads.widget_payload import WidgetPayload


class WidgetAPI:
    def __init__(self, api_client):
        self._rest = api_client.rest_request
        self._payload = WidgetPayload

    async def get_widget(self, uuid: str, is_neg: bool = False) -> Dict:
        payload = self._payload.get_widget(uuid)
        return await self._rest(payload, is_neg)
```

**Response-unwrapping conventions**

- Single object endpoints: return the awaited call directly.
- List endpoints that nest results under a key (e.g. `{"products": [...]}`):
  unwrap that key before returning — see `ProductAPI.search_products`.

## 3. `api_support.py` — shared client (don't modify)

`ApiSupport` is the shared REST client every `*API` class receives
through its constructor. It provides:

- `rest_request(payload, is_neg=False)` — executes an HTTP request via
  `httpx.AsyncClient` and unwraps/raises based on the response. With
  `is_neg=True`, HTTP errors come back as the parsed body (or
  `{"status_code", "text"}` if it isn't JSON); network failures
  always raise.
- `ApiSupport(transport=httpx.MockTransport(handler))` — runs the same
  code offline; see `tests/unit/test_api_support.py`.

You should not need to change this file when adding a new endpoint —
treat it as stable infrastructure and only call its public methods from
your `*API` classes.

## 4. Wiring a new domain into `MainApi`

The final step that makes a new `*API` class usable from tests is
registering it in `src/main_api.py`:

```python
from api_client.api_requests.widget_api import WidgetAPI


class MainApi:
    def __init__(self, api_client=None):
        ...
        self.widgets = WidgetAPI(self._api_client)
```

Once registered, tests call it via the `api` fixture:

```python
async def test_get_widget(api):
    widget = await api.widgets.get_widget(uuid='...')
    assert widget['status'] == 'ACTIVE'
```

---

## Step-by-step: adding a new endpoint

1. Add a `@staticmethod` to an existing `{Domain}Payload`, or create a new
   `{Domain}Payload` class in `payloads/` if the domain doesn't exist yet.
2. Add an `async def` method to an existing `{Domain}API`, or create a new
   `{Domain}API` class in `api_requests/`.
3. If you created a new `*API` class, import it and attach it as an
   attribute in `src/main_api.py`.
4. Call it from a test via the `api` fixture: `api.<attr>.<method>(...)`.

## Notes for AI assistants extending this module

- Check whether a `{Domain}Payload` / `{Domain}API` class for the target
  domain already exists before creating a new one — add a method to the
  existing class instead of duplicating the pattern in a new file.
- Never hand-roll response parsing outside the conventions above — return
  the awaited call directly, or unwrap one documented key.
- Don't modify `api_support.py` to add endpoint-specific logic; endpoint
  logic belongs in `payloads/` and `api_requests/`.

## Full worked example

```python
# api_client/payloads/widget_payload.py
from api_client.payloads.base import Payload


class WidgetPayload:
    @staticmethod
    def get_widget(uuid: str) -> Payload:
        return Payload("GET", f"/widgets/{uuid}")


# api_client/api_requests/widget_api.py
from typing import Dict

from api_client.payloads.widget_payload import WidgetPayload


class WidgetAPI:
    def __init__(self, api_client):
        self._rest = api_client.rest_request
        self._payload = WidgetPayload

    async def get_widget(self, uuid: str, is_neg: bool = False) -> Dict:
        payload = self._payload.get_widget(uuid)
        return await self._rest(payload, is_neg)


# src/main_api.py (excerpt)
from api_client.api_requests.widget_api import WidgetAPI


class MainApi:
    def __init__(self, api_client=None):
        ...
        self.widgets = WidgetAPI(self._api_client)


# usage in a test
async def test_get_widget(api):
    widget = await api.widgets.get_widget(uuid='...')
    assert widget['status'] == 'ACTIVE'
```
