import httpx

from venturegraph.core.second_rater import QUESTIONS, Answer

_URL = "https://api.typesafe.ai/v1/systemone"
_ARTICLE_CHARS = 40_000


def state(row: dict, page_text: str) -> str:
    """Vendor, customer and quote, then the article text cut to fit the model's context."""
    return (
        f"Vendor: {row['vendor']}\nCustomer: {row['customer']}\nQuote: {row['quote']}\n"
        f"Article:\n{page_text[:_ARTICLE_CHARS]}"
    )


def parse(body: dict) -> dict[str, Answer]:
    return {q: (a["choice"], a["confidence"]) for q, a in body["answers"].items()}


def rate(state: str, *, api_key: str, model: str, timeout_s: float) -> dict[str, Answer]:
    """Asks every second-rater question about one text in one request."""
    response = httpx.post(
        _URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "state": state, "questions": QUESTIONS},
        timeout=timeout_s,
    )
    response.raise_for_status()
    return parse(response.json())
