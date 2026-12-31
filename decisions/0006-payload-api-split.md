# ADR 0006: Split request construction (Payload) from execution (API)

**Status:** Accepted
**Date:** 2026-10-19
**Related:** [Principle 1](../principles.md), [`templates/api_client/payloads/`](../templates/api_client/payloads/), [`templates/api_client/api_requests/`](../templates/api_client/api_requests/)

## Context

Building request variables and actually sending the request are
different concerns with different failure modes — one is pure data
transformation, the other is I/O. This is true whether the request is a
GraphQL query or a REST payload. Combining both in one class makes the
request-building logic hard to test without a live backend and tempts
domain code into constructing variables inline, duplicating logic across
methods.

## Decision

Every area (a slice of the backend API such as Auth or Payments) gets
exactly two classes — not two per endpoint: `{Domain}Payload` (all `@staticmethod`,
builds a `Payload(method, path, json, params)` from Python arguments,
zero I/O) and `{Domain}API` (constructor takes the shared `ApiSupport`
client, each method builds a payload then awaits
`self._rest(payload, is_neg)`).

## Consequences

- Payload classes are trivially unit-testable (assert on the dict shape)
  without mocking a network call.
- Adding a new operation to an existing area means adding one method
  to each of two existing classes, in two directories — a little more
  ceremony than one combined class. A new area adds two files.
- `api_support.py` never needs to change when a new domain or operation
  is added; it only grows if the transport itself changes.
