import asyncio
import json
import os
from pathlib import Path

import httpx
import litellm
import pytest
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import InMemoryRunner
from google.genai import types

load_dotenv()
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("OPENROUTER_API_KEY"), reason="no OPENROUTER_API_KEY"),
]
MODEL = "deepseek/deepseek-v4-flash-0731"
QUERY = "cybersecurity vendor case study European bank deployment"
SEARCH_TOOL = {
    "type": "openrouter:web_search",
    "parameters": {"engine": "parallel", "max_results": 5},
}
FIXTURE = Path(__file__).parents[1] / "fixtures/openrouter/web_search.json"


class _Capture(litellm.integrations.custom_logger.CustomLogger):
    def __init__(self):
        self.usages = []

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        self.usages.append(response_obj.usage)


async def _one_turn() -> None:
    agent = LlmAgent(
        name="probe", model=LiteLlm(model=f"openrouter/{MODEL}"), instruction="Reply with one word."
    )
    runner = InMemoryRunner(agent=agent, app_name="probe")
    session = await runner.session_service.create_session(app_name="probe", user_id="u")
    message = types.Content(role="user", parts=[types.Part.from_text(text="Say hi")])
    async for _ in runner.run_async(user_id="u", session_id=session.id, new_message=message):
        pass


def test_adk_litellm_call_reports_openrouter_cost():
    capture = _Capture()
    litellm.callbacks = [capture]
    asyncio.run(_one_turn())
    asyncio.run(asyncio.sleep(0.5))
    usage = capture.usages[0]
    assert usage.prompt_tokens > 0
    assert usage.completion_tokens > 0
    assert usage.cost > 0


def test_web_search_returns_cited_urls():
    response = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        json={
            "model": MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": "cybersecurity vendor case study European bank deployment",
                }
            ],
            "tools": [
                {
                    "type": "openrouter:web_search",
                    "parameters": {"engine": "parallel", "max_results": 5},
                }
            ],
        },
        timeout=120,
    )
    response.raise_for_status()
    body = response.json()
    annotations = body["choices"][0]["message"].get("annotations", [])
    for annotation in annotations:
        annotation["url_citation"].pop("content", None)
    FIXTURE.write_text(json.dumps(body, indent=2))
    urls = [a["url_citation"]["url"] for a in annotations if a["type"] == "url_citation"]
    assert any(url.startswith("https://") for url in urls)
    assert body["usage"]["cost"] > 0
