import asyncio
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from math import fsum, isfinite
from typing import Literal

from .budget import BudgetTracker, OverBudget
from .ledger import AttemptVerdict, Ledger, LedgerEntry
from .pool import Pool
from .redact import Redactor
from .review import Reviewer, Verdict
from .task import Result, Task
from .workers import WorkerTarget

type Status = Literal["accepted", "rejected", "failed", "timeout", "over_budget"]
type EscalationReason = Literal["risky", "critical", "review_rejected"]


@dataclass(frozen=True, slots=True)
class TaskOutcome:
    task_id: str
    status: Status
    tokens: int
    cost_usd: float
    result: Result | None
    escalation_reason: EscalationReason | None
    reasons: tuple[str, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class BatchResult:
    outcomes: tuple[TaskOutcome, ...]
    ledger: Ledger

    @property
    def total_tokens(self) -> int:
        return sum(outcome.tokens for outcome in self.outcomes)

    @property
    def total_cost_usd(self) -> float:
        return fsum(outcome.cost_usd for outcome in self.outcomes)


class BatchRunner:
    def __init__(
        self,
        pool: Pool,
        reviewer: Reviewer,
        *,
        max_attempts: int = 2,
        task_timeout: float = 30.0,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("Maximum attempts must be positive")
        if not isfinite(task_timeout) or task_timeout <= 0:
            raise ValueError("Task timeout must be finite and positive")
        self.pool = pool
        self.reviewer = reviewer
        self.max_attempts = max_attempts
        self.task_timeout = task_timeout
        self.redactor = Redactor()

    async def run_batch(
        self, tasks: Sequence[Task], max_concurrency: int
    ) -> BatchResult:
        if max_concurrency < 1:
            raise ValueError("Maximum concurrency must be positive")
        semaphore = asyncio.Semaphore(max_concurrency)
        ledger = Ledger()

        async def run(task: Task) -> TaskOutcome:
            async with semaphore:
                return await self._run_task(task, ledger)

        outcomes = await asyncio.gather(*(run(task) for task in tasks))
        return BatchResult(tuple(outcomes), ledger)

    async def _run_task(self, task: Task, ledger: Ledger) -> TaskOutcome:
        tracker = BudgetTracker(task.budget)
        task_id = self.redactor.text(task.id, Counter())
        escalation: EscalationReason | None = None
        if task.risky:
            escalation = "risky"
        elif task.importance == "critical":
            escalation = "critical"

        def outcome(
            status: Status, result: Result | None = None, reasons: tuple[str, ...] = ()
        ) -> TaskOutcome:
            return TaskOutcome(
                task_id,
                status,
                tracker.tokens,
                float(tracker.cost_usd),
                result,
                escalation,
                tuple(self.redactor.text(reason, Counter()) for reason in reasons),
            )

        deadline = asyncio.timeout(self.task_timeout)
        try:
            async with deadline:
                target = self.pool.pick(task)
                if escalation is not None:
                    result, verdict = await self._attempt(
                        task, target, None, 1, True, tracker, ledger
                    )
                else:
                    history: list[str] = []
                    feedback: str | None = None
                    for number in range(1, self.max_attempts + 1):
                        result, verdict = await self._attempt(
                            task, target, feedback, number, False, tracker, ledger
                        )
                        if verdict.decision == "accept":
                            return outcome("accepted", result)
                        feedback = (
                            "\n".join(verdict.reasons) or "Review rejected the result"
                        )
                        history.append(
                            f"Attempt {number}\nResult:\n{result.text}\nReasons:\n{feedback}"
                        )
                    escalation = "review_rejected"
                    result, verdict = await self._attempt(
                        task,
                        self.pool.advisor,
                        "Previous attempts:\n\n" + "\n\n".join(history),
                        self.max_attempts + 1,
                        True,
                        tracker,
                        ledger,
                    )

                if verdict.decision == "accept":
                    return outcome("accepted", result)
                return outcome("rejected", reasons=verdict.reasons)
        except OverBudget:
            return outcome("over_budget")
        except TimeoutError:
            return outcome("timeout" if deadline.expired() else "failed")
        except asyncio.CancelledError:
            running = asyncio.current_task()
            if running is not None and running.cancelling():
                raise
            return outcome("failed")
        except Exception:
            return outcome("failed")

    async def _attempt(
        self,
        task: Task,
        target: WorkerTarget,
        feedback: str | None,
        number: int,
        escalated: bool,
        tracker: BudgetTracker,
        ledger: Ledger,
    ) -> tuple[Result, Verdict]:
        entries: list[LedgerEntry] = []

        async def dispatch(
            target: WorkerTarget,
            task: Task,
            feedback: str | None,
            phase: Literal["work", "review"],
        ) -> tuple[Task, Result]:
            input_findings: Counter[str] = Counter()
            safe_task = self.redactor.task(task, input_findings)
            safe_feedback = (
                None
                if feedback is None
                else self.redactor.text(feedback, input_findings)
            )
            entry = LedgerEntry(
                task_id=safe_task.id,
                worker=self.redactor.text(target.name, input_findings),
                attempt=number,
                phase=phase,
                escalated=escalated,
                input_findings=dict(input_findings),
            )
            entries.append(entry)
            ledger.entries.append(entry)

            cap = tracker.check_call(target.pricing, safe_task.prompt, safe_feedback)
            entry.dispatched = True
            result = await target.worker.run(
                safe_task, safe_feedback, max_output_tokens=cap
            )
            output_findings: Counter[str] = Counter()
            result = replace(
                result,
                text=self.redactor.text(result.text, output_findings),
                worker_name=self.redactor.text(result.worker_name, output_findings),
            )
            entry.output_findings = dict(output_findings)
            entry.input_tokens = result.input_tokens
            entry.output_tokens = result.output_tokens
            entry.cost_usd = result.cost_usd
            tracker.charge(result)
            return safe_task, result

        review_lock = asyncio.Lock()

        async def review_call(target: WorkerTarget, prompt: str) -> Result:
            async with review_lock:
                _, result = await dispatch(
                    target, replace(safe_task, prompt=prompt), None, "review"
                )
                return result

        decision: AttemptVerdict = "error"
        try:
            safe_task, result = await dispatch(target, task, feedback, "work")
            verdict = await self.reviewer.review(safe_task, result, call=review_call)
            if tracker.exhausted:
                raise OverBudget
            decision = verdict.decision
            return result, verdict
        except OverBudget:
            decision = "over_budget"
            raise
        except asyncio.CancelledError:
            decision = "cancelled"
            raise
        finally:
            for entry in entries:
                entry.verdict = decision
