import pytest

from venturegraph.adapters.outbound.ddgs_search import web_search

pytestmark = pytest.mark.live


def test_free_search_returns_https_hits_at_no_cost():
    hits, usage = web_search("Orca Security Banca Progetto case study")
    assert any(hit.url.startswith("https://") for hit in hits)
    assert usage.cost_usd == 0
