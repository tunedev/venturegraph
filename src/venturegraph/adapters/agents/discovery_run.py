import asyncio
from dataclasses import dataclass, field

import httpx
import litellm
from ddgs.exceptions import DDGSException
from google.adk.runners import InMemoryRunner
from google.genai import types

from venturegraph.adapters.agents.evidence_discovery import DiscoveryBatch, build_discovery_agent
from venturegraph.adapters.outbound import ddgs_search, openrouter_search
from venturegraph.adapters.outbound.web import fetch_page_text
from venturegraph.config import Settings
from venturegraph.core.evidence import EvidenceCandidate, quote_is_verbatim
from venturegraph.core.search import WebSearch
from venturegraph.core.usage import Usage

_PAGE_CHARS = 15_000


def _search_provider(settings: Settings) -> WebSearch:
    if settings.search_provider == "openrouter":
        return lambda query: openrouter_search.web_search(
            query,
            api_key=settings.openrouter_api_key,
            model=settings.discovery_model,
            timeout_s=settings.http_timeout_s * 6,
        )
    if settings.search_provider == "ddgs":
        return ddgs_search.web_search
    raise ValueError(f"unknown VG_SEARCH_PROVIDER: {settings.search_provider}")


@dataclass
class DiscoveryResult:
    verified: list[EvidenceCandidate]
    rejected: list[EvidenceCandidate]
    usage: Usage


@dataclass
class _Run:
    settings: Settings
    search: WebSearch
    usage: Usage = Usage()
    pages: dict[str, str] = field(default_factory=dict)

    def page(self, url: str) -> str:
        if url not in self.pages:
            try:
                self.pages[url] = fetch_page_text(url, self.settings.http_timeout_s)
            except httpx.HTTPError as error:
                self.pages[url] = ""
                return f"FETCH_FAILED: {error}"
        return self.pages[url]

    def tools(self) -> list:
        def search(query: str) -> list[dict]:
            """Searches the web. Returns result URLs and titles."""
            try:
                hits, cost = self.search(query)
            except (DDGSException, httpx.HTTPError) as error:
                return [{"error": str(error)}]
            self.usage += cost
            return [{"url": h.url, "title": h.title} for h in hits]

        def fetch_page(url: str) -> str:
            """Fetches a web page and returns its readable text."""
            return self.page(url)[:_PAGE_CHARS] or "NO_TEXT"

        search.__name__ = "web_search"
        return [search, fetch_page]


class _UsageMeter(litellm.integrations.custom_logger.CustomLogger):
    def __init__(self, run: _Run):
        self.run = run

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        u = response_obj.usage
        self.run.usage += Usage(u.prompt_tokens, u.completion_tokens, u.cost)


async def _ask(run: _Run, brief: str) -> DiscoveryBatch:
    agent = build_discovery_agent(run.settings.discovery_model, run.tools())
    runner = InMemoryRunner(agent=agent, app_name="discovery")
    session = await runner.session_service.create_session(app_name="discovery", user_id="cli")
    message = types.Content(role="user", parts=[types.Part.from_text(text=brief)])
    async for _ in runner.run_async(user_id="cli", session_id=session.id, new_message=message):
        pass
    final = await runner.session_service.get_session(
        app_name="discovery", user_id="cli", session_id=session.id
    )
    return DiscoveryBatch.model_validate(final.state["batch"])


def discover(brief: str, settings: Settings) -> DiscoveryResult:
    """Runs the agent, then keeps only candidates whose quote is on the cited page."""
    run = _Run(settings, _search_provider(settings))
    litellm.callbacks = [_UsageMeter(run)]
    batch = asyncio.run(_ask(run, brief))
    candidates = [draft.to_candidate() for draft in batch.candidates]
    verified = [c for c in candidates if quote_is_verbatim(c.quote, run.page(c.url))]
    rejected = [c for c in candidates if c not in verified]
    return DiscoveryResult(verified, rejected, run.usage)
