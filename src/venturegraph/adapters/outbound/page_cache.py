import hashlib
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx

from venturegraph.adapters.outbound.web import Page, fetch_page

Fetch = Callable[[str, float], Page]


class PageCache:
    """Pages keyed by URL on disk. Each URL is fetched once; failures are not cached."""

    def __init__(self, directory: Path, timeout_s: float, fetch: Fetch = fetch_page):
        self.directory = directory
        self.timeout_s = timeout_s
        self.fetch = fetch

    def page(self, url: str) -> Page:
        path = self.directory / f"{hashlib.sha256(url.encode()).hexdigest()}.json"
        if path.exists():
            stored = json.loads(path.read_text())
            published = stored["published_at"]
            return Page(stored["text"], date.fromisoformat(published) if published else None)
        try:
            page = self.fetch(url, self.timeout_s)
        except (httpx.HTTPError, httpx.InvalidURL):
            return Page("", None)
        path.parent.mkdir(parents=True, exist_ok=True)
        published = page.published_at.isoformat() if page.published_at else None
        path.write_text(json.dumps({"url": url, "text": page.text, "published_at": published}))
        return page
