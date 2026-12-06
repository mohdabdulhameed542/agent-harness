# Draft issues

## Report a route lookup failure by category

Labels `good first issue`, `enhancement`

Expose a fixed failure code when the worker table has no matching route.

Acceptance criteria

- The outcome distinguishes a missing route from a worker failure.
- A batch with one missing route still completes its other tasks.

## Summarize redaction counts by type

Labels `good first issue`, `enhancement`

Add a batch helper that totals input and output findings in the attempt ledger.

Acceptance criteria

- The helper returns separate input and output counts by placeholder type.
- An empty ledger returns empty counts, and the JSON Lines format stays compatible.

## Document custom worker integration

Labels `good first issue`, `documentation`

Add a short example for adapting an async callable to the worker protocol.

Acceptance criteria

- The example shows how to return usage and bind a pricing schedule.
- The example runs offline and passes strict type checking.

## Describe timeout placement in the offline example

Labels `good first issue`, `documentation`

Explain how a queued task's timeout differs from the time it waits for a concurrency slot.

Acceptance criteria

- A short note says when the timeout starts and which calls share it.
- The example demonstrates a task timeout using an offline worker.
