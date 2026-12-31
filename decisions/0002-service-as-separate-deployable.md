# ADR 0002: Run the QEP Service as a separate deployable, not an in-process library

**Status:** Accepted
**Date:** 2026-10-19
**Related:** [Principle 6](../principles.md), [`templates/app.py`](../templates/app.py), [`templates/service/`](../templates/service/)

## Context

Test-data setup and multi-step orchestration logic is useful to more than
just the test runner — CI jobs, manual debugging, and other services all
occasionally need to "give me a delivered order" without importing
Python test internals. An in-process alternative (a module tests import
directly) couples every consumer to the test suite's language, dependency
set, and process lifetime.

## Decision

The QEP Service is a standalone FastAPI application (`app.py`, port 5000) with
its own Swagger UI, health check, and Docker image. Tests talk to it over
HTTP through a matching Python client SDK (`service/sdk/`) rather
than importing `service/` modules directly.

## Consequences

- Any HTTP-capable caller — curl, a browser, a non-Python service — can
  drive test-data creation, not just pytest.
- Running tests now requires the QEP Service to be up (`make
  service-local` or `docker compose up qep-service`) — an extra moving part
  compared to a pure-library approach.
- The HTTP boundary forces route handlers to stay thin (see
  `guides/service-guide.md`'s "Gotchas"), since logic that lived there
  would be invisible to non-Python callers.
