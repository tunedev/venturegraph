from datetime import date

import httpx

from venturegraph.adapters.outbound.page_cache import PageCache
from venturegraph.adapters.outbound.web import Page

URL = "https://example.com/story"
PAGE = Page("Northgate Bank has rolled out Halvard Shield.", date(2026, 4, 24))


def _fetch_once(url, timeout_s):
    return PAGE


def _offline(url, timeout_s):
    raise httpx.ConnectError("offline")


def test_page_is_fetched_once_and_served_from_disk_after(tmp_path):
    assert PageCache(tmp_path, 1.0, _fetch_once).page(URL) == PAGE
    assert PageCache(tmp_path, 1.0, _offline).page(URL) == PAGE


def test_failed_fetch_is_empty_and_not_cached(tmp_path):
    assert PageCache(tmp_path, 1.0, _offline).page(URL) == Page("", None)
    assert PageCache(tmp_path, 1.0, _fetch_once).page(URL) == PAGE


def test_malformed_url_gives_an_empty_page(tmp_path):
    assert PageCache(tmp_path, 1.0).page("https://example.com/\x00") == Page("", None)


LINKED = Page("ANZ signed.", None, (("ANZ", "https://www.anz.com/"),))


def test_links_are_kept_on_disk(tmp_path):
    PageCache(tmp_path, 1.0, lambda url, timeout_s: LINKED).page(URL)
    assert PageCache(tmp_path, 1.0, _offline).page(URL) == LINKED


def test_a_page_stored_without_links_is_fetched_again(tmp_path):
    cache = PageCache(tmp_path, 1.0, lambda url, timeout_s: LINKED)
    path = cache.path(URL)
    path.write_text('{"url": "u", "text": "ANZ signed.", "published_at": null}')
    assert cache.page(URL) == LINKED


def test_a_page_stored_without_links_is_kept_when_the_refetch_fails(tmp_path):
    cache = PageCache(tmp_path, 1.0, _offline)
    cache.path(URL).write_text('{"url": "u", "text": "ANZ signed.", "published_at": null}')
    assert cache.page(URL) == Page("ANZ signed.", None)
