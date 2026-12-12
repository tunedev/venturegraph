import httpx
import trafilatura

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; venturegraph-research)"}


def fetch_page_text(url: str, timeout_s: float) -> str:
    """Fetches a page and returns its readable text, or an empty string when none is found."""
    response = httpx.get(url, headers=_HEADERS, timeout=timeout_s, follow_redirects=True)
    response.raise_for_status()
    return trafilatura.extract(response.text, favor_recall=True) or ""
