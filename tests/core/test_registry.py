import pytest

from venturegraph.core.registry import in_fi_jurisdiction


@pytest.mark.parametrize("country", ["GB", "CH", "NO", "FR", "GR", "LI"])
def test_eea_uk_and_switzerland_qualify(country):
    assert in_fi_jurisdiction(country)


@pytest.mark.parametrize("country", ["US", "IN", "LB", "", "EL"])
def test_other_jurisdictions_do_not(country):
    assert not in_fi_jurisdiction(country)
