# Contributing

QEP is a reference architecture — principles, ADRs, diagrams, guides,
and a runnable reference implementation (`templates/`) driving the
bundled demo backend (`demo_backend/`). Contributions should keep those
layers in sync: a code change in `templates/` that contradicts
`principles.md` or an ADR is a bug, not a feature.

The project is maintained on a best-effort basis: issues and pull
requests are welcome and read, but there's no guaranteed response time
or release schedule. AI-assisted contributions are fine — the project
itself was built that way — as long as you have reviewed the change
and the tests below pass.

QEP is copyright Converge Inc. and released under the
[MIT License](LICENSE); contributions are accepted under the same
license.

## Proposing an architecture change

1. Copy [`decisions/template.md`](decisions/template.md), number it
   sequentially, and fill in Context / Decision / Consequences. See
   [`decisions/README.md`](decisions/README.md) for the full index and
   process notes.
2. If the change affects request flow, update or add a diagram in
   [`diagrams/`](diagrams/).
3. If the change is user-facing, implement it in `templates/` and update
   the relevant guide in [`guides/`](guides/).

Keep ADR status at `Proposed` until the decision is actually implemented
in `templates/`, then flip it to `Accepted`. If a later ADR reverses an
earlier one, mark the old one `Superseded by ADR NNNN` rather than
deleting it.

## Extending `templates/` for your own domain

- Adding a REST operation: see
  [`guides/api-client-guide.md`](guides/api-client-guide.md).
- Adding a QEP Service route + client method: see
  [`guides/service-guide.md`](guides/service-guide.md).

Reuse existing abstractions in `core/` (`BaseEntity`, `BaseFactory`,
`BaseCommand`/`BaseFlow`, the tiered caches) rather than introducing
parallel ones — if an abstraction doesn't fit your case, that's worth an
ADR, not a workaround.

## Before opening a PR

- `cd templates && make lint && make test-unit && make test-integration`
  must pass — none of them needs a server or the network.
- If you changed request flow or anything under `service/`, also run
  `make test-api` against a running demo backend and QEP Service
  (`make demo-backend` + `make service-local`, or
  `docker compose run --rm test`).
- Changes to `demo_backend/` need `cd demo_backend && make lint && make test`.
- CI runs all of the above on every pull request.
- If you touched docs, re-check cross-links between `principles.md`,
  `decisions/`, `diagrams/`, and `guides/` — stale links are worse than
  no links.
