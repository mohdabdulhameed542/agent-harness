# Changelog

This file follows the Keep a Changelog format.

## [0.1.0] - 2026-12-06

### Added

- Ordered batch dispatch with worker routing, concurrency limits and task deadlines.
- Rule and model review. Rejected results are retried with feedback, and a stronger advisor takes risky or critical tasks and tasks that keep failing review. The model reviewer prompt uses nonce-marked, delimited sections.
- Token and cost limits per task. Every worker request carries an output limit derived from the remaining budget, sent as `max_completion_tokens` unless the worker sets `max_tokens_field: max_tokens`.
- Credential redaction for prompts and results (private keys, URL passwords, bearer tokens, JWTs, `sk-` keys, GitHub and Slack tokens, HTTP Basic headers, AWS access key IDs, Google API keys, email addresses), and JSON Lines attempt reporting.
- An offline example, tests, and CI on Python 3.12 and 3.14. A live endpoint smoke test runs when `AGENT_HARNESS_LIVE=1`.
