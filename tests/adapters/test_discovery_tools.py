from pathlib import Path

from ddgs.exceptions import DDGSException

from venturegraph.adapters.agents.discovery_run import _Run
from venturegraph.config import Settings
from venturegraph.core.usage import Usage

SETTINGS = Settings(
    openrouter_api_key="unused",
    discovery_model="unused",
    search_provider="ddgs",
    http_timeout_s=1.0,
    cache_dir=Path("unused"),
    max_pages=1,
    max_searches=2,
    typesafe_api_key="",
    jev_model="unused",
    review_threshold=0.8,
    audit_share=0.25,
    rater_model="meta/muse-ember-1.1",
    runs_dir=Path("runs"),
    listing_page_threshold=5,
    comparison_phrases=["like"],
    acp_command=["npx"],
    judge_model="opus",
    judge_timeout_s=1.0,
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


def test_searches_past_the_limit_tell_the_agent_to_stop():
    run = _Run(SETTINGS, lambda query: ([], Usage()))
    (search_tool,) = run.tools()
    search_tool("a")
    search_tool("b")
    assert search_tool("c") == [{"error": "Search limit reached. Return your shortlist now."}]
