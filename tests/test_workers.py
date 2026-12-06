import json
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from agent_harness.budget import Pricing
from agent_harness.config import HarnessConfig, load_config
from agent_harness.pool import Pool
from agent_harness.review import RuleReviewer
from agent_harness.runner import BatchRunner
from agent_harness.task import Budget, Result, Task
from agent_harness.workers import OpenAICompatibleWorker, WorkerError


@pytest.mark.asyncio
async def test_configured_worker_sends_request_and_prices_reported_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = "-".join(("placeholder", "key"))
    monkeypatch.setenv("HARNESS_SMALL_KEY", key)
    monkeypatch.setenv("HARNESS_LARGE_KEY", key)
    models: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://example.com/v1/chat/completions"
        assert request.headers["Authorization"] == f"Bearer {key}"
        body = json.loads(request.content)
        model: str = body["model"]
        models.append(model)
        messages = body["messages"]
        assert messages[0] == {"role": "user", "content": "Summarize these notes"}
        if len(models) == 2:
            assert messages[1] == {"role": "user", "content": "Result is empty"}
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "" if len(models) == 1 else "Summary"}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    config = load_config(Path("config.example.yaml"))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        runner = BatchRunner(Pool.from_config(config, client), RuleReviewer())
        budget = Budget(1_000, 1)
        tasks = [
            Task("ordinary", "Summarize these notes", "other", budget),
            Task(
                "important",
                "Summarize these notes",
                "summarize",
                budget,
                importance="important",
            ),
            Task(
                "fallback",
                "Summarize these notes",
                "other",
                budget,
                importance="important",
            ),
        ]
        batch = await runner.run_batch(tasks, 1)

    assert models == [
        "example-small-1",
        "example-small-1",
        "example-large-1",
        "example-small-1",
    ]
    assert [outcome.status for outcome in batch.outcomes] == ["accepted"] * 3
    assert batch.outcomes[0].result == Result("Summary", 10, 5, 0.0000045, "small")
    assert batch.outcomes[1].result == Result("Summary", 10, 5, 0.00006, "large")
    assert batch.total_tokens == 60
    assert batch.total_cost_usd == pytest.approx(0.0000735)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [302, 429, 200])
async def test_http_worker_rejects_redirect_error_or_missing_usage(
    status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HARNESS_TEST_KEY", "-".join(("placeholder", "key")))
    calls = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            status,
            headers={"Location": "https://example.com/redirect"},
            json={"choices": [{"message": {"content": "result"}}]},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), follow_redirects=True
    ) as client:
        worker = OpenAICompatibleWorker(
            "test",
            base_url="https://example.com/v1/",
            model="example-small-1",
            api_key_env="HARNESS_TEST_KEY",  # pragma: allowlist secret
            pricing=Pricing(1, 1),
            client=client,
        )
        with pytest.raises(WorkerError, match="invalid usage or text"):
            await worker.run(Task("test", "Work", "work", Budget(1_000, 1)), None)
    assert calls == 1


@pytest.mark.parametrize(
    "routes, advisor",
    [
        ({"*": {"normal": "unknown"}}, "small"),
        ({}, "unknown"),
        ({"*": {"critical": "small"}}, "small"),
    ],
)
def test_config_rejects_unknown_targets_and_critical_overrides(
    routes: dict[str, dict[str, str]], advisor: str
) -> None:
    config = load_config(Path("config.example.yaml")).model_dump()
    config.update(routes=routes, advisor=advisor)
    with pytest.raises(ValidationError):
        HarnessConfig.model_validate(config)


@pytest.mark.parametrize(
    "base_url, expected",
    [
        ("https://example.com", "https://example.com/v1/chat/completions"),
        ("https://example.com/", "https://example.com/v1/chat/completions"),
        ("https://example.com/v1", "https://example.com/v1/chat/completions"),
        ("https://example.com/v1/", "https://example.com/v1/chat/completions"),
        (
            "https://example.com/openai/v1beta",
            "https://example.com/openai/v1beta/chat/completions",
        ),
        (
            "https://example.com/v1beta/openai/",
            "https://example.com/v1beta/openai/chat/completions",
        ),
        ("https://example.com/api/v1", "https://example.com/api/v1/chat/completions"),
        (
            "https://example.com/v4/chat/completions",
            "https://example.com/v4/chat/completions",
        ),
    ],
)
def test_worker_url_never_doubles_the_version_segment(
    base_url: str, expected: str
) -> None:
    worker = OpenAICompatibleWorker(
        "test",
        base_url=base_url,
        model="example-small-1",
        api_key_env="HARNESS_TEST_KEY",  # pragma: allowlist secret
        pricing=Pricing(1, 1),
        client=httpx.AsyncClient(),
    )
    assert worker.url == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field", [None, "max_tokens", "max_completion_tokens"], ids=str
)
async def test_worker_sends_output_limit_only_when_given(
    monkeypatch: pytest.MonkeyPatch, field: str | None
) -> None:
    monkeypatch.setenv("HARNESS_TEST_KEY", "-".join(("placeholder", "key")))
    bodies: list[dict[str, object]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        extra = {} if field is None else {"max_tokens_field": field}
        worker = OpenAICompatibleWorker(
            "test",
            base_url="https://example.com",
            model="example-small-1",
            api_key_env="HARNESS_TEST_KEY",  # pragma: allowlist secret
            pricing=Pricing(1, 1),
            client=client,
            **extra,  # type: ignore[arg-type]
        )
        task = Task("test", "Work", "work", Budget(1_000, 1))
        await worker.run(task, None)
        await worker.run(task, None, max_output_tokens=77)
    expected = field or "max_completion_tokens"
    other = {"max_tokens", "max_completion_tokens"} - {expected}
    assert not {"max_tokens", "max_completion_tokens"} & set(bodies[0])
    assert bodies[1][expected] == 77
    assert not other & set(bodies[1])


def test_config_defaults_to_max_completion_tokens() -> None:
    config = load_config(Path("config.example.yaml"))
    assert config.workers["large"].max_tokens_field == "max_completion_tokens"
    assert config.workers["small"].max_tokens_field == "max_tokens"
