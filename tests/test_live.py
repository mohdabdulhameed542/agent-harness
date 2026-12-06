"""Live smoke test against a real OpenAI-compatible endpoint.

Skipped unless AGENT_HARNESS_LIVE=1. It also needs AGENT_HARNESS_LIVE_BASE_URL,
AGENT_HARNESS_LIVE_MODEL and the key named by AGENT_HARNESS_LIVE_KEY_ENV
(default AGENT_HARNESS_LIVE_API_KEY). It sends one tiny prompt and may incur a
small charge.
"""

import os

import httpx
import pytest

from agent_harness.budget import Pricing
from agent_harness.task import Budget, Task
from agent_harness.workers import OpenAICompatibleWorker

pytestmark = pytest.mark.skipif(
    os.environ.get("AGENT_HARNESS_LIVE") != "1",
    reason="Set AGENT_HARNESS_LIVE=1 to run the live endpoint test",
)


@pytest.mark.asyncio
async def test_live_endpoint_returns_text_and_usage() -> None:
    key_env = os.environ.get("AGENT_HARNESS_LIVE_KEY_ENV", "AGENT_HARNESS_LIVE_API_KEY")
    async with httpx.AsyncClient(timeout=60) as client:
        worker = OpenAICompatibleWorker(
            "live",
            base_url=os.environ["AGENT_HARNESS_LIVE_BASE_URL"],
            model=os.environ["AGENT_HARNESS_LIVE_MODEL"],
            api_key_env=key_env,
            pricing=Pricing(0, 0),
            client=client,
        )
        task = Task("live", "Reply with the single word ok.", "smoke", Budget(500, 1))
        result = await worker.run(task, None, max_output_tokens=32)
    assert result.text.strip()
    assert result.input_tokens > 0
    assert result.output_tokens > 0
