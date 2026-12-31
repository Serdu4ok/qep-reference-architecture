# Security Policy

## Reporting a vulnerability

**Please don't open a public issue for a security problem.** Report it
privately through GitHub instead:

1. Open the repository's **Security** tab.
2. Choose **Report a vulnerability**.
3. Describe the problem, how to reproduce it, and what an attacker
   could do with it.

Only the maintainers can see the report. We'll acknowledge it and keep
you updated while it's investigated. QEP is maintained on a best-effort
basis, so there's no guaranteed response time, but security reports
are handled before other work.

## Supported versions

QEP is a reference architecture that you copy and adapt, not a
versioned package. Fixes go to the `main` branch only; if you copied
QEP into your own project, compare your copy with `main` to pick up a
fix.

## What counts as a vulnerability

In scope — please report:

- A flaw in the reference code (`templates/`) that would let a caller
  do something the documentation says they can't, such as reading
  another run's credentials or results.
- Credentials, tokens or secrets accidentally committed to the
  repository.
- A dependency with a known vulnerability that affects how QEP uses it.

Not vulnerabilities — these are documented design choices that each
adopter decides on (see "Running it safely" in the
[README](README.md)):

- The QEP Service has **no authentication** in this example. Anyone
  who can reach its port can start jobs.
- Error responses include error messages, to help testers debug.
- The demo backend ships a **public demo login** (`qa_user` /
  `qa_password`) and keeps all data in memory. It is a fake system to
  test against and should never be exposed publicly.
- QEP can run against any environment `API_URL` points to, including
  production; whether to allow that is each team's decision.
