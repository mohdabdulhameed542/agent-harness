# Agent Harness

agent-harness is a Python library that sends a batch of prompts to OpenAI-compatible chat endpoints. Each task runs under budget checks against estimated input and reported usage, and input beyond the estimate can still push a task past its limit. A rejected worker result is retried with the reviewer's feedback while attempts and budget remain, and review uses a configured advisor model or rules. Known credential patterns are redacted from prompts and results; see Limitations for what that covers.

## Quickstart

Run these commands from the repository root with Python 3.12 or newer.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -e .
python examples/batch_review.py
python -m pytest
```

The example uses fake workers, so it needs no endpoint. The first draft for `notes` lacks the `Summary:` prefix that the rule reviewer requires, so it is rejected and retried with the reviewer's feedback. `handoff` is marked risky and goes straight to the advisor. Expected output:

```text
notes accepted worker
Summary: The team moved the test run to Friday.
handoff accepted risky
Summary: The queue needs an owner.
ledger notes attempt 1 draft work reject
ledger notes attempt 2 draft work accept
ledger handoff attempt 1 advisor work accept
Batch usage: 56 tokens, $0.0002
```

In PowerShell, activate with `.\.venv\Scripts\Activate.ps1` in place of the `source` command.

## Requirements and permissions

The example and tests run offline once the dependencies are installed.

Live calls need an OpenAI-compatible endpoint and an API key that may call its chat completions route for the configured model. Put the key in the environment variable named by `api_key_env` in [config.example.yaml](config.example.yaml). The endpoint must return `usage` with prompt and completion token counts, and both token prices go in the worker configuration so cost can be computed.

`base_url` is the API root. A bare host such as `https://example.com` becomes `https://example.com/v1/chat/completions`. A URL with a path, such as `https://example.com/v1` or `https://example.com/v1beta/openai`, is used as given and only `/chat/completions` is appended.

To check a real endpoint, set `AGENT_HARNESS_LIVE=1`, `AGENT_HARNESS_LIVE_BASE_URL`, `AGENT_HARNESS_LIVE_MODEL`, and the key in `AGENT_HARNESS_LIVE_API_KEY` (or name another variable in `AGENT_HARNESS_LIVE_KEY_ENV`), then run `python -m pytest tests/test_live.py`. The test sends one short prompt and is skipped otherwise.

## Design

Pass caller-created tasks and a concurrency limit to `BatchRunner.run_batch`. `Pool.from_config` builds the worker table from validated YAML and a caller-owned `httpx.AsyncClient`. Routes match task kind and importance, with `"*"` as a fallback for the same importance. The advisor receives critical and risky tasks directly and gets one attempt after a worker exhausts its review retries.

Read the ordered outcomes and usage totals from the batch, or call `batch.ledger.write_jsonl(path)` to write attempt records. See [the dispatch and review flow](docs/design.md).

## Limitations

- The caller decomposes work into tasks. The runner holds history and ledger entries in memory for the batch.
- Input size is estimated at one token per four characters, rounded up, and each call is checked against the estimate plus the configured output allowance. Every request also carries an output limit field, `max_completion_tokens` by default, set to the smaller of the remaining token budget and the output the remaining cost budget can pay for. Input beyond the estimate can still push a task over its limit, and a failed or timed-out call can incur charges the endpoint never reports. A task ends as `over_budget` when the remaining allowance for output is below one token.
- Some OpenAI-compatible servers accept only `max_tokens`; set `max_tokens_field: max_tokens` on those workers. OpenAI documents `max_tokens` as [deprecated in favor of `max_completion_tokens`](https://platform.openai.com/docs/api-reference/chat/create) and incompatible with its o-series models.
- Budgets apply per task. The batch has no combined cap.
- Redaction covers private keys, URL and connection-string passwords, bearer tokens (16 or more characters), JWTs, `sk-` API keys, GitHub tokens (`ghp_` and `github_pat_`), Slack tokens (`xox` and `xapp`), HTTP Basic authorization headers, AWS access key IDs, Google API keys, and email addresses. Encoded, split, or unfamiliar secrets can evade these patterns.
- The text in each returned `Result` is the scrubbed text. The ledger holds no prompt or reply text; [docs/design.md](docs/design.md) lists what each row records. A reply that contains an email address or a matching token comes back with a placeholder such as `[EMAIL]` in its place.
- Model review wraps the task and the result in marked sections and tells the reviewer to treat them as data, which makes prompt injection harder but cannot rule it out. Use rule review or a human check where a wrong verdict is costly.
- The runner depends on the task deadline for time limits. A client created with `timeout=None` has no timeout of its own.
