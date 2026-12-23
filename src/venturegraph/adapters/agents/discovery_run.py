import asyncio
from dataclasses import dataclass

import httpx
import litellm
from ddgs.exceptions import DDGSException
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel

from venturegraph.adapters.agents.evidence_discovery import (
    DiscoveryBatch,
    UrlShortlist,
    build_extractor_agent,
    build_scout_agent,
)
from venturegraph.adapters.outbound import ddgs_search, openrouter_search
from venturegraph.adapters.outbound.page_cache import PageCache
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
    pages_read: int
    searches: int
    usage: Usage


@dataclass
class _Run:
    settings: Settings
    search: WebSearch
    usage: Usage = Usage()
    searches: int = 0

    def tools(self) -> list:
        def search(query: str) -> list[dict]:
            """Searches the web. Returns result URLs and titles."""
            self.searches += 1
            if self.searches > self.settings.max_searches:
                return [{"error": "Search limit reached. Return your shortlist now."}]
            try:
                hits, cost = self.search(query)
            except (DDGSException, httpx.HTTPError) as error:
                return [{"error": str(error)}]
            self.usage += cost
            return [{"url": h.url, "title": h.title} for h in hits]

        search.__name__ = "web_search"
        return [search]


class _UsageMeter(litellm.integrations.custom_logger.CustomLogger):
    def __init__(self, run: _Run):
        self.run = run

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        u = response_obj.usage
        self.run.usage += Usage(u.prompt_tokens, u.completion_tokens, u.cost)


async def _ask[T: BaseModel](agent: LlmAgent, text: str, schema: type[T]) -> T:
    runner = InMemoryRunner(agent=agent, app_name=agent.name)
    session = await runner.session_service.create_session(app_name=agent.name, user_id="cli")
    message = types.Content(role="user", parts=[types.Part.from_text(text=text)])
    async for _ in runner.run_async(user_id="cli", session_id=session.id, new_message=message):
        pass
    final = await runner.session_service.get_session(
        app_name=agent.name, user_id="cli", session_id=session.id
    )
    result = final.state["result"]
    if isinstance(result, str):
        return schema.model_validate_json(result)
    return schema.model_validate(result)


async def _discover(run: _Run, brief: str, cache: PageCache) -> DiscoveryResult:
    model = run.settings.discovery_model
    shortlist = await _ask(build_scout_agent(model, run.tools()), brief, UrlShortlist)
    extractor = build_extractor_agent(model)
    verified, rejected, pages_read = [], [], 0
    for url in list(dict.fromkeys(shortlist.urls))[: run.settings.max_pages]:
        page = cache.page(url)
        if not page.text:
            continue
        pages_read += 1
        prompt = f"URL: {url}\n\nPAGE TEXT:\n{page.text[:_PAGE_CHARS]}"
        batch = await _ask(extractor, prompt, DiscoveryBatch)
        for draft in batch.candidates:
            candidate = draft.to_candidate(url, page.published_at)
            on_page = quote_is_verbatim(candidate.quote, page.text)
            (verified if on_page else rejected).append(candidate)
    return DiscoveryResult(verified, rejected, pages_read, run.searches, run.usage)


def discover(brief: str, settings: Settings) -> DiscoveryResult:
    """Scouts URLs, reads each page once from the cache, extracts candidates per page,
    and keeps only candidates whose quote is on their page."""
    run = _Run(settings, _search_provider(settings))
    litellm.callbacks = [_UsageMeter(run)]
    cache = PageCache(settings.cache_dir, settings.http_timeout_s)
    return asyncio.run(_discover(run, brief, cache))
