# Porting QEP to TypeScript

> **This is a design doc, not runnable code.** It shows how QEP's
> patterns — the API testing layer, the command pipeline with step
> contracts and resume, background jobs, and tiered caches — map onto a
> Fastify/TypeScript stack. For working code, see
> [`templates/`](../templates/) (Python). Treat the snippets below as a
> porting guide, not a package to `npm install`.

Every pattern maps directly. Where the Python version leans on ABCs,
decorators and Pydantic, TypeScript uses `abstract class`, interfaces,
generics and zod. The one real difference is concurrency: Python runs
jobs as asyncio tasks, Node runs them as promises on its single event
loop — the shape of the code is the same.

---

## Stack mapping

| Concern | Python (`templates/`) | TypeScript equivalent |
|---|---|---|
| QEP Service | FastAPI | Fastify |
| HTTP client | httpx | native `fetch` (or axios) |
| GraphQL client (optional) | gql, if your backend is GraphQL | graphql-request |
| Test runner | pytest | Vitest or Jest |
| Data models | Pydantic `BaseModel` | zod schemas (+ inferred types) |
| Fake data | Faker | @faker-js/faker |
| TTL cache | cachetools `TTLCache` | lru-cache (with `ttl`) |
| Background jobs | asyncio tasks + `JobManager` | promises + `JobManager`, `p-limit` for the concurrency cap |
| Job store upgrade path ([ADR 0010](../decisions/0010-flows-run-as-background-jobs.md)) | Redis / a task queue | Redis / BullMQ |
| Env config | python-dotenv | dotenv |

---

## Repository structure

```
qep-ts/
├── src/
│   ├── core/
│   │   ├── commands/
│   │   │   ├── BaseCommand.ts        # step contract: requires / produces / isDone
│   │   │   ├── CommandPipeline.ts    # slices, skip-done, listener, errors
│   │   │   └── polling.ts            # pollUntil()
│   │   ├── factories/                # Customer, Address, OrderLifecycle, ...
│   │   ├── cache/                    # AuthCache, EntityCache, StaticCache
│   │   └── models/                   # zod schemas: order, customer, job
│   ├── apiClient/
│   │   ├── ApiSupport.ts             # the one shared fetch client
│   │   ├── payloads/                 # {Area}Payload — one method per endpoint
│   │   └── apiRequests/              # {Area}Api — one method per endpoint
│   ├── service/
│   │   ├── routes/                   # orderRoutes.ts (start job), jobRoutes.ts
│   │   ├── jobs/JobManager.ts        # background runs
│   │   ├── flow/                     # OrderLifecycleFlow.ts, orderResume.ts, steps/
│   │   └── sdk/                      # ServiceApi: orders.runLifecycle(), jobs.wait()
│   └── main/
│       ├── MainApi.ts                # every area's API on one object
│       └── MainFlow.ts               # api + factories + flows
├── tests/                            # core/, integration/, api/
├── app.ts                            # Fastify entry point
└── package.json / tsconfig.json
```

---

## API testing layer

Exactly two classes per *area* of the backend API, one method per
endpoint ([ADR 0006](../decisions/0006-payload-api-split.md)):

```typescript
export interface Payload {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  path: string;
  json?: Record<string, unknown>;
  params?: Record<string, string>;
}

export const OrderPayload = {
  submitOrder: (orderId: string): Payload => ({
    method: 'POST',
    path: `/orders/${orderId}/submit`,
  }),
  getOrder: (orderId: string): Payload => ({
    method: 'GET',
    path: `/orders/${orderId}`,
  }),
};

export class OrderApi {
  constructor(private readonly client: ApiSupport) {}

  submitOrder(orderId: string, isNeg = false) {
    return this.client.restRequest<Order>(
      OrderPayload.submitOrder(orderId), isNeg,
    );
  }
}
```

### `is_neg` → `isNeg`

The shared client returns the error body instead of throwing when
`isNeg` is set ([ADR 0003](../decisions/0003-is-neg-negative-test-mode.md)),
falls back to `{statusCode, text}` for non-JSON errors, and always
throws on network failures — exactly like the Python `ApiSupport`:

```typescript
async restRequest<T>(payload: Payload, isNeg = false): Promise<T> {
  const url = new URL(payload.path, this.apiUrl);
  for (const [k, v] of Object.entries(payload.params ?? {})) {
    url.searchParams.set(k, v);
  }
  let response: Response;
  try {
    response = await fetch(url, {
      method: payload.method,
      headers: this.headers(),
      body: payload.json ? JSON.stringify(payload.json) : undefined,
      signal: AbortSignal.timeout(this.timeoutMs),
    });
  } catch (err) {
    // DNS, refused connection, timeout: the environment is broken.
    throw new ResponseException(`${payload.method} ${payload.path} failed: ${err}`);
  }
  const text = await response.text();
  // JSON.parse, or this fallback object if the body isn't JSON.
  const body = parseOr(text, { statusCode: response.status, text });
  if (!response.ok) {
    if (isNeg) return body as T;
    throw new ResponseException(
      `${payload.method} ${payload.path} -> ${response.status}: ${text}`,
    );
  }
  return (text ? body : null) as T; // 204 No Content → null
}
```

---

## Command pipeline: step contracts and resume

Each step declares what it needs, what it leaves behind, and how to
tell that its work already exists
([ADR 0009](../decisions/0009-resume-from-entity-state.md)):

```typescript
export abstract class BaseCommand<M> {
  abstract readonly stepName: string;
  readonly requires: (keyof M)[] = [];
  readonly produces: (keyof M)[] = [];

  /** Used in resume mode: skip the step if its effect exists. */
  isDone(_client: MainApi, _model: M): boolean {
    return false;
  }

  abstract execute(client: MainApi, model: M): Promise<void>;
}

export interface PipelineListener {
  stepStarted(step: string): void;
  stepSkipped(step: string, reason: string): void;
  stepFinished(step: string, ms: number): void;
  stepFailed(step: string, error: unknown, ms: number): void;
}

const missing = <M>(model: M, fields: (keyof M)[]) =>
  fields.filter((f) => {
    const v = model[f] as unknown;
    return v == null || v === false || (Array.isArray(v) && v.length === 0);
  });

export class CommandPipeline {
  async execute<M>(
    commands: BaseCommand<M>[],
    client: MainApi,
    model: M,
    opts: {
      start?: string;
      stop?: string;
      skipDone?: boolean;
      listener?: PipelineListener;
    } = {},
  ): Promise<M> {
    const listener = opts.listener ?? loggingListener;
    for (const command of CommandPipeline.select(commands, opts.start, opts.stop)) {
      const step = command.stepName;
      if (opts.skipDone && command.isDone(client, model)) {
        listener.stepSkipped(step, 'already done');
        continue;
      }
      const lacking = missing(model, command.requires);
      if (lacking.length) {
        throw new StepPreconditionError(step, lacking.map(String));
      }
      listener.stepStarted(step);
      const began = performance.now();
      try {
        await command.execute(client, model);
        const notProduced = missing(model, command.produces);
        if (notProduced.length) {
          throw new Error(`${step} returned without setting ${notProduced.join(', ')}`);
        }
      } catch (err) {
        listener.stepFailed(step, err, performance.now() - began);
        // Carries the partial model: its orderId is how you resume.
        throw new StepExecutionError(step, model, err);
      }
      listener.stepFinished(step, performance.now() - began);
    }
    return model;
  }

  /** Validate a slice up front — unknown or reversed names throw. */
  static select<M>(commands: BaseCommand<M>[], start?: string, stop?: string) {
    const names = commands.map((c) => c.stepName);
    for (const [label, value] of [['start', start], ['stop', stop]] as const) {
      if (value != null && !names.includes(value)) {
        throw new PipelineConfigError(
          `Unknown ${label} step '${value}'. Valid steps: ${names.join(', ')}`,
        );
      }
    }
    const first = start ? names.indexOf(start) : 0;
    const last = stop ? names.indexOf(stop) : names.length - 1;
    if (last < first) {
      throw new PipelineConfigError(`stop step '${stop}' comes before start step '${start}'`);
    }
    return commands.slice(first, last + 1);
  }
}
```

A step with its contract, and a background step that also handles being
resumed mid-flight (start it only if it isn't already running, then
wait):

```typescript
class SubmitOrder extends BaseCommand<OrderLifecycle> {
  readonly stepName = 'SubmitOrder';
  readonly requires: (keyof OrderLifecycle)[] = ['orderId', 'items'];
  readonly produces: (keyof OrderLifecycle)[] = ['status'];

  isDone(_c: MainApi, m: OrderLifecycle) {
    return reached(m, 'SUBMITTED');
  }

  async execute(client: MainApi, m: OrderLifecycle) {
    applyOrder(m, await client.orders.submitOrder(m.orderId!));
  }
}

class RiskCheck extends BaseCommand<OrderLifecycle> {
  readonly stepName = 'RiskCheck';
  readonly requires: (keyof OrderLifecycle)[] = ['orderId'];
  readonly produces: (keyof OrderLifecycle)[] = ['riskScore'];

  isDone(_c: MainApi, m: OrderLifecycle) {
    return reached(m, 'RISK_APPROVED');
  }

  async execute(client: MainApi, m: OrderLifecycle) {
    if (m.status !== 'RISK_REVIEW') {
      applyOrder(m, await client.payments.startRiskCheck(m.orderId!));
    }
    // pollUntil() + fail fast on the backend's last_error, as in
    // Python's wait_for_order(); updates the model on failure too.
    applyOrder(m, await waitForOrder(client, m.orderId!, 'RISK_APPROVED', this.stepName));
  }
}
```

**Resume** is the same three moves as Python's `run_order_lifecycle`:
log in, rebuild the model from the backend, run with `skipDone`:

```typescript
export class MainFlow {
  // Composition, not inheritance (ADR 0007): commands get `this.api`.
  readonly api: MainApi;
  readonly orderFactory = new OrderLifecycleFactory();
  readonly orderFlow = new OrderLifecycleFlow();

  constructor(apiSupport?: ApiSupport) {
    this.api = new MainApi(apiSupport);
  }

  async runOrderLifecycle(params: OrderLifecycleParams, listener?: PipelineListener) {
    let model = this.orderFactory.create(params);
    if (!params.orderId) {
      return this.orderFlow.run(this.api, model, { ...params, listener });
    }
    await this.orderFlow.run(this.api, model, { start: 'Login', stop: 'Login' });
    model = await loadOrderLifecycle(this.api, params.orderId, model);
    return this.orderFlow.run(this.api, model, {
      start: params.start,
      stop: params.stop,
      skipDone: params.start == null,
      listener,
    });
  }
}
```

---

## Background jobs

A flow can take as long as its slowest dependency, so the service never
runs one inside an HTTP request
([ADR 0010](../decisions/0010-flows-run-as-background-jobs.md)). The
route validates, submits, and returns `202`; the caller polls.

```typescript
import pLimit from 'p-limit';

export class JobManager {
  private readonly jobs = new Map<string, Job>();
  private readonly limit = pLimit(Number(process.env.QEP_MAX_CONCURRENT_FLOWS ?? 20));

  submit(flow: string, params: unknown, runner: (l: PipelineListener) => Promise<unknown>): Job {
    const job: Job = { id: `job_${randomUUID().slice(0, 12)}`, flow, status: 'queued',
      params, completedSteps: [], skippedSteps: [], steps: [], createdAt: new Date() };
    this.jobs.set(job.id, job);
    // Not awaited: the promise *is* the background task.
    void this.limit(() => this.run(job, runner));
    return job;
  }

  private async run(job: Job, runner: (l: PipelineListener) => Promise<unknown>) {
    job.status = 'running';
    job.startedAt = new Date();
    try {
      job.result = await runner(jobListener(job)); // mirrors steps onto the job
      job.status = 'succeeded';
    } catch (err) {
      job.status = 'failed';
      job.error = String(err);
      if (err instanceof StepExecutionError) {
        job.failedStep = err.step;
        job.result = err.model; // partial model — resume by its orderId
      }
    } finally {
      job.currentStep = undefined;
      job.finishedAt = new Date();
    }
  }

  get(id: string) {
    return this.jobs.get(id); // plus TTL eviction of finished jobs
  }
}

// orderRoutes.ts
app.post('/api/orders/lifecycle/jobs', async (req, reply) => {
  const params = OrderLifecycleParams.parse(req.body);
  CommandPipeline.select(new OrderLifecycleFlow().getCommands(), params.start, params.stop);
  const job = app.jobs.submit('order_lifecycle', params,
    (listener) => new MainFlow().runOrderLifecycle(params, listener)); // one per job
  return reply.code(202).send(job);
});
app.get('/api/jobs/:id', async (req, reply) =>
  app.jobs.get(req.params.id) ?? reply.code(404).send({ detail: 'Job not found' }));
```

On the test side the SDK keeps a function-call shape:
`await service.orders.runLifecycle()` starts a job and polls
`GET /api/jobs/:id` until it finishes, throwing `FlowFailedError` (with
`.model.orderId`) on failure; `runBatch(10)` starts ten and waits for
all of them.

---

## Caches

The three tiers ([ADR 0005](../decisions/0005-tiered-ttl-cache.md))
become small classes over `lru-cache`, with a static `getInstance()` in
place of Python's `@singleton`. The login-once-per-user behaviour is
easier in Node than in Python: there's one event loop, so an in-flight
login promise can simply be shared instead of guarded by a lock:

```typescript
const inFlightLogins = new Map<string, Promise<Session>>();

async function sessionFor(client: MainApi, user: string, password: string) {
  const cached = AuthCache.getInstance().get(user);
  if (cached && !expiresSoon(cached) && (await stillAccepted(client, cached))) {
    return cached; // /auth/me check survives a backend restart
  }
  let pending = inFlightLogins.get(user);
  if (!pending) {
    pending = client.auth.login(user, password).finally(() => inFlightLogins.delete(user));
    inFlightLogins.set(user, pending);
  }
  const session = await pending; // 10 concurrent runs → 1 login
  AuthCache.getInstance().set(user, session);
  return session;
}
```

---

## What doesn't carry over cleanly

- **Validation.** Pydantic validates FastAPI request bodies for free.
  In Fastify, pick one source of truth: zod schemas (parse in the
  handler, as above) or Fastify's JSON Schema validation — don't
  maintain both.
- **`requires` / `produces` typing.** Python checks field names at run
  time; in TypeScript, type them as `(keyof M)[]` so a typo fails to
  compile. The emptiness check (`null`, `false`, empty array) is still a
  run-time check.
- **Unhandled rejections.** A background job's promise is never
  awaited by the route, so every failure must be caught inside
  `JobManager.run` — an escaped rejection can crash the Node process,
  where Python would only log an unretrieved task exception.
- **Shutdown.** Python's lifespan cancels running jobs. Node has no
  task cancellation; pass an `AbortSignal` through the runner if you
  need to stop jobs on shutdown.

This document covers the parts that differ meaningfully from the
Python templates. The Fastify app entry, `MainApi`, factories, the
resume loader, Vitest fixtures, Dockerfile and Makefile follow the same
shape as their Python counterparts in [`templates/`](../templates/),
rewritten in TypeScript idiom.
