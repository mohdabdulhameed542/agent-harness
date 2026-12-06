import asyncio

from agent_harness.budget import Pricing
from agent_harness.pool import Pool
from agent_harness.review import RuleReviewer
from agent_harness.runner import BatchRunner
from agent_harness.task import Budget, Result, Task
from agent_harness.workers import FakeWorker, WorkerTarget


async def draft(task: Task, feedback: str | None) -> Result:
    text = f"Summary: {task.prompt}" if feedback else task.prompt
    return Result(text, 10, 8, 0.000026, "draft")


async def advise(task: Task, feedback: str | None) -> Result:
    return Result(f"Summary: {task.prompt}", 12, 8, 0.000112, "advisor")


async def main() -> None:
    worker = WorkerTarget("draft", FakeWorker(draft), Pricing(1, 2))
    advisor = WorkerTarget("advisor", FakeWorker(advise), Pricing(4, 8))
    pool = Pool({"summarize": {"normal": worker}}, advisor)
    runner = BatchRunner(pool, RuleReviewer(required_substrings=("Summary:",)))
    budget = Budget(max_tokens=512, max_cost_usd=0.01)
    tasks = [
        Task("notes", "The team moved the test run to Friday.", "summarize", budget),
        Task("handoff", "The queue needs an owner.", "summarize", budget, risky=True),
    ]
    batch = await runner.run_batch(tasks, max_concurrency=2)
    for outcome in batch.outcomes:
        print(outcome.task_id, outcome.status, outcome.escalation_reason or "worker")
        if outcome.result is not None:
            print(outcome.result.text)
    for entry in batch.ledger.entries:
        print(
            f"ledger {entry.task_id} attempt {entry.attempt} {entry.worker} {entry.phase} {entry.verdict}"
        )
    print(f"Batch usage: {batch.total_tokens} tokens, ${batch.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
