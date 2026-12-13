import json
from pathlib import Path

from venturegraph.adapters.outbound.wikidata import parse_entities, parse_search
from venturegraph.core.registry import Alias

FIXTURES = Path(__file__).parents[1] / "fixtures" / "wikidata"


def _body(name):
    return json.loads((FIXTURES / name).read_text())


def test_search_yields_ids_in_rank_order():
    assert parse_search(_body("search.json"))[:3] == ["Q2012789", "Q37081848", "Q714641"]


def test_entities_keep_financial_and_corporate_kinds_only():
    ids = ["Q2012789", "Q37081848", "Q714641", "Q15751460", "Q614274", "Q1152847"]
    aliases = parse_entities(_body("entities.json"), ids)
    assert [a.label for a in aliases] == ["Australia and New Zealand Banking Group", "Lloyds Bank"]


def test_entities_carry_their_lei_and_sites():
    aliases = parse_entities(_body("entities.json"), ["Q1152847"])
    assert aliases == [
        Alias(
            "Lloyds Bank",
            "British retail and commercial bank",
            ("H7FNTJ4851HG0EXQ1Z70",),
            ("https://lloydsbank.com/", "https://branches.lloydsbank.com/"),
        )
    ]
