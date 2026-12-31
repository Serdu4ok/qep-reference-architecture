# ADR 0005: Tiered TTL caches instead of one general-purpose cache

**Status:** Accepted
**Date:** 2026-10-19
**Related:** [Principle 5](../principles.md), [`templates/core/cache/auth_cache.py`](../templates/core/cache/auth_cache.py)

## Context

Three very different kinds of data get reused across a test session: auth
tokens (security-sensitive, should expire relatively soon), generated
entities (expensive to recreate, safe to reuse for hours), and static
reference data (effectively immutable for the session). A single cache
with one TTL forces a compromise that's wrong for at least one of the
three.

## Decision

Three singleton caches — `AuthCache` (30 min TTL), `EntityCache` (3 hour
TTL), `StaticCache` (3 hour TTL) — each a `cachetools.TTLCache` wrapped by
the `@singleton` decorator, keyed by role string, in
`core/cache/auth_cache.py`. The reference order flow uses two of
them:

- **`AuthCache`** — the `Login` step reuses a cached session for the
  same user. One login runs at a time per user, so 10 concurrent
  runs log in once. A cached token is reused only if it isn't about
  to expire and `/auth/me` still accepts it, so a backend restart
  can't break a run. The 30-minute TTL must stay below the backend's
  token lifetime (60 minutes on the demo backend).
- **`StaticCache`** — `LoadCatalog` fetches the product list once.
  Slightly stale stock is acceptable for *choosing* products; the
  backend still enforces real stock when inventory is reserved.

`EntityCache` stays an optional building block — nothing in the demo
flow needs to reuse a generated entity across runs. The QEP Service's
`/cache` routes expose `AuthCache` status and clearing.

## Consequences

- Integration tests pin the effect: 3 sequential runs → 1 login,
  10 concurrent runs → 1 login, 3 runs → 1 catalog request.
- Auth tokens age out independently of (and faster than)
  entity/static data, so a long test session doesn't silently reuse a stale token
  past its real expiry.
- Three caches to reason about instead of one — a new contributor has to
  learn which tier a new kind of data belongs in.
- All three share the same `@singleton` + role-keyed shape, so the
  pattern is easy to extend with a fourth tier if a new data lifetime
  class emerges.
