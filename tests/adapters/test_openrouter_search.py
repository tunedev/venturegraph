import json
from pathlib import Path

from venturegraph.adapters.outbound.openrouter_search import parse_search_response

FIXTURE = Path(__file__).parents[1] / "fixtures/openrouter/web_search.json"


def test_parses_citations_from_recorded_response():
    hits, usage = parse_search_response(json.loads(FIXTURE.read_text()))
    urls = [hit.url for hit in hits]
    assert "https://orca.security/resources/case-studies/banca-progetto" in urls
    assert "http://splunk.com/en_us/customers/success-stories/dkb.html" in urls
    assert len(urls) == len(set(urls))
    assert usage.input_tokens == 12428
    assert usage.output_tokens == 1770
    assert usage.cost_usd == 0.0110182
