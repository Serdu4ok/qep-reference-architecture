## What and why

<!-- What does this change, and why? Link the issue if there is one. -->

## Checklist

See `CONTRIBUTING.md` for details.

- [ ] `cd templates && make lint && make test-unit && make test-integration` passes
- [ ] If `service/` or the request flow changed: `make test-api` passes against a running demo backend and QEP Service
- [ ] If `demo_backend/` changed: `cd demo_backend && make lint && make test` passes
- [ ] If an architecture pattern changed: an ADR in `decisions/` is added or updated
- [ ] Docs and cross-links (`principles.md`, `decisions/`, `diagrams/`, `guides/`) match the change
