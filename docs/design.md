# Dispatch and review

The caller supplies task IDs, prompts, routing keys, budgets, and a concurrency limit. Each task holds a semaphore slot through routing, dispatch, review, retries, and any advisor call. The task deadline starts when it acquires the slot. Batch outcomes follow input order, while the ledger follows attempt start order.

```mermaid
sequenceDiagram
    participant Caller
    participant Runner
    participant Worker
    participant Reviewer
    participant Advisor

    Caller->>Runner: Submit task in batch
    alt Risky or critical
        Runner->>Advisor: Scrub task, check budget, dispatch
        Advisor-->>Runner: Result and usage
        Runner->>Reviewer: Review scrubbed advisor result
        Reviewer-->>Runner: Final verdict
    else Normal routing
        Runner->>Worker: Scrub task, check budget, dispatch
        Worker-->>Runner: Result and usage
        Runner->>Reviewer: Review scrubbed result
        Reviewer-->>Runner: Verdict and reasons
        alt Accepted
            Runner-->>Caller: Outcome, usage, and attempt ledger
        else Rejected
            loop While rejected and worker attempts remain
                Runner->>Worker: Scrub feedback, check budget, retry
                Worker-->>Runner: Result and usage
                Runner->>Reviewer: Review scrubbed result
                Reviewer-->>Runner: Verdict and reasons
            end
            opt Worker attempts exhausted without acceptance
                Runner->>Advisor: Scrub task and history, check budget, dispatch
                Advisor-->>Runner: Result and usage
                Runner->>Reviewer: Review scrubbed advisor result
                Reviewer-->>Runner: Final verdict
            end
        end
    end
    Runner-->>Caller: Outcome, usage, and attempt ledger
```

`max_attempts` includes the first call to the selected worker. An acceptance ends that task. Advisor calls use a single attempt and face the same review gate. The advisor receives rejected results and reasons after a retry sequence. A worker exception ends its task with a failed outcome.

Before each dispatch the runner checks estimated tokens and cost, then sends the configured output limit field (`max_completion_tokens` unless the worker sets `max_tokens_field`) computed from the remaining token and cost budget. It accounts for reported usage before returning the result or starting another call. An estimated or reported overage ends the task. Model review uses the same dispatch path and task budget, so a result can fit the budget while its review exceeds it. Each model review call has a ledger row linked to its work attempt.

The redactor scans task text and metadata, feedback, and returned results. Reviewers receive scrubbed tasks and results. The model reviewer places each between begin and end markers with a random per-prompt nonce, escapes angle-bracket runs inside the content, and tells the model to treat the sections as data.

Ledger rows contain no prompt or result text. Each row holds a scrubbed task ID and worker label, usage, the verdict, escalation flags, and counts by redaction type.

Returned results carry the scrubbed text, so a reply with an email address or token comes back with a placeholder. Workers receive the environment key separately as an HTTP authorization header. Dispatch through the runner to apply these controls.
