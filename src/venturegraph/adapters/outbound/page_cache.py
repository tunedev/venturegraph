import hashlib
from collections.abc import Callable
from pathlib import Path

import httpx

from venturegraph.adapters.outbound.web import fetch_page_text

Fetch = Callable[[str, float], str]


class PageCache:
    """Page text keyed by URL on disk. Each URL is fetched once; failures are not cached."""

    def __init__(self, directory: Path, timeout_s: float, fetch: Fetch = fetch_page_text):
        self.directory = directory
        self.timeout_s = timeout_s
        self.fetch = fetch

    def text(self, url: str) -> str:
        path = self.directory / f"{hashlib.sha256(url.encode()).hexdigest()}.txt"
        if path.exists():
            return path.read_text()
        try:
            text = self.fetch(url, self.timeout_s)
        except httpx.HTTPError:
            return ""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return text
