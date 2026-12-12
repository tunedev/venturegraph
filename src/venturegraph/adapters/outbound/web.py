from dataclasses import dataclass
from datetime import date

import httpx
from trafilatura import bare_extraction

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; venturegraph-research)"}


@dataclass(frozen=True)
class Page:
    text: str
    published_at: date | None
    """The date in the page's metadata, as guessed by trafilatura. Often a site default."""


def fetch_page(url: str, timeout_s: float) -> Page:
    """Fetches a page and returns its readable text and metadata date."""
    response = httpx.get(url, headers=_HEADERS, timeout=timeout_s, follow_redirects=True)
    response.raise_for_status()
    doc = bare_extraction(response.text, with_metadata=True, favor_recall=True)
    if doc is None:
        return Page("", None)
    return Page(doc.text or "", date.fromisoformat(doc.date) if doc.date else None)
