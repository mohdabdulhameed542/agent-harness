# Security policy

## Reporting a vulnerability

Report vulnerabilities privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. Do not open a public issue for a security problem.

Include what you found, how to reproduce it, and the impact you expect. You should get an acknowledgement within seven days.

## Scope

This repository is a Python library that dispatches prompts to OpenAI-compatible endpoints. In scope:

- Input that bypasses credential redaction in prompts, feedback, results, or the attempt ledger, for a pattern the README lists as covered.
- Prompt injection that lets a task result steer the model reviewer's verdict despite the marked, escaped sections.
- Any path that writes the API key from `api_key_env` to a log, ledger row, exception message, or request to another host.

Out of scope: vulnerabilities in the model providers or endpoints you point the library at, and secrets that fall outside the documented redaction patterns. Report provider issues to the provider.

## Supported versions

Only the latest release on the default branch receives fixes.
