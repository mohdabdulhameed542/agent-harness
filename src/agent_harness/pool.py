from collections.abc import Mapping
from typing import Self

import httpx

from .config import HarnessConfig, WorkerImportance
from .task import Task
from .workers import OpenAICompatibleWorker, WorkerTarget


class Pool:
    def __init__(
        self,
        routes: Mapping[str, Mapping[WorkerImportance, WorkerTarget]],
        advisor: WorkerTarget,
    ) -> None:
        self._routes = {kind: dict(tiers) for kind, tiers in routes.items()}
        self.advisor = advisor

    @classmethod
    def from_config(cls, config: HarnessConfig, client: httpx.AsyncClient) -> Self:
        workers: dict[str, WorkerTarget] = {}
        for name, spec in config.workers.items():
            pricing = spec.pricing()
            worker = OpenAICompatibleWorker(
                name,
                base_url=spec.base_url,
                model=spec.model,
                api_key_env=spec.api_key_env,
                pricing=pricing,
                client=client,
                max_tokens_field=spec.max_tokens_field,
            )
            workers[name] = WorkerTarget(name, worker, pricing)
        routes = {
            kind: {importance: workers[name] for importance, name in tiers.items()}
            for kind, tiers in config.routes.items()
        }
        return cls(routes, workers[config.advisor])

    def pick(self, task: Task) -> WorkerTarget:
        if task.importance == "critical" or task.risky:
            return self.advisor
        target = self._routes.get(task.kind, {}).get(task.importance)
        if target is None:
            target = self._routes.get("*", {}).get(task.importance)
        if target is None:
            raise LookupError("No worker route for the task kind and importance")
        return target
