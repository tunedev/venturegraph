from ddgs import DDGS

from venturegraph.core.search import SearchHit
from venturegraph.core.usage import Usage


def web_search(query: str, max_results: int = 8) -> tuple[list[SearchHit], Usage]:
    """Runs one free metasearch. Costs nothing."""
    results = DDGS().text(query, max_results=max_results)
    return [SearchHit(r["href"], r["title"]) for r in results], Usage()
