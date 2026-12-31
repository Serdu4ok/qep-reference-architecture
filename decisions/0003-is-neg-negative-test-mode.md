# ADR 0003: `is_neg` flag instead of try/except for negative tests

**Status:** Accepted
**Date:** 2026-10-19
**Related:** [Principle 2](../principles.md), [`templates/api_client/api_support.py`](../templates/api_client/api_support.py)

## Context

Negative tests (asserting an operation *fails* with a specific error) are
as common as positive tests, but a client that always raises on error
forces every negative test to wrap the call in try/except and inspect the
caught exception — boilerplate that positive tests don't need and that
obscures the assertion being made.

## Decision

`rest_request(payload, is_neg=False)` accepts an `is_neg` flag. When
`True`, a caught `httpx.HTTPStatusError` (this reference implementation's
REST exception type) has its JSON body returned as a plain dict instead
of being re-raised. A negative test reads as a one-line assertion on that
dict, no try/except required. A GraphQL-backed `ApiSupport` applies the
identical flag to whatever exception its client raises (e.g.
`TransportQueryError`) — the `is_neg` contract doesn't care which
protocol produced the error.

## Consequences

- Negative and positive tests have symmetric call shapes:
  `await api.payments.authorize_payment(order_id, is_neg=True)` reads
  just like the success path.
- Every `{Domain}API` method that negative tests might call must
  explicitly thread `is_neg: bool = False` through — forgetting it on a
  new method silently forces callers back to try/except.
- Error bodies that aren't JSON come back as
  `{"status_code": ..., "text": ...}` rather than crashing the error
  path. A GraphQL client would parse its own error type here — the
  `is_neg` contract stays the same, only the parsing changes.
- `is_neg` covers *API* errors only. Transport failures (DNS, timeouts,
  refused connections) always raise `ResponseException`, because they
  mean the environment is broken, not that the API said no.
