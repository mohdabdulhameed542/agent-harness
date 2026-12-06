# Agent Harness

agent-harness runs model-backed tasks in bounded batches. It reviews each result, retries with feedback, and reserves advisor calls for risky, critical, or repeatedly rejected work. Per-task budgets and a text-free ledger track usage across the batch.

## Quickstart

Run these commands from the repository root with Python 3.12.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -e .
python examples/batch_review.py
python -m pytest
```

In PowerShell, activate with `.\.venv\Scripts\Activate.ps1` in place of the `source` command.

## Requirements and permissions

The example and tests run offline after dependencies are installed. They require zero cloud accounts, tenant access, or credentials.

Live calls require an OpenAI-compatible endpoint and a key authorized to send `POST` requests to `/v1/chat/completions` for the configured model. A hosted endpoint may require an account or tenant to issue the key. The library needs no tenant administrator or cloud management permissions. Set the key in the environment variable named by `api_key_env` in [config.example.yaml](config.example.yaml). The endpoint must report prompt and completion token counts. Set both token prices in the worker configuration to calculate cost.

## Design

Pass caller-created tasks and a concurrency limit to `BatchRunner.run_batch`. `Pool.from_config` builds the worker table from validated YAML and a caller-owned `httpx.AsyncClient`. Routes match task kind and importance, with `"*"` as a fallback for the same importance. The advisor receives critical and risky tasks directly and gets one attempt after a worker exhausts its review retries.

Read the ordered outcomes and usage totals from the batch, or call `batch.ledger.write_jsonl(path)` to write attempt records. See [the dispatch and review flow](docs/design.md).

## Limitations

- The caller decomposes work into tasks. The runner holds history and ledger entries in memory for the batch.
- Estimates use one token per four input characters, rounded up, and a configured output allowance. The allowance is an estimate. A successful call can exceed the remaining budget, and a failed or timed-out call can incur charges the endpoint never reports.
- Redaction recognizes common credential shapes and email addresses. Encoded, split, or unfamiliar secrets can evade these patterns.
- Rule review checks the scrubbed result. Model review can make incorrect decisions, even with a valid JSON verdict.
