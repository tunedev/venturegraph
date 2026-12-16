from pathlib import Path

from ddgs.exceptions import DDGSException

from venturegraph.adapters.agents.discovery_run import _Run
from venturegraph.config import Settings

SETTINGS = Settings(
    openrouter_api_key="unused",
    discovery_model="unused",
    search_provider="ddgs",
    http_timeout_s=1.0,
    cache_dir=Path("unused"),
    max_pages=1,
    typesafe_api_key="",
    jev_model="unused",
    review_threshold=0.8,
)


def _no_results(query):
    raise DDGSException("No results found.")


def test_failed_search_is_reported_to_the_agent_not_raised():
    (search_tool,) = _Run(SETTINGS, _no_results).tools()
    assert search_tool('"case study" bank') == [{"error": "No results found."}]


def test_each_search_is_counted():
    run = _Run(SETTINGS, _no_results)
    (search_tool,) = run.tools()
    search_tool("a")
    search_tool("b")
    assert run.searches == 2
