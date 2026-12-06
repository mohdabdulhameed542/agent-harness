import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import httpx
from pydantic import BaseModel, Field, ValidationError

from .budget import Pricing
from .task import Result, Task


class Worker(Protocol):
    async def run(self, task: Task, feedback: str | None) -> Result: ...


@dataclass(frozen=True, slots=True)
class WorkerTarget:
    name: str
    worker: Worker
    pricing: Pricing


class WorkerError(Exception):
    """A worker could not return a result with usage."""


class _Message(BaseModel):
    content: str


class _Choice(BaseModel):
    message: _Message


class _Usage(BaseModel):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class _Completion(BaseModel):
    choices: list[_Choice] = Field(min_length=1)
    usage: _Usage


class OpenAICompatibleWorker:
    def __init__(
        self,
        name: str,
        *,
        base_url: str,
        model: str,
        api_key_env: str,
        pricing: Pricing,
        client: httpx.AsyncClient,
    ) -> None:
        self.name = name
        base_url = base_url.rstrip("/")
        api_root = base_url if base_url.endswith("/v1") else f"{base_url}/v1"
        self.url = f"{api_root}/chat/completions"
        self.model = model
        self.api_key_env = api_key_env
        self.pricing = pricing
        self.client = client

    async def run(self, task: Task, feedback: str | None) -> Result:
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise WorkerError("The configured API key is missing")
        messages = [{"role": "user", "content": task.prompt}]
        if feedback:
            messages.append({"role": "user", "content": feedback})

        try:
            response = await self.client.post(
                self.url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": self.model, "messages": messages},
                follow_redirects=False,
            )
            response.raise_for_status()
            completion = _Completion.model_validate_json(response.content, strict=True)
        except (httpx.HTTPError, ValidationError):
            raise WorkerError(
                "The completion request failed or returned invalid usage or text"
            ) from None

        usage = completion.usage
        return Result(
            completion.choices[0].message.content,
            usage.prompt_tokens,
            usage.completion_tokens,
            float(self.pricing.cost(usage.prompt_tokens, usage.completion_tokens)),
            self.name,
        )


type FakeHandler = Callable[[Task, str | None], Awaitable[Result]]


class FakeWorker:
    def __init__(self, handler: FakeHandler) -> None:
        self.handler = handler
        self.calls: list[tuple[Task, str | None]] = []

    async def run(self, task: Task, feedback: str | None) -> Result:
        self.calls.append((task, feedback))
        return await self.handler(task, feedback)
