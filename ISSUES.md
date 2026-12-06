# Good first issues

## Report a route lookup failure by category

`good first issue`, `enhancement`

`Pool.pick` raises `LookupError` when no route matches, and the batch records it like any other failure. Give that case its own outcome status so callers can tell a configuration gap from a worker error.

Done when:

- A missing route produces a distinct status.
- A batch with one missing route still finishes its other tasks.

## Summarize redaction counts by type

`good first issue`, `enhancement`

Totals of redaction findings by placeholder type would show which secrets show up most often. Add a helper on the batch that sums the ledger's `input_findings` and `output_findings` separately.

Expected behavior: an empty ledger returns two empty mappings, and the JSON Lines format does not change.

## Document custom worker integration

`good first issue`, `documentation`

Add `examples/custom_worker.py` that wraps an async function as a `Worker`, returns usage, and binds a `Pricing` schedule through `WorkerTarget`. It should run offline and pass `mypy --strict`, which CI already covers for `examples/`.

## Demonstrate a task timeout offline

`good first issue`, `documentation`

The task deadline starts when a task acquires its concurrency slot, not when it is queued. The deadline explanation is in `docs/design.md`. Add a small offline worker to `examples/batch_review.py` that sleeps past a short timeout, so running the example produces a `timeout` outcome.
