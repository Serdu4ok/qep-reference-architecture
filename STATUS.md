# Project Status

What exists today, and what's deliberately not done yet. See
[`README.md`](README.md) for what QEP is, how it compares to related
tools, and the reading order.

---

## What's included

- **Principles** — [`principles.md`](principles.md): 9 design principles,
  each linked to the ADR or diagram that expands on it.
- **Decisions** — 10 Nygard-style ADRs in [`decisions/`](decisions/), with
  an index and a template for new ones.
- **Diagrams** — 6 Mermaid diagrams in [`diagrams/`](diagrams/), each
  renders standalone on GitHub/GitLab.
- **Guides** — step-by-step extension guides for the API client and the
  QEP Service in [`guides/`](guides/).
- **Templates** — a runnable Python reference implementation in
  [`templates/`](templates/): a 16-step order lifecycle (login →
  customer → order → risk check → payment → inventory → invoice →
  shipping → delivery) across six API areas, with three test tiers —
  unit (`make test-unit`), in-process integration against the demo
  backend (`make test-integration`), and live over HTTP
  (`make test-api`). Any slice can run (`start`/`stop`), and an
  existing order resumes from its real state (`order_id`) — including
  after a failed step — guarded by per-step `requires`/`produces`
  contracts. Every run is a background job (start, then poll), so a
  15-minute flow is fine and N orders run concurrently; logins and the
  catalog are cached across runs.
- **Demo backend** — [`demo_backend/`](demo_backend/README.md): the
  system under test. Fake order fulfilment with realistic delays
  (~15 min per order on `realistic`, ~10 s on `fast`), background
  steps that must be polled, strict state transitions, and failure
  injection.
- **CI** — [`.github/workflows/ci.yml`](.github/workflows/ci.yml):
  lint, unit, integration and live tests on every push and pull
  request — everything runs on the CI runner, no third-party API.
- **Examples** — [`examples/typescript-port.md`](examples/typescript-port.md),
  a porting guide for a Fastify/TypeScript stack (design doc, not
  runnable code).
- MIT [`LICENSE`](LICENSE) (copyright Converge Inc.),
  [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md)
  (private vulnerability reporting), issue and pull request templates,
  and Dependabot for dependency updates (`.github/`).

## Out of scope by design

Reporting, dashboards, test-case management and test scheduling. QEP
is the test-data and workflow layer of a quality-engineering platform;
its job records and step events are the hooks for building those.

## Left to each adopter

These are deliberate omissions — decisions that depend on your system
and your company. See "Running it safely" in the [README](README.md).

- **Environment guard.** Whether QEP may run against production is
  your call; this example doesn't enforce any environment rule.
- **Authentication on the QEP Service.** Not included; recommended for
  anything shared.
- **Test-data cleanup.** Generated data is marked (`@example.test`
  emails) but never deleted by this example.

## Known gaps

- **No packaging.** `templates/` is copy-and-adapt by design.
  `pyproject.toml` holds tool config (ruff, pytest) only; there's no
  installable package or scaffolding CLI.
- **Jobs live in memory.** Restarting the QEP Service loses running
  and finished jobs (a lost run resumes by `order_id`). Multiple
  replicas would need a shared job store — see ADR 0010.
- **TypeScript example is prose-only.** A runnable `templates-ts/`
  sibling is a possible future addition.

## Possible next steps

1. Optional persistent job store (Redis) as a worked example of the
   ADR 0010 upgrade path.
2. Decide whether to build `templates-ts/` or keep the TypeScript port
   as a guide.
