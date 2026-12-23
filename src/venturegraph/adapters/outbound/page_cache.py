import hashlib
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx

from venturegraph.adapters.outbound.web import Page, fetch_page

Fetch = Callable[[str, float], Page]


class PageCache:
    """Pages keyed by URL on disk. Each URL is fetched once; failures are not cached.

    A page stored before links were kept is fetched again, and kept as stored if that fails.
    """

    def __init__(self, directory: Path, timeout_s: float, fetch: Fetch = fetch_page):
        self.directory = directory
        self.timeout_s = timeout_s
        self.fetch = fetch

    def path(self, url: str) -> Path:
        return self.directory / f"{hashlib.sha256(url.encode()).hexdigest()}.json"

    def page(self, url: str) -> Page:
        path = self.path(url)
        stored = json.loads(path.read_text()) if path.exists() else None
        if stored and "links" in stored:
            return _page(stored)
        try:
            page = self.fetch(url, self.timeout_s)
        except (httpx.HTTPError, httpx.InvalidURL):
            return _page(stored) if stored else Page("", None)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_stored(url, page)))
        return page


def _page(stored: dict) -> Page:
    published = stored["published_at"]
    links = tuple(tuple(link) for link in stored.get("links", []))
    return Page(stored["text"], date.fromisoformat(published) if published else None, links)


def _stored(url: str, page: Page) -> dict:
    published = page.published_at.isoformat() if page.published_at else None
    return {"url": url, "text": page.text, "published_at": published, "links": page.links}
