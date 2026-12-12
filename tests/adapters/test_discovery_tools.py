from ddgs.exceptions import DDGSException

from venturegraph.adapters.agents.discovery_run import _Run
from venturegraph.config import Settings

SETTINGS = Settings("unused", "unused", "ddgs", 1.0)


def _no_results(query):
    raise DDGSException("No results found.")


def test_failed_search_is_reported_to_the_agent_not_raised():
    search_tool, _ = _Run(SETTINGS, _no_results).tools()
    assert search_tool('"case study" bank') == [{"error": "No results found."}]
