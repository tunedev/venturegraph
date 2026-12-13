import pytest

from venturegraph.adapters.outbound.gleif import search

pytestmark = pytest.mark.live


def test_finds_a_known_bank_by_its_common_name():
    leis = [entity.lei for entity in search(["Kingdom Bank"], timeout_s=20)]
    assert "2138004N9K31CATCK953" in leis


def test_fuzzy_completion_finds_a_name_fulltext_misses():
    leis = [entity.lei for entity in search(["AU Small Finance Bank"], timeout_s=20)]
    assert "3358006J6L5P5MWKCU97" in leis


def test_records_fetches_entities_by_lei():
    from venturegraph.adapters.outbound.gleif import records

    [entity] = records(["JHE42UYNWWTJB8YTTU19"], timeout_s=20)
    assert entity.city == "Melbourne"
