import httpx

from venturegraph.adapters.outbound.page_cache import PageCache

URL = "https://example.com/story"


def _fetch_once(url, timeout_s):
    return "Northgate Bank has rolled out Halvard Shield."


def _offline(url, timeout_s):
    raise httpx.ConnectError("offline")


def test_page_is_fetched_once_and_served_from_disk_after(tmp_path):
    assert PageCache(tmp_path, 1.0, _fetch_once).text(URL).startswith("Northgate")
    assert PageCache(tmp_path, 1.0, _offline).text(URL).startswith("Northgate")


def test_failed_fetch_is_empty_and_not_cached(tmp_path):
    assert PageCache(tmp_path, 1.0, _offline).text(URL) == ""
    assert PageCache(tmp_path, 1.0, _fetch_once).text(URL).startswith("Northgate")
