import json
from pathlib import Path

from venturegraph.adapters.outbound.gleif import parse_completions, parse_records
from venturegraph.core.registry import RegistryEntity

FIXTURES = Path(__file__).parents[1] / "fixtures" / "gleif"


def _body(name):
    return json.loads((FIXTURES / name).read_text())


def test_completions_yield_the_lei_of_each_match():
    assert parse_completions(_body("completions.json")) == ["3358006J6L5P5MWKCU97"]


def test_completions_without_a_record_link_are_skipped():
    body = {"data": [{"type": "fuzzycompletions", "attributes": {"value": "X"}}]}
    assert parse_completions(body) == []


def test_records_yield_lei_name_and_legal_address_country():
    entities = parse_records(_body("records.json"))
    assert RegistryEntity("2138004N9K31CATCK953", "KINGDOM BANK LIMITED", "GB") in entities
