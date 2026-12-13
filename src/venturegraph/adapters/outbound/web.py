import re
from dataclasses import dataclass
from datetime import date

import httpx
from trafilatura import bare_extraction, extract

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; venturegraph-research)"}
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")

Link = tuple[str, str]


@dataclass(frozen=True)
class Page:
    text: str
    published_at: date | None
    """The date in the page's metadata, as guessed by trafilatura. Often a site default."""
    links: tuple[Link, ...] = ()
    """Anchor text and address of each link in the readable text, in page order."""


def read_page(html: str) -> Page:
    """The readable text, metadata date and in-text links of an HTML page."""
    doc = bare_extraction(html, with_metadata=True, favor_recall=True)
    if doc is None:
        return Page("", None)
    marked = extract(html, include_links=True, favor_recall=True, output_format="markdown")
    links = tuple((text.strip(), url) for text, url in _LINK.findall(marked or ""))
    return Page(doc.text or "", date.fromisoformat(doc.date) if doc.date else None, links)


def fetch_page(url: str, timeout_s: float) -> Page:
    """Fetches a page and reads it."""
    response = httpx.get(url, headers=_HEADERS, timeout=timeout_s, follow_redirects=True)
    response.raise_for_status()
    return read_page(response.text)
