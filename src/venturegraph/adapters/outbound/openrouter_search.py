from dataclasses import dataclass

import httpx

from venturegraph.core.usage import Usage

_URL = "https://openrouter.ai/api/v1/chat/completions"


@dataclass(frozen=True)
class SearchHit:
    url: str
    title: str


def parse_search_response(body: dict) -> tuple[list[SearchHit], Usage]:
    """Extracts unique cited URLs and the provider-reported usage from a chat completion."""
    annotations = body["choices"][0]["message"].get("annotations") or []
    hits: dict[str, SearchHit] = {}
    for annotation in annotations:
        if annotation["type"] == "url_citation":
            cite = annotation["url_citation"]
            hits.setdefault(cite["url"], SearchHit(cite["url"], cite.get("title", "")))
    usage = body["usage"]
    return list(hits.values()), Usage(
        usage["prompt_tokens"], usage["completion_tokens"], usage["cost"]
    )


def web_search(
    query: str, *, api_key: str, model: str, timeout_s: float, max_results: int = 5
) -> tuple[list[SearchHit], Usage]:
    """Runs one web search through OpenRouter's server-side search tool."""
    response = httpx.post(
        _URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": query}],
            "tools": [
                {
                    "type": "openrouter:web_search",
                    "parameters": {"engine": "parallel", "max_results": max_results},
                }
            ],
        },
        timeout=timeout_s,
    )
    response.raise_for_status()
    return parse_search_response(response.json())
