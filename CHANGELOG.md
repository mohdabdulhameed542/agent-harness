# Changelog

This file follows the Keep a Changelog format.

## [0.1.0] - 2026-12-06

### Added

- Ordered batch dispatch with worker routing, concurrency limits, and task deadlines.
- Rule and model review, feedback retries, and advisor escalation.
- Per-task token and cost limits, credential redaction, and JSON Lines attempt reporting.
- Offline example, test suite, and CI checks on Python 3.12 and 3.14.
- Optional live endpoint smoke test, enabled with `AGENT_HARNESS_LIVE=1`.
- Redaction for `sk-` keys, GitHub and Slack tokens, and HTTP Basic authorization headers.
- `max_tokens` on every worker request, derived from the remaining task budget.
- Delimited, nonce-marked reviewer prompt for model review.
