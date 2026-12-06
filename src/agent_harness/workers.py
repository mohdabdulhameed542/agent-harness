import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field, ValidationError

from .budget import Pricing
from .task import Result, Task

type MaxTokensField = Literal["max_tokens", "max_completion_tokens"]


class Worker(Protocol):
    async def run(
        self, task: Task, feedback: str | None, *, max_output_tokens: int | None = None
    ) -> Result: ...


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


def _completions_url(base_url: str) -> str:
    """Build the chat completions URL from a base URL.

    A bare host gets the conventional ``/v1`` root. A base URL with a path is
    used as the API root as given, so ``/v1``, ``/v1beta/openai`` and
    ``/api/v1`` are never extended with a second version segment.
    """
    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        return base_url
    if not urlsplit(base_url).path:
        base_url = f"{base_url}/v1"
    return f"{base_url}/chat/completions"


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
        max_tokens_field: MaxTokensField = "max_completion_tokens",
    ) -> None:
        self.name = name
        self.url = _completions_url(base_url)
        self.model = model
        self.api_key_env = api_key_env
        self.pricing = pricing
        self.client = client
        self.max_tokens_field = max_tokens_field

    async def run(
        self, task: Task, feedback: str | None, *, max_output_tokens: int | None = None
    ) -> Result:
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise WorkerError("The configured API key is missing")
        messages = [{"role": "user", "content": task.prompt}]
        if feedback:
            messages.append({"role": "user", "content": feedback})

        body: dict[str, Any] = {"model": self.model, "messages": messages}
        if max_output_tokens is not None:
            body[self.max_tokens_field] = max_output_tokens
        try:
            response = await self.client.post(
                self.url,
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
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
        self.output_caps: list[int | None] = []

    async def run(
        self, task: Task, feedback: str | None, *, max_output_tokens: int | None = None
    ) -> Result:
        self.calls.append((task, feedback))
        self.output_caps.append(max_output_tokens)
        return await self.handler(task, feedback)
