# ADR 0001: Standardize on one shared transport client, not many

**Status:** Accepted
**Date:** 2026-10-19
**Related:** [Principle 4](../principles.md), [`templates/api_client/api_support.py`](../templates/api_client/api_support.py)

## Context

A test framework needs exactly one way to talk to the backend under
test, shared by every domain. The choice of *protocol* — REST, GraphQL,
gRPC, whatever the backend actually speaks — is a project-specific
decision with no universally correct answer. What matters architecturally
is that there's a single `ApiSupport`-shaped client that owns auth
and error handling, so every domain wrapper is thin regardless
of which protocol sits underneath.

**This reference implementation uses REST** (`httpx.AsyncClient`) because
that's the simplest protocol to demonstrate the pattern against a public
test backend (the bundled demo backend), not because REST is architecturally
superior to GraphQL for this purpose. If your backend is GraphQL-only,
build `ApiSupport` as a `gql`/`AIOHTTPTransport` wrapper instead — every
other decision in this architecture (payload/API split, `is_neg`, caching,
pipeline) carries over unchanged.

## Decision

One shared client class owns the transport (`ApiSupport` here, built on
REST via `httpx`). `{Domain}Payload` classes build protocol-shaped
requests; `{Domain}API` classes execute them through the one shared
client. No domain code instantiates its own HTTP/GraphQL client, and no
domain code is written against two transports at once.

## Consequences

- Every domain gets the full feature set (bearer-token auth, `is_neg`,
  error wrapping in `ResponseException`) for free, because there's only
  one transport implementation to build it into. Cross-cutting additions
  such as retries belong in `ApiSupport` too, never in domain classes.
- Adopters on a different protocol than this reference implementation
  (GraphQL, gRPC) must write their own `ApiSupport` — a real cost, but a
  one-time one, since the payload/API split (ADR 0006) and every
  principle above it is protocol-agnostic.
- Supporting two protocols in one `ApiSupport` (e.g. GraphQL for queries
  plus REST for file uploads, a common real-world mix) is possible but
  means every method needs to be explicit about which protocol it's
  using — don't let that ambiguity leak into
  `{Domain}Payload`/`{Domain}API` classes.
